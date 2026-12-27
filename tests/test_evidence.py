"""Regression tests for the evidence workflow, file integrity and offline OCR."""

from io import BytesIO
from pathlib import Path
import tempfile
import unittest
import json

import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter

from engine import Store, ROOT, read_pages
from evidence import EvidenceBook, extract
from evidence_report import render_report
from verify_report import canonical, verify, digest

SAMPLES = ROOT / "samples"
KEYS = ["early", "late", "faq"]


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "session.sqlite"
        self.open()

    def open(self):
        self.store = Store(self.path)
        self.book = EvidenceBook(self.store, SAMPLES)
        self.ledger = self.store.ledger

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def sample(self):
        return self.book.compare(True, KEYS)

    def ingest(self, *texts):
        return [
            self.store.add(f"example-{i}.txt", text.encode())[0] for i, text in enumerate(texts)
        ]

    def test_mixed_majorities_and_matching_duration(self):
        r = self.sample()
        self.assertEqual(r["counts"], {"different": 3, "aligned": 1})
        self.assertEqual([s["matches"] for s in r["sources"]], [4, 4, 4])
        self.assertEqual([s["skipped"] for s in r["sources"]], [0, 0, 0])
        self.assertEqual([v["value"] for v in r["groups"][1]["refs"]], ["7.5", "7.0", "7.5"])
        self.assertEqual({v["value"] for v in r["groups"][-1]["refs"]}, {"8 weeks"})
        self.assertTrue(all(g["decision"] is None for g in r["groups"]))

    def test_citations_and_full_fingerprints(self):
        r = self.sample()
        for group in r["groups"]:
            for ref in group["refs"]:
                pages = self.store.by_doc(ref["doc"])[0][1]
                self.assertIn(ref["quote"], pages[ref["page"] - 1])
        for src in r["sources"]:
            self.assertEqual(src["sha256"], digest((SAMPLES / src["name"]).read_bytes()))

    def test_identity_and_decision_scope(self):
        g = self.sample()["groups"][1]
        ref = g["refs"][1]["ref"]
        self.book.save(True, KEYS, g["signature"], ref, "Check admissions")
        fingerprint = self.ledger.fingerprint
        self.store.db.close()
        self.open()
        self.assertEqual(self.ledger.fingerprint, fingerprint)
        decision = self.book.compare(True, KEYS[::-1])["groups"][1]["decision"]
        self.assertEqual(decision["note"], "Check admissions")
        self.assertIsNone(self.book.compare(True, KEYS[:2])["groups"][1]["decision"])
        self.book.save(True, KEYS, g["signature"], "", "")
        self.assertIsNone(self.sample()["groups"][1]["decision"])

    def test_reject_cross_library_duplicate_and_invalid_reference(self):
        key = self.ingest("A private application notice.")[0]
        for sample, keys in [
            (True, ["early", key]),
            (True, ["late", "late"]),
            (False, ["early", "late"]),
            (True, ["faq"]),
            (True, ["late"] * 9),
        ]:
            with self.assertRaises(ValueError):
                self.book.compare(sample, keys)
        with self.assertRaises(ValueError):
            self.book.save(True, KEYS, self.sample()["groups"][0]["signature"], "made-up", "")
        with self.assertRaises(ValueError):
            self.book.save(True, KEYS, "stale", "late-1", "")

    def test_scoped_removal_preserves_other_notes(self):
        keys = self.ingest("Minimum CGPA is 6.0.", "Minimum CGPA is 7.5.", "Minimum CGPA is 8.0.")
        for pair in (keys[:2], keys[1:]):
            g = self.book.compare(False, pair)["groups"][0]
            self.book.save(False, pair, g["signature"], g["refs"][0]["ref"], "Personal review")
        self.store.remove(keys[0])
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM choices").fetchone()[0], 1)
        self.assertIsNone(self.ledger.metadata(keys[0])["sha256"])
        self.assertTrue(self.ledger.check()["valid"])

    def test_normalize_forms_and_preserve_distinct_time_and_units(self):
        keys = self.ingest(
            "Apply by 19 February 2027 at 5 pm. A monthly stipend of ₹12,000 is paid. Minimum CGPA is 7.00.",
            "Applications close on 2027-02-19 at 17:00. The stipend is INR 12000.00 per month. Minimum CGPA is 7.",
        )
        self.assertEqual(self.book.compare(False, keys)["counts"], {"aligned": 3})
        other = self.ingest("Apply by 19 Feb 2027 at 6 pm. The stipend is INR 12000 per year.")[0]
        self.assertEqual(
            self.book.compare(False, [keys[0], other])["counts"],
            {"different": 1, "context": 1, "single": 1},
        )

    def test_cannot_assume_equivalence_without_time_zone(self):
        keys = self.ingest(
            "Apply by 19 February 2027 at 5 pm IST.", "Apply by 19 February 2027 at 5 pm."
        )
        self.assertEqual(self.book.compare(False, keys)["counts"], {"context": 1})

    def test_policy_fields(self):
        vals = {
            r["field"]: r["value"]
            for r in extract(
                [
                    "Application fee is Rs. 500. A security deposit of INR 1,20,000 is payable. The minimum attendance is 85%. Notice period is thirty days. Payment due within 15 business days."
                ]
            )[0]
        }
        self.assertEqual(
            vals,
            {
                "fee": "INR 500",
                "deposit": "INR 120,000",
                "attendance": "85%",
                "notice": "30 days",
                "payment": "15 business days",
            },
        )

    def test_skip_invalid_ambiguous_and_missing(self):
        for sentence in [
            "Apply by 31 February 2027.",
            "Apply by 12/02/27.",
            "Apply by 19 February 2027 at 29:25.",
            "Application deadline moved from 1 Jan 2027 to 2 Jan 2027.",
            "Minimum CGPA is 7 or 8.",
            "Minimum CGPA is 14.",
            "A monthly stipend of INR 15,000-18,000 is offered.",
            "Stipend is INR 2 lakh.",
            "Minimum attendance is 150%.",
            "We need 8 weeks to respond.",
            "The room costs 500.",
            "How much is the stipend?",
            "700 days in the office.",
        ]:
            with self.subTest(sentence=sentence):
                self.assertFalse(extract([sentence])[0])

    def test_uncertain_and_multiple_values(self):
        pair = self.ingest(
            "Application fee is INR 400. Application fee is INR 250 for alumni.",
            "Application fee is INR 400.",
        )
        self.assertEqual(self.book.compare(False, pair)["counts"], {"context": 1})
        key = self.ingest("Application fee is not INR 400.")[0]
        self.assertEqual(self.book.compare(False, [pair[1], key])["counts"], {"context": 1})

    def test_plain_text_fields_and_coverage_cap(self):
        pages = read_pages(
            "terms.txt", b"Minimum CGPA: 7.0\nStipend: INR 1000\nNotice period: 10 days"
        )
        self.assertEqual(len(extract(pages)[0]), 3)
        rows, skipped = extract(["\n".join(["Minimum CGPA is 7.0."] * 15)])
        self.assertEqual((len(rows), skipped), (12, 3))

    def test_search_gives_conflict_alert_and_explanation(self):
        for question, expected in [
            ("What is the minimum CGPA?", "cgpa"),
            ("When is the application deadline?", "deadline"),
            ("What is the monthly stipend?", "stipend"),
        ]:
            answer = self.store.ask(question, True)
            notice = self.book.alerts(True, answer)[0]
            self.assertEqual(notice["field"], expected)
            self.assertEqual(notice["ids"], KEYS)
            self.assertEqual(len(answer["hits"][0]["contributions"]), 7)
        self.assertEqual(
            self.book.alerts(True, self.store.ask("Where is the nearest aquarium?", True)), []
        )

    def test_signature_edit_mismatch_and_wrong_key(self):
        item = self.ledger.snapshot(self.sample())
        self.assertEqual(verify(canonical(item), self.ledger.fingerprint), self.ledger.fingerprint)
        with self.assertRaises(ValueError):
            verify(canonical(item), "00" * 32)
        item["report"]["groups"][0]["refs"][0]["page"] = 500
        with self.assertRaises(ValueError):
            verify(canonical(item))

    def test_json_input_validation(self):
        for data in [
            b"[]",
            b"null",
            b"{}",
            b'{"a":1,"a":2}',
            b"unreadable",
            b'{"signature":"bad"}',
        ]:
            with self.assertRaises(ValueError):
                verify(data)

    def test_audit_log_and_file_integrity(self):
        value = "The internship lasts 8 weeks."
        key = self.ingest(value)[0]
        self.assertTrue(self.ledger.match(key, value.encode()))
        self.assertFalse(self.ledger.match(key, b"a different document"))
        self.assertTrue(self.ledger.audit(self.store.docs)["files"][0]["consistent"])
        self.assertTrue(self.ledger.check()["valid"])
        self.store.db.execute("UPDATE activity SET action='Unrecorded' WHERE n=1")
        self.store.db.execute("UPDATE docs SET pages='[]'")
        check = self.ledger.audit(self.store.docs)
        self.assertFalse(check["chain"]["valid"])
        self.assertFalse(check["files"][0]["consistent"])

    def test_html_output_escapes_notes_and_json_omits_secret(self):
        g = self.sample()["groups"][0]
        result = self.book.save(
            True, KEYS, g["signature"], g["refs"][0]["ref"], "<em>Check me</em>"
        )
        item = self.ledger.snapshot(result)
        self.assertIn("&lt;em&gt;Check me&lt;/em&gt;", render_report(item["report"]))
        self.assertNotIn("<em>Check me</em>", render_report(item["report"]))
        self.assertNotIn("private_key", json.dumps(item))
        self.assertNotIn("Check me", json.dumps(self.ledger.audit({})))

    def test_real_mixed_pdf_ocr_and_manual_review_flag(self):
        output = BytesIO()
        writer = PdfWriter()
        writer.add_page(PdfReader(SAMPLES / "Internship-Original.pdf").pages[0])
        writer.add_page(PdfReader(SAMPLES / "Scanned-FAQ.pdf").pages[0])
        writer.write(output)
        key, _ = self.store.add("mixed.pdf", output.getvalue())
        self.assertEqual(self.ledger.metadata(key)["ocr_pages"], [2])
        self.assertIn("15,000", self.store.docs[key][1][1])
        other = self.ingest("The monthly stipend is INR 15,000.")[0]
        g = next(
            g for g in self.book.compare(False, [key, other])["groups"] if g["field"] == "stipend"
        )
        self.assertEqual(g["status"], "context")
        self.assertTrue(g["refs"][0]["ocr"])

    def test_image_upload(self):
        with pdfium.PdfDocument(SAMPLES / "Placement-FAQ.pdf") as pdf:
            img = pdf[0].render(scale=2.0).to_pil().convert("RGB")
        for ext, fmt in [("jpg", "JPEG"), ("png", "PNG")]:
            buf = BytesIO()
            img.save(buf, fmt)
            used = []
            self.assertIn("15,000", read_pages("screenshot." + ext, buf.getvalue(), used)[0])
            self.assertEqual(used, [1])
        with self.assertRaises(ValueError):
            read_pages("not-really.png", b"not an image")

    def test_scan_cap(self):
        out = BytesIO()
        writer = PdfWriter()
        scanned = PdfReader(SAMPLES / "Scanned-FAQ.pdf").pages[0]
        for _ in range(11):
            writer.add_page(scanned)
        writer.write(out)
        with self.assertRaisesRegex(ValueError, "10 pages"):
            read_pages("many.pdf", out.getvalue())


if __name__ == "__main__":
    unittest.main()
