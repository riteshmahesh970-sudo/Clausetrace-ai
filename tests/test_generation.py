import unittest
from unittest.mock import Mock

from generation import Drafter, plausible


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.ai = Drafter()
        self.lead = {"id": "S1", "quote": "The minimum CGPA for applicants is 7.0."}
        self.ai.generate = Mock(return_value="The minimum CGPA is 7.0.")

    def test_citation_is_assigned_by_application(self):
        result = self.ai.answer([self.lead], "Which minimum?", "How can I apply?")
        self.ai.generate.assert_called_once_with("Which minimum?", "How can I apply?", self.lead["quote"])
        self.assertEqual(result["citation"], "S1")
        self.assertEqual(result["mode"], "generated")

    def test_no_generation_on_gaps_or_conflicts(self):
        self.assertEqual(self.ai.answer([], "Unknown")["mode"], "no_match")
        self.assertEqual(self.ai.answer([self.lead], "CGPA", enabled=False)["mode"], "quotes")
        for left, right in [
            (self.lead["quote"], "Minimum CGPA is 7.5."),
            ("Employees may work remotely.", "Employees must not work from home."),
            ("Staff can record meetings.", "Staff cannot record meetings."),
            ("Remote work is forbidden.", "Remote work is permitted."),
        ]:
            result = self.ai.answer([{"quote": left}, {"quote": right}], "What applies?")
            self.assertEqual(result, {"mode": "disagreement"})
        self.ai.generate.assert_not_called()

    def test_no_unverified_output_on_runtime_error(self):
        self.ai.generate.side_effect = RuntimeError("untrusted details")
        self.assertEqual(self.ai.answer([self.lead], "CGPA?"), {"mode": "unavailable"})

    def test_reject_reassigned_facts_and_missing_context(self):
        for source, draft in [
            ("The fee was INR 20 and is now INR 40.", "The fee was INR 40 and is now INR 20."),
            ("Managers approve leave for staff.", "Staff approve leave for managers."),
            ("Meetings are open to all except interns.", "Meetings are open to interns except all."),
            ("The desk opens at 10 am and closes at 6 pm.", "The desk closes at 10 am and opens at 6 pm."),
            ("The notice period is thirty days.", "The notice period is days."),
            ("Return laptops in twenty days.", "Return laptops in ten days."),
            ("The monthly stipend is INR 500.", "The stipend is INR 500."),
            ("The fee is ₹500 plus GST.", "The fee is ₹500."),
            ("The lab is open if staff are present.", "The lab is open if present."),
            ("Only paid staff may attend.", "Only staff may attend."),
        ]:
            with self.subTest(draft=draft):
                self.assertTrue(plausible(source, source))
                self.assertFalse(plausible(draft, source))

    def test_extra_conditions_in_another_source_prevent_a_single_draft(self):
        sources = [{"quote": "Application fee is ₹500."}, {"quote": "Application fee is ₹500 plus GST."}]
        self.assertEqual(self.ai.answer(sources, "Application fee?"), {"mode": "disagreement"})
        sources[0]["quote"] = "Application fee is ₹500 including GST."
        self.assertEqual(self.ai.answer(sources, "Application fee?"), {"mode": "disagreement"})
        self.ai.generate.assert_not_called()

    def test_reject_unmatched_amount_unit_negation_or_links(self):
        for bad in ("Minimum CGPA is 7.5.", "Minimum CGPA is not 7.0.",
                    "Minimum CGPA is 7.0. [S2]", "Minimum CGPA is 7.0. https://example.com",
                    "UNKNOWN", "The minimum tuition fee is 7.0.", "Minimum CGPA is $7.0."):
            self.ai.generate.return_value = bad
            self.assertEqual(self.ai.answer([self.lead], "CGPA?"), {"mode": "withheld"}, bad)
        self.assertFalse(plausible("Notice period is 7 weeks.", "Notice period is 7 days."))
        self.assertFalse(plausible("7 days", "Borrow a laptop for 7 days with a valid ID."))
        self.assertFalse(plausible("Remote work is allowed.", "Remote work is allowed only if approved."))
