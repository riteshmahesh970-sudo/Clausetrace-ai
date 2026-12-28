"""DOCX parsing, input budgets and local HTTP boundary checks."""

import asyncio
from io import BytesIO
import json
import re
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from ClauseTrace import create_app
from engine import read_pages
from evidence import extract
from word_import import read_docx

NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def document(body, prefix="", extra=None):
    payload = BytesIO()
    with ZipFile(payload, "w") as archive:
        archive.writestr("word/document.xml",
                         f'{prefix}<w:document xmlns:w="{NS}"><w:body>{body}</w:body></w:document>')
        archive.writestr("word/header1.xml", "<unused>Ignore this header</unused>")
        if extra:
            archive.writestr(extra, b"unused")
    return payload.getvalue()


BODY = """<w:p><w:r><w:t>Notice </w:t></w:r><w:r><w:t>period is twenty-one days.</w:t>
<w:br w:type="page"/></w:r></w:p>
<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Application fee is INR 200.</w:t></w:r></w:p>
</w:tc></w:tr></w:tbl>"""


class ImportTests(unittest.TestCase):
    def test_word_runs_explicit_breaks_and_table_text(self):
        pages = read_pages("Policy.DOCX", document(BODY))
        self.assertEqual(pages, ["Notice period is twenty-one days.", "Application fee is INR 200."])
        self.assertEqual([(r["value"], r["page"]) for r in extract(pages)[0]],
                         [("21 days", 1), ("INR 200", 2)])

    def test_reject_unsupported_or_incomplete_content(self):
        for data in [b"not a word file", document(""), document("<w:p>"),
                     document(BODY, "<!DOCTYPE sample>"),
                     document(BODY, extra="word/vbaProject.bin"),
                     document(BODY + "<w:ins/>"), document(BODY + "<w:drawing/>")]:
            with self.assertRaises(ValueError):
                read_pages("a.docx", data)

    def test_expansion_and_section_limits(self):
        with self.assertRaisesRegex(ValueError, "smaller"):
            read_docx(document(BODY), 12, 2)
        with self.assertRaisesRegex(ValueError, "breaks"):
            read_docx(document(BODY), 500, 1)
        with self.assertRaises(ValueError):
            read_pages("notes.txt", b"line\f" * 250)


class AppTests(unittest.IsolatedAsyncioTestCase):
    """Exercise the real ASGI application without a server or HTTP client dependency."""

    async def asyncSetUp(self):
        self.app = await asyncio.to_thread(create_app, ":memory:")
        lifespan = self.app.router.lifespan_context(self.app)
        await lifespan.__aenter__()
        self.addAsyncCleanup(lifespan.__aexit__, None, None, None)
        self.token = ""
        code, data = await self.request("/")
        self.assertEqual(code, 200)
        self.token = re.search(rb'<script nonce="([^"]+)"', data)[1].decode()

    async def request(self, url, body=None, **headers):
        path, _, query = url.partition("?")
        method = "GET" if body is None else "POST"
        payload = body or b""
        h = {"host": "127.0.0.1:8765", "x-local-token": self.token,
             "content-length": str(len(payload)), "content-type": "application/json", **headers}
        scope = dict(type="http", http_version="1.1", method=method, scheme="http", path=path,
                     query_string=query.encode(), headers=[(k.encode(), v.encode()) for k,v in h.items()],
                     client=("127.0.0.1", 3210), server=("127.0.0.1", 8765))
        sent = []
        delivered = False

        async def receive():
            nonlocal delivered
            if delivered:
                await asyncio.Event().wait()
            delivered = True
            return dict(type="http.request", body=payload, more_body=False)

        async def send(message):
            sent.append(message)

        await asyncio.wait_for(self.app(scope, receive, send), timeout=15)
        return sent[0]["status"], b"".join(m.get("body", b"") for m in sent[1:])

    async def test_origin_host_and_token_required(self):
        for headers in ({"host": "remote.invalid"}, {"host": "localhost:wrong"},
                        {"origin": "https://remote.invalid"}, {"x-local-token": ""}):
            code, _ = await self.request("/api/state", **headers)
            self.assertEqual(code, 403)
        self.assertEqual((await self.request("/api/state"))[0], 200)

    async def test_json_bounds_and_validation_do_not_echo_input(self):
        self.assertEqual((await self.request("/api/ask", b"x" * 32769))[0], 413)
        self.assertEqual((await self.request("/api/ask", b"{}", **{"transfer-encoding":"chunked"}))[0], 411)
        code, data = await self.request("/api/ask", b'{"q":["private text"]}')
        self.assertEqual(code, 422)
        self.assertNotIn(b"private text", data)

    async def test_aggregate_and_signed_exports(self):
        body = b'{"sample":true,"ids":["early","late","faq"]}'
        code, data = await self.request("/api/export/summary", body)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["source_count"], 3)
        self.assertNotIn(b"Internship", data)
        code, signed = await self.request("/api/export/json", body)
        self.assertEqual(code, 200)
        code, verified = await self.request("/api/verify", signed)
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(verified)["local"])

    async def test_word_upload_to_cited_page(self):
        code, data = await self.request("/api/upload?name=terms.docx", document(BODY))
        self.assertEqual(code, 200)
        key = json.loads(data)["id"]
        code, page = await self.request("/api/document/" + key + "?page=2")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(page)["text"], "Application fee is INR 200.")
        self.assertEqual((await self.request("/api/upload?name=bad.docx", b"broken"))[0], 400)
        docs = json.loads((await self.request("/api/state"))[1])["docs"]
        self.assertEqual([d["id"] for d in docs if not d["sample"]], [key])

    async def test_inspection_is_ephemeral(self):
        from engine import ROOT
        a = (ROOT / "samples/Internship-Original.pdf").read_bytes()
        b = (ROOT / "samples/Internship-Revised.pdf").read_bytes()
        code, data = await self.request(f"/api/inspect?split={len(a)}", a+b)
        self.assertEqual(code, 200)
        self.assertTrue(any(p["state"] == "changed" for p in json.loads(data)["comparisons"]))
        self.assertEqual((await self.request(f"/api/inspect?split={len(a)}", a))[0], 400)
        self.assertEqual((await self.request("/api/inspect", a, **{"x-local-token": ""}))[0], 403)
        self.assertTrue(all(d["sample"] for d in json.loads((await self.request("/api/state"))[1])["docs"]))

    async def test_research_citations_and_no_chat_storage(self):
        with patch("research.MiniLM", side_effect=ImportError):
            code, reply = await self.request("/api/research", b'{"q":"What is the minimum CGPA?"}')
        self.assertEqual(code, 200)
        refs = json.loads(reply)["sources"]
        self.assertTrue(refs)
        for ref in refs:
            path = "/api/document/" + ref["doc"] + "?page=" + str(ref["page"])
            self.assertIn(ref["quote"], json.loads((await self.request(path))[1])["text"])
        self.assertEqual(json.loads((await self.request("/api/state"))[1])["history"], [])
