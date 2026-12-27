"""Run from the project root with python -m unittest discover -s tests -v."""

from pathlib import Path
import tempfile
import unittest
import io

from pypdf import PdfWriter
from engine import NOTICES, Store, ROOT, read_pages
from revisions import ReviewBook, compare_pages
from report import export_html


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.sqlite"
        self.store = Store(self.path)
        self.book = ReviewBook(self.store)

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def run_demo(self):
        return self.book.compare(True, "early", "late")

    def test_five_changes_in_pdfs(self):
        data = self.run_demo()
        self.assertEqual(data["counts"], dict(edited=3, added=1, removed=1))
        edited = [c for c in data["items"] if c["kind"] == "edited"]
        self.assertEqual([c["topic"] for c in edited], ["Deadline", "Eligibility", "Stipend"])
        for c, a, b, pg in zip(edited, ["12", "7.5", "12,000"], ["19", "7.0", "15,000"], [1, 1, 2]):
            for key, number in (("before", a), ("after", b)):
                ref = c[key]
                self.assertEqual(ref["page"], pg)
                self.assertIn([number, True], ref["parts"])

    def test_every_highlight_matches_source(self):
        for item in self.run_demo()["items"]:
            for key, source in [("before", "early"), ("after", "late")]:
                ref = item[key]
                if ref:
                    self.assertIn(ref["text"], NOTICES[source][1][ref["page"] - 1])
                    self.assertEqual("".join(x for x, _ in ref["parts"]), ref["text"])

    def test_repeat_occurrences_across_pages(self):
        result = compare_pages(["Turn in the form.", "Turn in the form."], ["Turn in the form."])
        self.assertEqual(result["unchanged"], 1)
        self.assertEqual(result["items"][0]["kind"], "removed")

    def test_moved_sentences(self):
        a = ["Submit the invoice.", "Include a receipt."]
        self.assertEqual(compare_pages(a, a[::-1])["items"], [])

    def test_same_text_ignores_space(self):
        self.assertFalse(compare_pages(["Due on 3 March."], ["Due  on 3 March."])["items"])

    def test_modified_page_number(self):
        c = compare_pages(
            ["The meeting is scheduled for 5 April."],
            ["Welcome.", "The meeting is scheduled for 6 April."],
        )
        edit = next(v for v in c["items"] if v["kind"] == "edited")
        self.assertEqual((edit["before"]["page"], edit["after"]["page"]), (1, 2))

    def test_reversing_sources(self):
        old = self.run_demo()
        new = self.book.compare(True, "late", "early")
        removed = next(i["before"]["text"] for i in old["items"] if i["kind"] == "removed")
        self.assertEqual(
            removed, next(i["after"]["text"] for i in new["items"] if i["kind"] == "added")
        )

    def test_saved_and_reopened(self):
        key = self.run_demo()["items"][0]["id"]
        self.book.record(True, "early", "late", key, True, "Check the portal")
        self.store.db.close()
        self.store = Store(self.path)
        self.book = ReviewBook(self.store)
        item = self.run_demo()["items"][0]
        self.assertEqual((item["done"], item["note"]), (True, "Check the portal"))
        self.assertFalse(any(i["done"] for i in self.book.compare(True, "late", "early")["items"]))

    def test_reject_invalid_pair(self):
        for pair in [(True, "north", "north"), (True, "north", "absent"), (False, "early", "late")]:
            with self.assertRaises(ValueError):
                self.book.compare(*pair)

    def test_unknown_review_id(self):
        with self.assertRaises(ValueError):
            self.book.record(True, "early", "late", "missing", True, "note")

    def test_actual_pdf_upload_same_filename(self):
        ids = [
            self.store.add("offer.pdf", (ROOT / "samples" / name).read_bytes())[0]
            for name, _ in NOTICES.values()
        ]
        data = self.book.compare(False, *ids)
        self.assertEqual(len(data["items"]), 5)
        self.assertNotEqual(data["sources"][0]["name"], data["sources"][1]["name"])
        self.book.record(False, *ids, data["items"][0]["id"], True, "Reminder")
        self.store.remove(ids[0])
        self.assertFalse(self.store.db.execute("SELECT * FROM decisions").fetchall())
        with self.assertRaises(ValueError):
            self.book.compare(False, *ids)

    def test_no_text_in_pdf(self):
        pdf = PdfWriter()
        pdf.add_blank_page(width=450, height=700)
        buf = io.BytesIO()
        pdf.write(buf)
        with self.assertRaisesRegex(ValueError, "OCR"):
            read_pages("scan.pdf", buf.getvalue())

    def test_report_escapes_text(self):
        key = self.run_demo()["items"][0]["id"]
        self.book.record(True, "early", "late", key, True, "<em>Important & urgent</em>")
        html = export_html(self.run_demo())
        self.assertIn("&lt;em&gt;Important &amp; urgent", html)
        self.assertIn("1 of 5", html)
        self.assertIn("<ins>19</ins>", html)

    def test_unsupported_specifics(self):
        for question in (
            "What is the interview location?",
            "When is the technical interview?",
            "What is the phone number for the placement office?",
        ):
            self.assertFalse(self.store.ask(question, True)["accepted"])

    def test_search_versions(self):
        for key, date in (("early", "12 February"), ("late", "19 February")):
            answer = self.store.ask("When is the application deadline?", True, key)
            self.assertTrue(answer["accepted"])
            self.assertIn(date, answer["hits"][0]["quote"])
            self.assertEqual(answer["hits"][0]["page"], 1)


if __name__ == "__main__":
    unittest.main()
