"""Versioned workspace initialization. v3 has user_version 0 and no application ID."""


from ledger import Ledger

APP_ID = 0x43545243  # CTRC
SCHEMA_VERSION = 1
TABLES = {
    "docs": "id TEXT PRIMARY KEY, name TEXT NOT NULL, pages TEXT NOT NULL",
    "votes": "doc TEXT, question TEXT, page INT, pos INT, features TEXT, positive INT, "
             "PRIMARY KEY(doc,question,page,pos)",
    "decisions": "older TEXT, newer TEXT, change_id TEXT, done INTEGER, note TEXT, "
                 "PRIMARY KEY(older,newer,change_id)",
    "history": "id INTEGER PRIMARY KEY, sample INT, question TEXT, scope TEXT",
    "originals": "doc TEXT PRIMARY KEY, sha TEXT, text_sha TEXT, ocr TEXT, imported TEXT",
    "activity": "n INTEGER PRIMARY KEY, stamp TEXT, action TEXT, subjects TEXT, "
                "previous TEXT, hash TEXT",
    "local_key": "id INTEGER PRIMARY KEY, key BLOB",
    "choices": "scope TEXT, field TEXT, ref TEXT, note TEXT, modified TEXT, PRIMARY KEY(scope,field)",
}


def migrate_v3(db):
    # Only additive DDL. Unversioned files must be empty or recognizable workspaces.
    names = {
        r[0] for r in db.execute(
            "SELECT name FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' AND type IN ('table','view')"
        )
    }
    if names and ("docs" not in names or not names.issubset(TABLES)):
        raise ValueError("Unrecognized database. Choose a ClauseTrace workspace or a new path.")
    for name, definition in TABLES.items():
        db.execute(f"CREATE TABLE IF NOT EXISTS {name} ({definition})")
    db.execute("CREATE INDEX IF NOT EXISTS decisions_newer ON decisions(newer)")
    db.execute("CREATE INDEX IF NOT EXISTS history_source ON history(sample,scope)")
    db.execute(f"PRAGMA application_id = {APP_ID}")
    db.execute("PRAGMA user_version = 1")


def initialize(db):
    """Return a ready ledger. Include the schema and first key in the same transaction."""
    db.execute("PRAGMA secure_delete = ON")
    with db:
        # executescript would implicitly commit preceding statements.
        db.execute("BEGIN IMMEDIATE")
        identity = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if identity not in (0, APP_ID) or (version and identity != APP_ID):
            raise ValueError("This SQLite file is not a ClauseTrace workspace.")
        if version == 0:
            migrate_v3(db)
        elif version != SCHEMA_VERSION:
            raise ValueError("Unsupported workspace version. Use a compatible ClauseTrace release.")
        # Existing inserts in v3 depend on the exact column order.
        for name, definition in TABLES.items():
            expected = [c.split()[0] for c in definition.split(", PRIMARY KEY(")[0].split(", ")]
            columns = [row[1] for row in db.execute(f"PRAGMA table_info({name})")]
            if columns != expected:
                raise ValueError(f"Unexpected workspace layout in {name}. No migration applied.")
        if not db.execute("SELECT 1 FROM local_key WHERE id=1").fetchone():
            if version or db.execute("SELECT 1 FROM activity LIMIT 1").fetchone():
                raise ValueError("Missing workspace key. Restore a trusted database backup.")
        return Ledger(db)
