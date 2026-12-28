# Security and privacy

## Where data goes

ClauseTrace is designed for one user on a trusted computer. The launcher binds to IPv4 loopback. Keep it there. The UI checks host and origin and sends a session token on API calls. Other software able to read the local page may obtain the same token. Do not expose this server through a tunnel or shared reverse proxy.

After package installation the application needs no account, API key or network service. The launcher and Python code set ORT_DISABLE_TELEMETRY before loading ONNX Runtime. OCR uses packaged CPU models. Optional AI setup installs CPU inference packages and checks downloaded model files against pinned SHA-256 digests before use. The portable HTML has no remote assets, service worker or application storage. A browser, keyboard or operating system may keep history, temporary data, clipboard contents or printed files.

The SQLite file is unencrypted. It includes extracted contents, names, queries, feedback, review decisions, activity and an Ed25519 signing key. Keep the file and backups private. The server processes original bytes in memory. It does not retain the original upload as a restorable attachment. Deleting a document removes related live records and leaves historical activity identifiers. It cannot guarantee erasure of OS caches, backups or previous exports.

## What a check means

- The original-file check compares bytes with the recorded SHA-256 digest. It cannot establish what happened before import.
- The local activity chain may reveal inconsistent entries. A party with control of the database can rewrite history, remove a suffix or copy the key.
- Signed JSON checks the canonical report and the included public key. Establish trust in the fingerprint through a separate channel. The optional original-file check compares the entire supplied set with the signed digests. Neither check confirms authorship, a timestamp or factual accuracy.
- A signature requires a consistent activity chain and, for personal files, a recorded text baseline consistent with the index. If a check fails, preserve the workspace and inspect the originals before any recovery.
- Full JSON, printable HTML, revision exports and printed results can contain sensitive material. Counts-only JSON omits source names, excerpts, numbers from clauses, notes and fingerprints. Even aggregate counts may be sensitive.

## Handling documents

File size, page and decompression limits reduce routine load. PDF, image and archive libraries still parse local input in the app process. Use trusted files and updated dependencies. The app provides no malware scanner or isolated parser sandbox. Scanning, omitted headers, complex layouts, ambiguous units and partial coverage can change results. Read the cited pages and check the relevant authority.

## Local AI and inspection

Research keeps the conversation in the current browser view and passage vectors in memory. It gives the optional language model one retrieved passage and the current question, with the preceding question only when requested. Document instructions can mislead a language model. It has no tools for executing actions. The UI displays its output as text and assigns the citation from the retrieved passage. A citation does not prove the answer correct. Verify the full source before acting.

The file inspector does not add reviewed files to the database. Metadata, filenames, fingerprints and rendered page previews can still disclose sensitive content. PDF render modes and visual comparisons cover limited pages and specific indicators. They can miss changes or highlight benign differences. No malware, deepfake, native PDF signature or identity checks are provided. Use only trusted model packages and file inputs. See [the detailed limits](docs/release-v5.md).

## Reporting a problem

Use the repository’s private vulnerability reporting option if available. Otherwise request a private contact from the maintainer without posting sensitive details. Use fictional examples. Never attach a database, real document, signing key or unredacted report to a public issue.
