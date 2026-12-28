# ClauseTrace AI 4.0

This release builds on v3 commit [2d822e2](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/commit/2d822e2f7d48ca22b3ed5b6d29b774386482455b). Use the [portable HTML edition](index.html) for an offline phone comparison. The Python edition handles original files and signed reports.

## What changed

| Area | Behaviour in v4 |
| --- | --- |
| Workspace | An additive SQLite migration identifies the application and schema. A revision decision and its activity event commit together. |
| Comparisons | Compound numbers such as “twenty-one days” keep both digits. A label with an ambiguous value or too many excerpts can put a field into **Check context**. Reasons explain the result. |
| Imports | The local reader supports Word body text and table cells. DOCX citations use manual breaks. Resolve tracked changes before import. |
| Evidence export | Choose totals only, printable HTML or signed JSON. The verifier can compare every original file with a signed report, in any order. |
| Review | Filter fields by review state. The portable page has a separate text comparator with line references and a printable view. |
| Evaluation | The built-in regression check now returns a failing exit status when scores drop below the documented floors. |

## Upgrade an existing workspace

1. Stop all running ClauseTrace processes. Make a private backup of your database and any SQLite sidecar files. Keep the original uploads separately. A database backup contains private text and a signing key.
2. Extract the new application to its own folder. Keep the unmodified v3 installation until verification is complete.
3. Run `Start-ClauseTrace.cmd` on Windows or `python ClauseTrace.py` from the installed environment. The default remains `~/ClauseTrace-AI/clausetrace-v3.sqlite3`. For a custom database, supply the same `--db` path as before.
4. Open **File integrity** and compare the workspace fingerprint with the one recorded independently before the upgrade. Confirm the documents, activity, votes and saved notes you expect. For a trial upgrade use a copy of the database with `--db`.

The migration adds indexes and records schema version 1 in a single SQLite transaction. It does not overwrite a missing established signing key or try to interpret an unknown database. A failed migration should leave the previous schema in place. If startup fails, preserve the original, check the path and work on a copy.

Selections belong to the set of source IDs and the exact extracted references. A change to parsed values, caution flags or reference positions may require a fresh review. The old rows stay in storage. Reports using `ClauseTrace/evidence-v1` remain verifiable with [verify_report.py](../verify_report.py).

To roll back, stop v4, preserve the upgraded file separately and reopen a copy of the pre-upgrade backup in v3. Reviews made after that backup are absent from the restored copy.

## How to interpret the checks

The [results](demo-results.json) describe three fictional handbooks, two sample PDFs and [21 policy cases](../samples/policy-checks.json). The retrieval checks require all three methods to return at least 14 of 15 correct pages first, all 15 within three, and rounded mean reciprocal rank of at least 0.967. The answer filter must return 14 correct pages and decline all five unsupported questions. The bundled PDF check requires nine correct excerpts, four correct declines and zero other outcomes. All 21 policy labels must agree. A separately supplied manifest reports its own results without applying the sample PDF counts.

[Timings](demo-speed.json) came from one Linux x86-64 CPU environment running Python 3.12.16 with the [recorded packages](tested-environment.txt). They are illustrative. First OCR includes model initialization and indexing. Search and repeated map retrieval use a warm process. The 50-page timing uses synthetic text, excluding PDF decoding. Different machines may produce substantially different timings.

No independent field accuracy study, hostile document sandbox audit, platform certification or guarantee of authenticity is implied. See [security and privacy](../SECURITY.md).
