"""Launch the local ClauseTrace application or run offline checks."""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
import json
from pathlib import Path
import secrets
import re
import sqlite3
import socket
import threading
import webbrowser

try:
    from fastapi import FastAPI, HTTPException, Request, Query
    from fastapi.responses import HTMLResponse, JSONResponse
    from fastapi.exceptions import RequestValidationError
    from pydantic import BaseModel, Field
    from starlette.concurrency import run_in_threadpool
    import uvicorn
    from engine import Store, DATA_PATH, MAX_BYTES, ROOT, read_pages, evaluate, np
    from revisions import ReviewBook
    from report import export_html
    from evidence import ENGINE_VERSION, EvidenceBook
    from evidence_report import render_report
    from compare_files import summary as review_summary
    from verify_report import verify
    from inspection import inspect_files
    from research import Research
except ImportError as exc:
    raise SystemExit(
        "Install the packages with python -m pip install -r requirements.txt\n" + str(exc)
    )


def web_asset(name):
    return (ROOT / "web" / name).read_text(encoding="utf-8")


UI = (
    web_asset("app.html")
    .replace(
        "/*__STYLES__*/",
        web_asset("base.css") + "\n" + web_asset("review.css") + "\n" + web_asset("trace.css") + "\n" + web_asset("investigate.css"),
    )
    .replace(
        "/*__SCRIPTS__*/",
        web_asset("app.js") + "\n" + web_asset("trace.js") + "\n" + web_asset("investigate.js") + "\n" + web_asset("review.js"),
    )
)


class DocumentPair(BaseModel):
    sample: bool = True
    left: str = Field(min_length=1, max_length=64)
    right: str = Field(min_length=1, max_length=64)


class Decision(DocumentPair):
    change_id: str = Field(min_length=1, max_length=64)
    done: bool
    note: str = Field(default="", max_length=1000)


class Selection(BaseModel):
    sample: bool
    ids: list[str] = Field(min_length=2, max_length=8)


class Resolution(Selection):
    signature: str = Field(max_length=128)
    ref: str = Field(default="", max_length=128)
    note: str = Field(default="", max_length=1000)


async def read_payload(request, limit=MAX_BYTES):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            raise HTTPException(413, "Each file can be up to 12 MB.")
        data.extend(chunk)
    if not data:
        raise ValueError("Choose a nonempty file.")
    return bytes(data)


