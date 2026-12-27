"""Local provenance for file imports, review decisions and evidence exports."""

import json
from datetime import datetime, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from verify_report import digest, canonical, sign, FORMAT


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Ledger:
    def __init__(self, db):
        self.db = db
        db.executescript("""
          CREATE TABLE IF NOT EXISTS originals(
             doc TEXT PRIMARY KEY, sha TEXT, text_sha TEXT, ocr TEXT, imported TEXT);
          CREATE TABLE IF NOT EXISTS activity(
             n INTEGER PRIMARY KEY, stamp TEXT, action TEXT, subjects TEXT, previous TEXT, hash TEXT);
          CREATE TABLE IF NOT EXISTS local_key(id INTEGER PRIMARY KEY, key BLOB);
          CREATE TABLE IF NOT EXISTS choices(
             scope TEXT, field TEXT, ref TEXT, note TEXT, modified TEXT, PRIMARY KEY(scope,field));
        """)
        with db:
            if not db.execute("SELECT 1 FROM local_key WHERE id=1").fetchone():
                db.execute(
                    "INSERT OR IGNORE INTO local_key VALUES (1,?)",
                    (Ed25519PrivateKey.generate().private_bytes_raw(),),
                )
            self.key = Ed25519PrivateKey.from_private_bytes(
                db.execute("SELECT key FROM local_key WHERE id=1").fetchone()[0]
            )
        self.fingerprint = digest(self.key.public_key().public_bytes_raw())

    def log(self, action, keys, detail=None):
        # Caller owns the transaction. Record commitments, never filenames or quotations.
        ids = [str(k) for k in keys]
        if detail is not None:
            ids.append("sha256=" + digest(canonical(detail)))
        row = self.db.execute("SELECT n,hash FROM activity ORDER BY n DESC LIMIT 1").fetchone()
        i, prev = (row[0] + 1, row[1]) if row else (1, "")
        event = [i, now(), action, json.dumps(ids, separators=(",", ":")), prev]
        self.db.execute(
            "INSERT INTO activity VALUES(?,?,?,?,?,?)", (*event, digest(canonical(event)))
        )

    def add(self, key, data, pages, ocr):
        record = (key, digest(data), digest(canonical(pages)), json.dumps(ocr), now())
        self.db.execute("INSERT INTO originals VALUES(?,?,?,?,?)", record)
        self.log("Document imported", [key], record)

    def remove(self, key):
        self.db.execute("DELETE FROM originals WHERE doc=?", (key,))
        self.db.execute("DELETE FROM choices WHERE instr(scope,?)>0", ('"' + key + '"',))
        self.log("Document removed", [key])

    def metadata(self, key):
        row = self.db.execute("SELECT * FROM originals WHERE doc=?", (key,)).fetchone()
        return (
            dict(
                sha256=row["sha"],
                text_sha256=row["text_sha"],
                ocr_pages=json.loads(row["ocr"]),
                imported=row["imported"],
            )
            if row
            else dict(sha256=None, text_sha256=None, ocr_pages=[], imported=None)
        )

    def match(self, key, data):
        sha = self.metadata(key)["sha256"]
        if not sha:
            raise ValueError("Choose a document with an original file fingerprint.")
        ok = sha == digest(data)
        with self.db:
            self.log("File matched" if ok else "Different file", [key])
        return ok

    def check(self):
        head = ""
        count = 0
        valid = True
        for row in self.db.execute("SELECT * FROM activity ORDER BY n"):
            count += 1
            record = list(row)
            if (
                row["n"] != count
                or row["previous"] != head
                or digest(canonical(record[:-1])) != row["hash"]
            ):
                valid = False
            head = row["hash"]
        return dict(count=count, head=head, valid=valid)

    def audit(self, docs):
        events = []
        for row in self.db.execute("SELECT * FROM activity ORDER BY n DESC LIMIT 60"):
            try:
                ids = [
                    k
                    for k in json.loads(row["subjects"])
                    if isinstance(k, str) and not k.startswith("sha256=")
                ]
            except (ValueError, TypeError):
                ids = []
            events.append(dict(n=row["n"], time=row["stamp"], action=row["action"], ids=ids))
        records = []
        for key, (title, pages) in docs.items():
            meta = self.metadata(key)
            row = self.db.execute("SELECT pages FROM docs WHERE id=?", (key,)).fetchone()
            try:
                ok = bool(
                    row
                    and digest(canonical(json.loads(row[0])))
                    == meta["text_sha256"]
                    == digest(canonical(pages))
                )
            except (TypeError, ValueError):
                ok = False
            records.append(dict(id=key, name=title, consistent=ok, **meta))
        return dict(events=events, files=records, chain=self.check(), fingerprint=self.fingerprint)

    def snapshot(self, result):
        with self.db:
            self.log("Evidence exported", [s["id"] for s in result["sources"]], result)
        return sign(
            self.key,
            dict(
                format=FORMAT,
                created=now(),
                fingerprint=self.fingerprint,
                activity=self.check(),
                **result
            ),
        )
