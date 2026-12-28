"""Detect silent regressions and stale offline builds."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from engine import ROOT, evaluate
from evaluate import BUNDLED, measure_manifest, measure_policies, regressions
from make_demo import demo


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = evaluate()
        cls.pdf = measure_manifest(BUNDLED)
        cls.policies = measure_policies()

    def test_bundled_scores(self):
        self.assertEqual(regressions(self.base, self.pdf, self.policies), [])

    def test_fail_on_each_drop(self):
        for key in ["answered", "declined", "known", "unknown"]:
            with self.subTest(key=key):
                base = dict(self.base, **{key: self.base[key] - 1})
                self.assertTrue(regressions(base, self.pdf, self.policies))
        for key in ["top1", "top3", "mrr"]:
            metrics = [dict(m) for m in self.base["metrics"]]
            metrics[0][key] = 0
            self.assertTrue(regressions(dict(self.base, metrics=metrics), self.pdf, self.policies))
        self.assertTrue(regressions(self.base, self.pdf, dict(self.policies, correct=20)))

    def test_custom_corpus_does_not_inherit_the_nine_pdf_labels(self):
        check = {"counts": dict(self.pdf["counts"], correct_excerpt=2, false_accept=1)}
        self.assertTrue(regressions(self.base, check, self.policies))
        self.assertFalse(regressions(self.base, check, self.policies, bundled=False))

    def test_invalid_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "cases.json"
            (manifest.parent / "demo.txt").write_text("One small test document.", encoding="utf-8")
            for bad in [["question", -1, 1, "small"], ["question", 0, 0, "small"],
                        ["question", 0, 1, ""], ["question", 0, 2, "small"]]:
                manifest.write_text(json.dumps({"files": ["demo.txt"], "questions": [bad]}))
                with self.assertRaises(ValueError):
                    measure_manifest(manifest)

    def test_portable_build_matches_the_tracked_file(self):
        page = demo()
        self.assertEqual((ROOT / "docs" / "index.html").read_text(encoding="utf-8"), page)
        self.assertNotIn("/*__PORTABLE__*/", page)
        self.assertEqual(page.count("<mark>"), 12)

    @unittest.skipUnless(shutil.which("node"), "Node is optional for portable client tests")
    def test_portable_text_rules(self):
        run = subprocess.run(["node", "--test", "tests/portable.test.js"], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