# ---- FastAPI. Keep everything on the user's own computer. ----------------
def create_app(path=DATA_PATH):
    store = Store(path)
    reviews = ReviewBook(store)
    research = Research()
    evidence = EvidenceBook(store, ROOT / "samples")
    ledger = store.ledger

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            research.drafter.close()
            store.db.close()

    app = FastAPI(
        title="ClauseTrace AI", version=ENGINE_VERSION, docs_url=None, redoc_url=None,
        openapi_url=None, lifespan=lifespan
    )
    token = secrets.token_urlsafe(24)

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if (
            not re.fullmatch(r"(?:localhost|127\.0\.0\.1|testserver)(?::\d{1,5})?", host)
            or (origin and origin != "http://" + host)
            or (
                request.url.path.startswith("/api/")
                and request.headers.get("X-Local-Token") != token
            )
        ):
            return JSONResponse({"detail": "Open the app from its local address."}, 403)
        path = request.url.path
        # Uvicorn validates HTTP framing. File routes count actual streamed bytes.
        binary = path in ("/api/upload", "/api/inspect", "/api/verify") or path.startswith("/api/match/")
        if request.method == "POST" and not binary:
            size = request.headers.get("content-length", "")
            if not size.isdecimal() or "transfer-encoding" in request.headers:
                return JSONResponse({"detail": "Send a JSON body with a known length."}, 411)
            if len(size) > 8 or int(size) > 32768:
                return JSONResponse({"detail": "JSON request exceeds 32 KiB."}, 413)
        response = await call_next(request)
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"
            + token
            + "'; connect-src 'self'; img-src data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def bad_input(request: Request, exc: RequestValidationError):
        return JSONResponse({"detail": "Check the request fields and try again."}, 422)

    @app.exception_handler(ValueError)
    async def invalid(request: Request, exc: ValueError):
        return JSONResponse({"detail": str(exc)[:200]}, 400)

    @app.get("/", response_class=HTMLResponse)
    def home():
        return UI.replace("__LOCAL_TOKEN__", token)

    @app.get("/api/state")
    def state():
        with store.lock:
            return store.state()

    @app.get("/api/inspect/sample")
    def inspect_sample():
        paths = [ROOT / "samples" / f"Internship-{name}.pdf" for name in ("Original", "Revised")]
        return inspect_files(*(p.read_bytes() for p in paths), previews=True)

    @app.post("/api/inspect")
    async def inspect(request: Request, split: int = Query(default=0, ge=0, le=MAX_BYTES)):
        data = await read_payload(request, MAX_BYTES + split)
        if split and split >= len(data):
            raise ValueError("Choose a nonempty second file.")
        return await run_in_threadpool(inspect_files, data[:split] if split else data,
                                       data[split:] if split else None, previews=True)

    @app.post("/api/upload")
    async def upload(request: Request, name: str = Query(min_length=1, max_length=180)):
        payload = await read_payload(request)

        def index_file():
            ocr = []
            pages = read_pages(name, payload, ocr)
            with store.lock:
                key, msg = store.add(name, payload, (pages, ocr))
                return {"id": key, "status": msg, "ocr": ocr}

        return await run_in_threadpool(index_file)

    @app.delete("/api/document/{doc}")
    def remove(doc: str):
        with store.lock:
            store.remove(doc)
            reviews.invalidate(doc)
            evidence.invalidate(doc)
            return {"removed": True}

    @app.get("/api/document/{doc}")
    def page(doc: str, page: int = Query(default=1, ge=1)):
        with store.lock:
            (title, pages), _index = store.by_doc(doc)
            if page > len(pages):
                raise ValueError("Page number out of range.")
            return dict(
                title=title,
                pages=len(pages),
                page=page,
                text=pages[page - 1],
                ocr=page in ledger.metadata(doc)["ocr_pages"],
            )

    @app.get("/api/summary/{doc}")
    def summary(doc: str):
        with store.lock:
            (title, _), index = store.by_doc(doc)
            return {"title": title, "lines": index.summary(doc)}

    @app.post("/api/research")
    def research_ask(body: ResearchQuestion):
        return research.ask(store, body.q, body.sample, body.doc, body.previous, body.draft)

    @app.post("/api/ask")
    def ask(body: Question):
        with store.lock:
            result = store.ask(body.q, body.sample, body.doc)
            result["alerts"] = [] if body.doc else evidence.alerts(body.sample, result)
            return result

    @app.post("/api/compare")
    def compare(body: Comparison):
        with store.lock:
            if not body.left or not body.right or body.left == body.right:
                raise ValueError("Pick two different documents.")
            return [store.ask(body.q, body.sample, k, False) for k in (body.left, body.right)]

    @app.post("/api/rate")
    def rate(body: Rating):
        with store.lock:
            store.rate(body.doc, body.q, body.page, body.position, body.positive)
            return {"votes": store.votes}

    @app.delete("/api/history")
    def clear():
        with store.lock, store.db:
            store.db.execute("DELETE FROM history")
            return {"cleared": True}

    @app.delete("/api/votes")
    def reset():
        with store.lock:
            with store.db:
                store.db.execute("DELETE FROM votes")
                model = store.fit_ranker()
            store.model, store.votes = model
            return {"reset": True}

    @app.get("/api/eval")
    def benchmark():
        with store.lock:
            return evaluate()

    @app.post("/api/changes")
    def changes(body: DocumentPair):
        with store.lock:
            return reviews.compare(body.sample, body.left, body.right)

    @app.post("/api/decide")
    def decide(body: Decision):
        with store.lock:
            return reviews.record(
                body.sample, body.left, body.right, body.change_id, body.done, body.note
            )

    @app.post("/api/report", response_class=HTMLResponse)
    def report(body: DocumentPair):
        with store.lock:
            return export_html(reviews.compare(body.sample, body.left, body.right))

    @app.post("/api/evidence")
    def compare_evidence(body: Selection):
        with store.lock:
            return evidence.compare(body.sample, body.ids)

    @app.post("/api/resolve")
    def resolve(body: Resolution):
        with store.lock:
            return evidence.save(body.sample, body.ids, body.signature, body.ref, body.note)

    @app.post("/api/export/{kind}")
    def export(kind: str, body: Selection):
        if kind not in ("html", "json", "summary"):
            raise ValueError("Choose HTML, summary or signed JSON.")
        with store.lock:
            result = evidence.compare(body.sample, body.ids)
            if kind == "summary":
                counts = review_summary(result)
                with store.db:
                    ledger.log("Review counts exported", body.ids, counts)
                return counts
            proof = ledger.snapshot(result)
        if kind == "html":
            return HTMLResponse(render_report(proof["report"]))
        return proof

    @app.get("/api/audit")
    def audit():
        with store.lock:
            return ledger.audit(store.docs)

    @app.post("/api/match/{doc}")
    async def match(doc: str, request: Request):
        data = await read_payload(request)
        with store.lock:
            return {"matched": ledger.match(doc, data)}

    @app.post("/api/verify")
    async def verify_export(request: Request):
        data = await read_payload(request)
        fingerprint = await run_in_threadpool(verify, data)
        return {"fingerprint": fingerprint, "local": ledger.fingerprint == fingerprint}

    return app


