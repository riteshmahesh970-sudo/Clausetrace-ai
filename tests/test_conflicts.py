"""Synthetic cases that can otherwise hide a disagreement."""

import unittest
from engine import ROOT, Store
from evidence import EvidenceBook, extract, period


class NumberTests(unittest.TestCase):
    def test_normalize_compounds(self):
        for text, expected in (
            ("twenty-one days", "21 days"),
            ("forty five days", "45 days"),
            ("seventy‑one working days", "71 working days"),
            ("eighty-eight business days", "88 business days"),
            ("ninety nine months", "99 months"),
            ("1 calendar day", "1 calendar day"),
            ("three-week", "3 weeks"),
        ):
            with self.subTest(text=text):
                self.assertEqual(period(text), expected)

    def test_never_take_the_suffix(self):
        for text in [
            "one hundred and five days", "twenty or thirty days", "one to two weeks",
            "one and a half years", "2.5 months", "1/2 day", "15–25 days", "0 days",
            "-5 days", "12 months and 1 day", "10101 days", "a quarter of one year",
        ]:
            with self.subTest(text=text):
                self.assertIsNone(period(text))

    def test_unknown_time_details_are_not_dropped(self):
        for tail in ["17:30 CET", "17:30 UTC+02:00", "17:30:45", "noon", "5 p.m."]:
            with self.subTest(tail=tail):
                self.assertFalse(extract(["Apply by 2 May 2028 at " + tail])[0])

    def test_explicit_policy_labels_only(self):
        rows, _ = extract(["Probation period is 3 months. Refund window is fourteen days.\n"
                           "Data retention period is two years. We will respond in three days."])
        self.assertEqual({r["field"]: r["value"] for r in rows},
                         {"probation": "3 months", "refund": "14 days", "retention": "2 years"})


class ConflictTests(unittest.TestCase):
    def setUp(self):
        store = Store(":memory:")
        self.addCleanup(store.db.close)
        self.book = EvidenceBook(store, ROOT / "samples")

    def compare(self, *texts):
        keys = [self.book.store.add(f"doc-{i}.txt", text.encode())[0] for i, text in enumerate(texts)]
        return self.book.compare(False, keys)

    def test_real_conflict_despite_same_last_digit(self):
        result = self.compare("Notice period is twenty-one days.", "Notice period is 1 day.")
        group = result["groups"][0]
        self.assertEqual(group["status"], "different")
        self.assertEqual([r["value"] for r in group["refs"]], ["21 days", "1 day"])
        self.assertIn("different values", group["reasons"][0])

    def test_missing_and_unclear_are_explicit(self):
        result = self.compare("Notice period is 30 days.", "Notice period is thirty days.",
                              "Notice period is 20 to 30 days.")
        group = result["groups"][0]
        self.assertEqual(group["status"], "context")
        self.assertEqual(group["missing_sources"], [result["sources"][2]["id"]])
        self.assertEqual(result["sources"][2]["skipped_fields"], {"notice": 1})
        self.assertIn("unclear", group["reasons"][0])

    def test_explanations_for_incompatible_claims(self):
        for a, b, why in (
            ("Payment due within 5 days.", "Payment due within five business days.", "day types"),
            ("Monthly stipend is $500.", "Stipend is INR 500 per year.", "Currencies"),
            ("Probation period is up to 3 months.", "Probation period is 3 months.", "condition"),
            ("Apply by 1 Oct 2028.", "Apply by 1 Oct 2028 at 5 pm.", "time of day"),
        ):
            with self.subTest(reason=why):
                g = self.compare(a, b)["groups"][0]
                self.assertEqual(g["status"], "context")
                self.assertIn(why, " ".join(g["reasons"]))

    def test_truncation_never_hides_an_exception(self):
        first = "Notice period is 30 days. " * 12 + "Notice period is 45 days."
        r = self.compare(first, "Notice period is thirty days.")
        self.assertEqual(r["groups"][0]["status"], "context")
        self.assertEqual(r["sources"][0]["skipped_fields"], {"notice": 1})
