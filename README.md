# ClauseTrace AI v3

**Find conflicting details across documents and read the exact page behind each answer.** ClauseTrace is a local Python application for reviewing notices, policies and their revisions. It combines extractive search, optical character recognition, structured comparisons and signed review exports.

A placement office publishes a revised internship notice. The FAQ picks up the new date and stipend, but still quotes the old CGPA. Which document should a student rely on? ClauseTrace shows the disagreement, lets the reviewer record a source and keeps the reason alongside the evidence.

| Field | Original notice | Revision | FAQ |
| --- | --- | --- | --- |
| Application deadline | 12 Feb 2027, 5 pm | 19 Feb 2027, 5 pm | 19 Feb 2027, 5 pm |
| Minimum CGPA | 7.5 | **7.0** | 7.5 |
| Monthly stipend | INR 12,000 | INR 15,000 | INR 15,000 |
| Duration | Eight weeks | Eight weeks | 8 weeks |

All examples are fictional. **Open `docs/index.html` in a browser for a read-only, offline demonstration.** The full application runs on a computer with Python. No paid API, external model account or cloud database is required.

## Quick start

### Windows

1. Extract the entire ZIP into a writable folder. Install 64-bit Python 3.12 with the Python launcher or add Python to PATH.
2. Double-click **Start-ClauseTrace.cmd**. Its first run creates a private `.venv` and downloads the Python packages, including the OCR models.
3. Keep the terminal open. Your browser opens a local address. If necessary, copy the URL from the terminal. Press Ctrl+C to stop.

For VS Code, open the extracted ClauseTrace folder and select `.venv\Scripts\python.exe` as the interpreter. You can also start manually from the folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ClauseTrace.py
```

### Linux or macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python ClauseTrace.py
```

Use Python 3.12 for the tested path. Python 3.10 or newer may work where compatible packages are available. A minimal Linux installation may need system libraries for OpenCV. On Windows, an ONNX Runtime DLL import error may require the x64 Microsoft Visual C++ runtime. If a virtual environment was moved, create a new one in the new folder.

The server binds to `127.0.0.1` and tries port 8765 first. It selects another available port if necessary. `web/app.html` is a server template. Use the Python launcher to run it.

## A two-minute walkthrough

1. In **Evidence map**, choose **Minimum CGPA**. Click a source or excerpt. Its physical page opens with the matching text highlighted.
2. Press **Review field**. Pick the revised notice and explain why you picked it, or leave the issue open with a note. Switching to another set of documents keeps its review separate.
3. Ask **What is the minimum CGPA?** in **Ask library** with all sample documents selected. The disagreement appears above the results. Follow **See evidence** to the original field. A single-file search stays scoped to that file.
4. In **Review changes**, compare the original and revised notices. There are three edits, one added requirement and one removal. Mark a change reviewed, filter to pending items and export the comparison.
5. In **Evidence map → Export**, save a printable HTML report and a signed JSON export. Open the HTML in a browser to print or save as PDF. Under **File integrity**, verify the JSON file. Changing a value in a copy invalidates its signature.
6. Try **Add documents** with `samples/Internship-Original.pdf`, `samples/Internship-Revised.pdf` and `samples/Scanned-FAQ.pdf` together. The third file contains an image of a page. Check the OCR text before relying on its numbers. The app keeps these imports separate from the sample library.

## How it works

| Component | What it does |
| --- | --- |
| `engine.py` | Splits pages into overlapping passages. Uses BM25, word and character TF-IDF, latent topics, query features and a logistic regression ranker. Stores local feedback and retrains after each vote. |
| `scans.py` | Renders scanned PDF pages individually with PDFium and runs RapidOCR on the CPU. Also reads JPEG and PNG files. Only pages without an extracted text layer are candidates for PDF OCR. |
| `evidence.py` | Applies English rules to explicit values. Normalizes dates, times, amounts and durations. Tracks source, page, quotation, OCR use and missing coverage. Reuses extraction results across reviews. |
| `revisions.py` | Matches unchanged passages first, pairs edits by similarity and highlights word-level changes. Saves notes for each ordered pair. |
| `ledger.py` | Records file and text fingerprints, local activity and the signing key in SQLite. |
| `verify_report.py` | Verifies the Ed25519 signature on the canonical JSON report. Supports an independently supplied key fingerprint. |
| `ClauseTrace.py` and `web/` | FastAPI server, input checks and browser interface. The interactive source map has a narrow-screen list view. |
| `make_demo.py` | Builds the static, offline example from the same document parser and evidence engine. |

### Reading the results

The evidence map compares **two to eight related files**. It recognizes nine categories of English text covering application deadlines, minimum CGPA, stipends, programme duration, application fees, security deposits, minimum attendance, notice periods and payment terms. Unlabelled numbers and ambiguous formats can be missed.

