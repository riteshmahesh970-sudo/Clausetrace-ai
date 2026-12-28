from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch

from compare_files import compare_files, main, summary
from engine import ROOT, Store
from evidence import EvidenceBook
from evidence_report import render_report
from verify_report import canonical, verify, verify_sources

SAMPLES = ROOT / "samples"
FILES = sorted(SAMPLES.glob("Internship-*.pdf"))


class Exports(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.db.close)
        self.ledger = self.store.ledger
        self.book = EvidenceBook(self.store, SAMPLES)
        self.sample = self.book.compare(True, ["early", "late"])

    def test_check_all_originals_in_any_order(self):
        data = canonical(self.ledger.snapshot(self.sample))
        key = self.ledger.fingerprint
        self.assertEqual(verify(data), key)
        self.assertEqual(verify_sources(data, FILES[::-1], key), key)
        for wrong in [FILES[:1], FILES + [FILES[0]], FILES[:1] * 2,
                      [FILES[0], SAMPLES / "Placement-FAQ.pdf"]]:
            with self.assertRaises(ValueError):
                verify_sources(data, wrong)
        with self.assertRaises(ValueError):
            verify_sources(data, FILES, "other key")

    def test_counts_cannot_leak_notes_source_text_or_key(self):
        g = self.sample["groups"][1]
        result = self.book.save(True, ["early", "late"], g["signature"], g["refs"][0]["ref"],
                                "Confidential alumni list")
        counts = summary(result)
        self.assertEqual(counts["reviewed"], 1)
        self.assertEqual(counts["counts"]["different"], 3)
        output = json.dumps(counts)
        for field in ["Confidential", "Internship", "7.5", "CGPA", "deadline", "sha256",
                      g["signature"], self.ledger.fingerprint]:
            self.assertNotIn(field, output)
        self.assertIn("different values", render_report(self.ledger.snapshot(result)["report"]))

    def test_no_export_event_after_failed_signature(self):
        with patch("ledger.sign", side_effect=ValueError):
            with self.assertRaises(ValueError):
                self.ledger.snapshot(self.sample)
        self.assertEqual(self.ledger.check()["count"], 0)

    def test_changed_text_and_inconsistent_log_block_signature(self):
        ids = [self.store.add(p.name, p.read_bytes())[0] for p in FILES]
        data = self.book.compare(False, ids)
        valid = self.ledger.snapshot(data)
        self.assertEqual(verify_sources(canonical(valid), FILES), self.ledger.fingerprint)
        with self.store.db:
            self.store.db.execute("UPDATE docs SET pages='[]'")
        with self.assertRaisesRegex(ValueError, "indexed text"):
            self.ledger.snapshot(data)
        with self.store.db:
            self.store.db.execute("UPDATE activity SET action='corrupt' WHERE n=1")
        with self.assertRaisesRegex(ValueError, "Activity"):
            self.ledger.snapshot(self.sample)

    def test_cli_review_flag_and_default_minimal_output(self):
        with redirect_stdout(StringIO()) as captured:
            self.assertEqual(main(["--fail-on-review", *map(str, FILES)]), 1)
        self.assertTrue(json.loads(captured.getvalue())["needs_review"])
        self.assertNotIn("Internship", captured.getvalue())
        with redirect_stdout(StringIO()) as captured:
            self.assertEqual(main(["--full", *map(str, FILES)]), 0)
        self.assertIn("Internship-Original.pdf", captured.getvalue())
        with self.assertRaises(ValueError):
            compare_files([FILES[0], FILES[0]])

    def test_missing_or_no_evidence_requires_review(self):
        ids = [self.store.add(f"{i}.txt", t.encode())[0] for i, t in enumerate(
            ["Notice period is 3 days.", "Notice period is three days.",
             "Unrelated travel expenses.", "Outdoor sports club."])]
        self.assertFalse(summary(self.book.compare(False, ids[:2]))["needs_review"])
        self.assertTrue(summary(self.book.compare(False, ids))["needs_review"])
        self.assertTrue(summary(self.book.compare(False, ids[2:]))["needs_review"])
