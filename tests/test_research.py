import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from engine import Store
from model_files import checked, directory, install, TOKENIZER
from research import Research


class LookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = Store(":memory:")
        cls.addClassCleanup(cls.store.db.close)

    def setUp(self):
        self.research = Research()

    def test_fallback_and_library_scope(self):
        with patch("research.MiniLM", side_effect=ImportError):
            result = self.research.ask(self.store, "How long can I borrow a laptop?", True, "north")
            self.assertEqual(result["retrieval"], "keyword")
            self.assertIn("7 days", result["sources"][0]["quote"])
            self.assertTrue(all(r["doc"] == "north" for r in result["sources"]))
            with self.assertRaises(ValueError):
                self.research.ask(self.store, "Laptops?", False, "north")
            self.assertEqual(self.research.ask(self.store, "Laptops?", False)["sources"], [])

    def test_closer_semantic_match_beats_shared_verb(self):
        def scores(index, rows, query):
            return np.array([0.57 if r.page == 2 and "borrow a laptop" in r.text else 0.34 for r in rows])
        with patch.object(self.research, "similarities", side_effect=scores):
            r = self.research.ask(self.store, "How long can I keep a borrowed computer?", True, "north")
            self.assertEqual(r["sources"][0]["method"], "semantic")
            self.assertIn("laptop", r["sources"][0]["quote"])
            self.assertEqual(len(r["sources"]), 1)

    def test_weak_match_declined_and_busy_rejected(self):
        with patch.object(self.research, "similarities", return_value=np.full(self.store.demo.n, .33)):
            result = self.research.ask(self.store, "Who won the football championship?", True)
            self.assertFalse(result["sources"])
        with self.research.lock, self.assertRaisesRegex(ValueError, "running"):
            self.research.ask(self.store, "Question", True)

    def test_index_invalidated_during_retrieval(self):
        store = Store(":memory:")
        self.addCleanup(store.db.close)
        key, _ = store.add("x.txt", b"Monthly salary is INR 10000.")
        def invalidate(index, rows, query):
            store.remove(key)
            return np.ones(len(rows))
        with patch.object(self.research, "similarities", side_effect=invalidate):
            with self.assertRaisesRegex(ValueError, "library changed"):
                self.research.ask(store, "Salary?", False)

    def test_bad_model_download_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, CLAUSETRACE_MODELS=temp):
            path = directory() / TOKENIZER
            path.write_bytes(b"local copy")
            with self.assertRaises(ValueError):
                checked(TOKENIZER)
            with patch("urllib.request.urlopen", return_value=io.BytesIO(b"incomplete")):
                with self.assertRaises(ValueError):
                    install(TOKENIZER)
            self.assertEqual(list(Path(temp).iterdir()), [path])
            self.assertEqual(path.read_bytes(), b"local copy")