- **Values differ** means comparable extracted values disagree. A revised rule, different cohort or an extraction error could explain the difference.
- **Values match** means the normalized values match among the sources with evidence. Agreement cannot establish accuracy.
- **Check context** flags OCR, different currencies or pay periods, uncertain wording, multiple values in one source or other comparability issues.
- **One source** means only one selected document supplied the field. Missing text is never counted as agreement.

An all-library question can warn when another source gives a different value for the leading quotation. It checks up to eight documents, including the leading result and the most recent other files. Select a specific set in the map for a deliberate review. The matching rules cannot establish which authority governs a policy.

Search answers are quoted passages. Expand a result to inspect feature contributions to the model log odds. A separate title-match adjustment may also affect final ordering. A high rank indicates relevance. It cannot establish truth. The model starts with synthetic training pairs and uses up to 500 recent local labels across both libraries. Clearing feedback restores the base model.

## Data and verification

V3 starts with its own database in `~/ClauseTrace-AI/clausetrace-v3.sqlite3`. It leaves an earlier IntelliDocs database untouched. Import original files again to capture full file fingerprints. To isolate a new review, launch with `python ClauseTrace.py --db personal/review.sqlite3`.

- The app stores extracted text, filenames, search history, review notes, feedback, activity and a private signing key locally. Original upload bytes are discarded after processing. Protect the database and backups. SQLite contents are unencrypted.
- **Check file** recomputes SHA-256 from a file you select and compares it with the original import. The app also compares stored text against its initial fingerprint. These checks cannot establish authorship or detect a forgery already present at import.
- The local activity log links each record to the preceding one. Someone with full database control could replace the log, truncate its end or use the signing key. A removed document leaves its identifier and historical event commitments in the log.
- A signed JSON export contains excerpts, source names, fingerprints, selected references and notes. The signature covers the report data. A recipient should confirm the signing key fingerprint through a trusted, separate channel. A key bundled in an unfamiliar report cannot establish identity by itself.
- The HTML and printed PDF are unsigned reading copies. Keep the JSON for verification. Separate exports have independent timestamps. Check all exports before sharing.
- This is a single-user application. Keep it bound to localhost. Avoid untrusted documents and never publish your database, personal files or private exports.

To verify a report in the terminal, copy the expected fingerprint from a trusted workspace's File integrity screen.

```bash
python verify_report.py ClauseTrace-Evidence.json --fingerprint YOUR_TRUSTED_FINGERPRINT
```

## Tests and measurements

Run these from the project folder after activating the environment. On Windows, replace `python` with `.\.venv\Scripts\python.exe` if necessary.

```bash
python ClauseTrace.py --self-test
python -m unittest discover -s tests -v
python evaluate.py
python measure_speed.py
python make_demo.py
```

The included workflow runs the checks on Windows and Linux after a push. The local development run used Linux, Python 3.12 and Chromium.

| Local check | Result |
| --- | --- |
| Startup and retrieval checks | 14 passed |
| Regression tests, including mixed PDF, JPEG and PNG OCR | 34 passed |
| Answerable questions with the correct first page | 14/15 for BM25, hybrid and logistic regression |
| Correct page among the first three | 15/15 for all three methods |
| Unsupported handbook questions declined | 5/5 |
| Sample PDF results with the required quote and page | 9/9 |
| Unsupported sample PDF questions declined | 4/4 |
| Three-document sample | 12 cited excerpts, 3 differing fields, 1 matching field |

The three rankers tied on the small handbook set. The South Campus study-room question ranked the right page second and was declined. These are development checks on fictional examples. They cannot establish general accuracy on new documents. See `docs/demo-results.json` and `docs/demo-speed.json` for the measured outputs. The first OCR run loads models and can take considerably longer than a text search.

### Evaluate your own documents

Copy `samples/checks.json` to a private `personal` folder alongside your documents. Label the questions before running the evaluation. Each row contains the question, zero-based file index, one-based physical page and a required exact phrase. Use page 0 with an empty phrase for an absent answer.

```json
{
  "files": ["notice.pdf"],
  "questions": [
    ["What is the application fee?", 0, 2, "INR 250"],
    ["Who arranges transport?", 0, 0, ""]
  ]
}
```

```bash
python evaluate.py personal/checks.json --output personal/results.json
```

The evaluator uses an in-memory collection. Keep a second set of documents unseen for final evaluation.

## Operating limits

- Each file can contain up to 12 MiB, 250 pages, 750,000 extracted characters and 2,200 passages. The library holds 25 uploads and 5,000 passages. A revision comparison supports 2,400 segments on each side.
- Inputs include PDF, UTF-8 TXT, Markdown, JPEG and PNG. Image inputs are limited to 20 megapixels. Split a PDF if more than ten pages require OCR. Handwriting, complex tables, skewed scans, mixed text/image pages and broken text layers can lose important details.
- Each field keeps up to 12 excerpts per document. Long segments over 600 characters and ambiguous candidates may be skipped. The coverage panel reports known skips and unreadable pages. Unrecognized wording can still be missed.
- Revision matching ignores simple moves. Large rewrites may appear as additions and removals. Always review the original pages before making decisions.