class Question(BaseModel):
    q: str = Field(min_length=1, max_length=500)
    sample: bool = True
    doc: str = ""


class ResearchQuestion(Question):
    draft: bool = True
    previous: str = Field(default="", max_length=500)


class Comparison(Question):
    left: str
    right: str


class Rating(Question):
    page: int = Field(ge=1)
    position: int = Field(ge=0)
    positive: bool


def self_test():
    """Run offline checks without touching the user's actual library."""
    from tempfile import TemporaryDirectory

    def check(condition, label):
        if not condition:
            raise AssertionError(label)
        print("PASS", label)

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "test.sqlite"
        store = Store(path)
        q = "How long can I borrow a laptop?"
        a = store.ask(q, True, "north")
        b = store.ask(q, True, "south")
        check(a["accepted"] and "7 days" in a["hits"][0]["quote"], "North Campus policy")
        check(b["accepted"] and "14 days" in b["hits"][0]["quote"], "South Campus policy")
        check(
            not store.ask("Is there a dolphin sanctuary?", True)["accepted"], "Unsupported question"
        )
        check(not store.ask(q, False)["hits"], "Sample and personal libraries stay separate")
        content = (
            b"Introduction to daily exercise.\fThe orange bicycle is parked beside the bakery."
        )
        key, _ = store.add("notes.txt", content)
        check(
            store.add("again.txt", content)[0] == key and len(store.docs) == 1,
            "Duplicate detection",
        )
        item = store.ask("Where is the orange bicycle?", False)["hits"][0]
        check(item["page"] == 2 and item["quote"] in store.docs[key][1][1], "Page citation")
        coef = store.model.coef_.copy()
        store.rate(key, "Where is the orange bicycle?", 2, 0, False)
        check(not np.allclose(coef, store.model.coef_), "Feedback changes the ranker")
        store.rate(key, "Where is the orange bicycle?", 2, 0, True)
        check(store.votes == 1, "Updating a vote does not duplicate it")
        store.db.close()
        s = Store(path)
        check(s.votes == 1 and key in s.docs, "SQLite persistence")
        s.remove(key)
        check(not s.mine.n and s.votes == 0, "Document and vote removal")
        s.db.close()
    for name, data in [("f.pdf", b"bad PDF"), ("e.txt", b""), ("bad.exe", b"hello")]:
        try:
            read_pages(name, data)
            raise AssertionError("Should not accept " + name)
        except ValueError:
            print("PASS Rejected", name)
    a = evaluate()
    check(a["known"] == 15 and a["unknown"] == 5, "Benchmark integrity")


def main():
    cli = argparse.ArgumentParser(description="ClauseTrace AI • local document search")
    cli.add_argument("--port", type=int, default=8765)
    cli.add_argument(
        "--db", type=Path, default=DATA_PATH, help="SQLite location, default %(default)s"
    )
    cli.add_argument("--no-browser", action="store_true")
    cli.add_argument("--eval", action="store_true", help="Print the offline benchmark as JSON")
    cli.add_argument("--self-test", action="store_true", help="Test in temporary storage")
    args = cli.parse_args()
    if args.self_test:
        self_test()
        return
    if args.eval:
        print(json.dumps(evaluate(), indent=2))
        return
    if not 1024 <= args.port <= 65535:
        cli.error("Choose a port between 1024 and 65535.")
    try:
        app = create_app(args.db)
    except (ValueError, sqlite3.Error, OSError) as exc:
        cli.error(f"Cannot open workspace: {exc}")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", args.port))
        except OSError as exc:
            sock.bind(("127.0.0.1", 0))
            args.port = sock.getsockname()[1]
        url = "http://127.0.0.1:" + str(args.port)
        print(
            "ClauseTrace AI    " + url + "\nLocal data    " + str(args.db) + "\nStop with Ctrl+C",
            flush=True,
        )
        if not args.no_browser:
            threading.Timer(1.1, lambda: webbrowser.open(url)).start()
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        server.run(sockets=[sock])


if __name__ == "__main__":
    main()
