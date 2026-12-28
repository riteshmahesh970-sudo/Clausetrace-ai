import os
import unittest

from engine import ROOT, Store
from evidence import EvidenceBook, extract
from verify_report import verify, canonical


class PolicyLanguage(unittest.TestCase):
    def setUp(self):
        store = Store(":memory:")
        self.addCleanup(store.db.close)
        self.book = EvidenceBook(store, ROOT / "samples")

    def pair(self, *texts):
        ids = [self.book.store.add(f"{i}.txt", text.encode())[0] for i, text in enumerate(texts)]
        return self.book.compare(False, ids)

    def test_runtime_setting_precedes_import(self):
        self.assertEqual(os.environ["ORT_DISABLE_TELEMETRY"], "1")
        launcher = (ROOT / "Start-ClauseTrace.cmd").read_bytes()
        self.assertLess(launcher.index(b"ORT_DISABLE_TELEMETRY=1"), launcher.index(b"rapidocr"))

    def test_opposing_clauses_and_signed_quotes(self):
        r = self.pair("Employees may work remotely.", "Remote work is prohibited for employees.")
        g = r["groups"][0]
        self.assertEqual((g["field"], g["status"]), ("remote", "different"))
        self.assertEqual([a["value"] for a in g["refs"]], ["Allowed", "Prohibited"])
        self.assertEqual(g["refs"][1]["quote"], "Remote work is prohibited for employees.")
        ledger = self.book.store.ledger
        self.assertEqual(verify(canonical(ledger.snapshot(r))), ledger.fingerprint)

    def test_no_false_permission_or_duty(self):
        for a, b, expected in (
            ("Staff must not record meetings.", "Staff cannot record meetings.", "aligned"),
            ("Students may use AI tools.", "Students cannot use generative AI tools.", "context"),
            ("Students may use AI tools.", "Students cannot use AI tools.", "different"),
            ("Remote work is not required.", "Remote work is mandatory.", "different"),
            ("Use of AI tools is permitted.", "AI tools are mandatory.", "context"),
            ("Employees may work remotely.", "Interns must not work from home.", "context"),
            ("Staff may work remotely with approval.", "Staff may not work remotely.", "context"),
            ("Employees may hold a second job.", "Employees must not take a second job.", "different"),
            ("Employees may work remotely.", "Remote work is permitted.", "context"),
            ("Monthly salary is INR 30,000.", "Salary is INR 80,000 per month.", "different"),
            ("Salary is INR 30,000.", "Salary is USD 30,000.", "context"),
            ("Monthly base salary is INR 30,000.", "Monthly net salary is INR 30,000.", "context"),
        ):
            with self.subTest(a=a, b=b):
                self.assertEqual(self.pair(a, b)["groups"][0]["status"], expected)

    def test_ambiguous_clauses_count_as_gaps(self):
        claims, skipped = extract(["Remote work may or may not be allowed.\nIs remote work permitted?"])
        self.assertEqual((claims, skipped), ([], 1))
        self.assertFalse(extract(["Staff may not only work remotely but also attend."])[0])
