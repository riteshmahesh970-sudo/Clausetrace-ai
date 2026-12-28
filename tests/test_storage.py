"""Check v3 compatibility and failures at write boundaries."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from engine import Store
from revisions import ReviewBook
from storage import APP_ID, SCHEMA_VERSION


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "workspace.sqlite3"

    def new_store(self):
        store = Store(self.path)
        self.addCleanup(store.db.close)
        return store

    def test_v3_round_trip_and_key_continuity(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE docs(id TEXT PRIMARY KEY, name TEXT NOT NULL, pages TEXT NOT NULL);
                CREATE TABLE local_key(id INTEGER PRIMARY KEY, key BLOB);
                CREATE TABLE history(id INTEGER PRIMARY KEY, sample INT, question TEXT, scope TEXT);
                INSERT INTO docs VALUES ('d','legacy.txt','["Notice period is 10 days."]');
                INSERT INTO history VALUES (1,0,'How long?','d');
            """)
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
            key = Ed25519PrivateKey.generate().private_bytes_raw()
            db.execute("INSERT INTO local_key VALUES(1,?)", (key,))
            db.commit()
        for _ in range(2):
            store = self.new_store()
            self.assertEqual(store.docs["d"][0], "legacy.txt")
            self.assertEqual(store.state()["history"][0]["question"], "How long?")
            self.assertIsNone(store.ledger.metadata("d")["sha256"])
            self.assertEqual(store.ledger.key.private_bytes_raw(), key)
            self.assertEqual(store.db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(store.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            store.db.close()

    def test_refuse_future_schema_and_unrelated_files(self):
        for ddl in (
            f"PRAGMA application_id={APP_ID}; PRAGMA user_version=999",
            "CREATE TABLE photos(id INT)",
            "CREATE TABLE docs(id INTEGER PRIMARY KEY, path TEXT)",
        ):
            with self.subTest(ddl=ddl):
                with closing(sqlite3.connect(self.path)) as db:
                    db.executescript(ddl)
                original = self.path.read_bytes()
                with self.assertRaises(ValueError):
                    Store(self.path)
                self.assertEqual(self.path.read_bytes(), original)
                self.path.unlink()

    def test_missing_key_never_silently_rotates(self):
        store = self.new_store()
        with store.db:
            store.db.execute("DELETE FROM local_key")
        store.db.close()
        with self.assertRaisesRegex(ValueError, "key"):
            Store(self.path)

    def test_revision_and_event_commit_together(self):
        store = self.new_store()
        reviews = ReviewBook(store)
        pair = (True, "early", "late")
        change = reviews.compare(*pair)["items"][0]["id"]
        reviews.record(*pair, change, True, "original")
        with patch.object(store.ledger, "log", side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError):
                reviews.record(*pair, change, False, "unsaved")
        self.assertEqual(reviews.compare(*pair)["items"][0]["note"], "original")
        self.assertEqual(store.ledger.check()["count"], 1)

    def test_failed_import_or_removal_keeps_live_state(self):
        store = self.new_store()
        with patch.object(store, "build_index", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                store.add("one.txt", b"Payment is due within thirty days.")
        self.assertFalse(store.docs)
        self.assertEqual(store.ledger.check()["count"], 0)
        doc, _ = store.add("one.txt", b"Payment is due within thirty days.")
        with patch.object(store, "fit_ranker", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                store.remove(doc)
        self.assertIn(doc, store.docs)
        self.assertTrue(store.ledger.audit(store.docs)["files"][0]["consistent"])
        self.assertEqual(store.ledger.check()["count"], 1)
