<h1 align="center">
  <img src="docs/images/clausetrace.svg" width="100%" alt="ClauseTrace AI v5 — Offline document review">
</h1>

<p align="center">
  <strong>Compare documents and trace conflicting clauses to their source pages.</strong><br>
  Ask questions offline with optional local AI. No API key required.
</p>

<p align="center">
  <a href="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/releases/download/v5.0.0/ClauseTrace-Mobile-v5.html"><img src="docs/images/download-mobile.svg" alt="Download phone HTML" width="138" height="37"></a>
  <a href="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/releases/download/v5.0.0/ClauseTrace-AI-v5.zip"><img src="docs/images/download-desktop.svg" alt="Download desktop ZIP" width="138" height="37"></a>
</p>

<p align="center">
  <a href="#quick-start"><strong>Setup</strong></a> ·
  <a href="#features">Features</a> ·
  <a href="#tech-stack">Tech stack</a> ·
  <a href="#benchmarks">Results</a>
</p>

## Is a 7.2 CGPA enough?

In this fictional example, the [original internship notice](samples/Internship-Original.pdf) and [placement FAQ](samples/Placement-FAQ.pdf) both say **7.5**. The [revised notice](samples/Internship-Revised.pdf) says **7.0**. A student with a 7.2 clears only the revised cutoff.

[![Evidence map for minimum CGPA. The original and FAQ point to 7.5, while the revision points to 7.0. Each quote is on page 1.](docs/images/cgpa-map.png)](docs/images/evidence-map.png)

The FAQ uses the **new deadline and stipend** but keeps the **old cutoff**. A majority vote would reject a 7.2. Open the cited pages and check which notice the placement office says applies.

<details>
<summary><strong>Compare all four fields in the fictional notices</strong></summary>

| Field | Original | Revision | FAQ |
| --- | ---: | ---: | ---: |
| Minimum CGPA | 7.5 | **7.0** | 7.5 |
| Deadline in February 2027 | 12 Feb | **19 Feb** | 19 Feb |
| Monthly stipend | ₹12,000 | **₹15,000** | ₹15,000 |
| Duration | 8 weeks | 8 weeks | 8 weeks |

All three deadlines are at 5 pm. The map treats “eight weeks” and “8 weeks” as the same duration. Open a source to read the exact words.

![Full desktop workspace with three differences and one match](docs/images/evidence-map.png)

</details>

## Quick start

**On your phone** · [Download the standalone HTML](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/releases/download/v5.0.0/ClauseTrace-Mobile-v5.html) and open the saved file in a browser with JavaScript enabled.

- **Sample case → Minimum CGPA → Read source page** opens the highlighted passage from each notice.
- **Compare my text → Try example** shows changed lines. Replace the example with your own text or two UTF-8 TXT or Markdown files.
- **Check files** compares two files byte for byte. For compatible same-size PNGs or JPEGs, it also highlights changed pixels.

**On Windows** · Install 64-bit Python 3.12, extract the [desktop ZIP](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/releases/download/v5.0.0/ClauseTrace-AI-v5.zip) to a writable folder and double-click [Start-ClauseTrace.cmd](Start-ClauseTrace.cmd). The first run downloads dependencies and opens the app. Choose **Sample library → Research → Compare CGPA requirements**.

<details>
<summary><strong>Install from source on Windows, Linux or macOS</strong></summary>

Use 64-bit Python 3.12. Skip the clone step if you already extracted the ZIP, and open a terminal inside the project folder.

```bash
git clone https://github.com/riteshmahesh970-sudo/Clausetrace-ai.git
cd Clausetrace-ai
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ClauseTrace.py
```

In VS Code, select `.venv\Scripts\python.exe` as the interpreter. Install Python with its launcher or add it to PATH. If ONNX Runtime reports a missing DLL, check the x64 Microsoft Visual C++ runtime.

**Linux or macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ClauseTrace.py
```

Minimal Linux installations may need system libraries for OpenCV. Recreate the virtual environment if you move the project folder.

</details>

<details>
<summary><strong>Choose between the portable and desktop editions</strong></summary>

| Task | Phone HTML | Desktop app |
| --- | --- | --- |
| Compare wording | Two texts with line references | Word-level revisions and a map of 2–8 sources |
| Inspect files | Exact bytes and compatible image previews | PDF and image metadata, hidden text indicators and visual changes |
| Ask a question | Filter results by phrase | Cited passages and optional local AI drafts |
| Read documents | Paste text or open TXT and Markdown | Also PDF, DOCX, PNG, JPEG and CPU OCR |
| Record a decision | Print results | Save reviews, sign JSON or export counts |

The phone edition accepts up to 500 lines and 64,000 characters per text, or two files up to 12 MiB each for byte comparison. It cannot read the pages of a PDF. It ignores extra spaces and line order when comparing text. Similar wording can have different meanings, and equivalent quantities written differently may be flagged.

The portable page makes no network requests and uses no browser storage. Clear the inputs after use on shared devices. See [portable image limits](docs/release-v5.md#inspecting-originals).

</details>

Keep the desktop terminal open. The app tries `http://127.0.0.1:8765` first. If that port is busy, use the address it prints. Press **Ctrl+C** to stop it.

### Optional local AI

Search and page citations work without a model download. To add **retrieval-augmented generation (RAG)**, run [Setup-Local-AI.cmd](Setup-Local-AI.cmd) on Windows or `python setup_local_ai.py` inside the project environment. Setup downloads the dependencies and about **515 MB** of model files once. Restart the app and open **Research**.

1. Choose **Compare CGPA requirements**. For this sample, the app shows both values under **Sources need review** and withholds a draft.
2. Select **Internship-Revised.pdf** and ask *What is the minimum CGPA?* Check the **7.0** answer against the link to page 1.
3. Select **Use previous question** to include one question of context in a follow-up.

MiniLM retrieves passages by meaning. Qwen drafts from the **first passage only**. The app assigns the citation and can reject drafts that change numbers or qualifiers. Those checks can miss errors. [Model setup, embeddings-only mode and limitations](docs/release-v5.md#optional-local-ai)

## Features

The desktop app runs on your CPU after setup. [Explore the architecture](#architecture) or expand a screenshot below.

<details>
<summary><strong>Research</strong> · See a local answer beside the passage it cites</summary>

![Research shows the local draft, a reference to source S1 and the matching quote on page 1 of the revised PDF](docs/images/research.png)

</details>

<details>
<summary><strong>Inspect files</strong> · See changed pixels on both pages of the sample PDFs</summary>

Choose **Inspect files → Try sample PDFs**. Look for changed digits on page 1 and an edited stipend on page 2. This view also checks metadata and indicators such as invisible PDF text. Compression, layout changes and OCR layers can produce alerts. These clues cannot prove forgery.

![The inspector marks changed pixels on the eligibility and financial support pages](docs/images/inspection.png)

</details>

<details>
<summary><strong>Review changes</strong> · Follow three edits, one addition and one removal</summary>

The revision adds a marks card to the checklist and removes the instruction to bring a printed copy to the interview. Filter by **Pending**, record notes and export the review.

![Side-by-side revision review with changed words highlighted](docs/images/review-changes.png)

</details>

| Workspace | What to try |
| --- | --- |
| **Evidence map** | Follow a field to its sources, check exceptions and record which version you used. |
| **Ask library** | Read page excerpts, inspect ranking signals and flag an irrelevant result. |
| **Compare answers** | Ask two documents the same question and compare their answers side by side. |
| **Documents** | Import a scan, check its OCR and browse an extractive summary. |
| **File integrity** | Recheck a file against its imported fingerprint or verify a signed report. |
| **ML lab** | Compare the keyword, weighted and trained rankers on the same questions. |

<details>
<summary><strong>Walk through a review, sign the result and check the scan</strong></summary>

1. In **Sample library → Ask library**, leave **All documents** selected and ask *What is the minimum CGPA?* Follow **See evidence** to the conflicting values.
2. Select the revised notice in **Evidence map → Review field** and record your reasoning. Decisions stay with that set of sources.
3. Open **Review changes**. The two notices contain three edits, one addition and one removal. Mark one reviewed, then filter by **Pending**.
4. Choose **Evidence map → Export → Signed evidence**. Check the JSON under **File integrity → Verify JSON**.
5. To test OCR, import the two notices and [Scanned-FAQ.pdf](samples/Scanned-FAQ.pdf) together with **Add documents**. Check the recognized numbers against the scan.

![A search for minimum CGPA flags two values above three page citations](docs/images/ask-library.png)

</details>

<details>
<summary><strong>Explore all 17 English field rules and four review statuses</strong></summary>

The 17 English field rules cover application deadlines, minimum CGPA, stipends, programme duration, application fees, security deposits, minimum attendance, notice periods, payment terms, probation, data retention, refund windows, salary, remote work, outside employment, AI tool use and recording meetings. Permission checks cover explicit phrases such as “Staff may work remotely” and “Remote work is prohibited for staff”. Unfamiliar wording may be missed.

- **Values differ** flags comparable values that disagree. Check the cohort, effective date and authority.
- **Values match** means the extracted values agree. A shared mistake can still pass this check.
- **Check context** flags OCR, uncertain wording, multiple values in one source or incompatible units and currencies.
- **One source** means only one document supplied a value. Missing evidence never counts as agreement.

Library-wide search checks the leading quote against up to seven other recent documents. For a specific comparison, choose the sources in **Evidence map**.

</details>

## Compare files without a server

```bash
python compare_files.py samples/Internship-Original.pdf samples/Internship-Revised.pdf
```

The command uses a temporary in-memory library. For these samples, expect **3 differences**, **1 match** and `"needs_review": true`. By default only counts and review flags appear.

- Add `--full` for unsigned JSON with names, hashes and quotes.
- Add `--fail-on-review` to return exit code 1 for differences, gaps, uncertainty, scans, blank pages, known skips or no supported fields. Invalid input returns 2. A zero exit code cannot establish authority or completeness.

## Architecture

The browser sends requests to a local FastAPI server. Imported passages keep their document and page references. **Inspect files** can also compare two originals in memory without adding them to the library.

```mermaid
flowchart TD
    A["Import documents"] --> B["Extract text by page"]
    B -->|Readable| D["Local library"]
    B -->|Scan| C["CPU OCR"]
    C --> D
    D --> E["Rank passages"]
    D --> F["Compare clauses"]
    D --> G["Align revisions"]
    E -->|Quotes| H["Review cited pages"]
    E -->|Optional| I["MiniLM retrieval"]
    I -->|Quotes| H
    E --> J["Optional Qwen draft"]
    I --> J
    J -->|Check draft| H
    F --> H
    G --> H
    classDef core fill:#102f3c,stroke:#57968b,color:#ffffff
    classDef task fill:#dcf8ee,stroke:#3d9787,color:#103c36
    classDef optional fill:#eeedff,stroke:#7976b4,color:#333264
    class A,D,H core
    class B,C,E,F,G task
    class I,J optional
```

**How search learns** · The ranker starts with fictional question and passage pairs. It combines seven signals, including BM25, word and character TF-IDF, topic similarity and term coverage. Each vote refits the model using up to 500 recent labels across both libraries. A title match can also affect ordering. Weak evidence can produce **No clear match**.

**How comparison works** · The evidence map normalizes explicit values, then groups them by field. Revision review first matches unchanged passages, then pairs similar passages and highlights the words that changed. A reviewer decides which document applies.

## Tech stack

| Layer | Tools and techniques | Source |
| --- | --- | --- |
| Interface | HTML, CSS, JavaScript, SVG | [Web app](web/) · [Portable comparison](web/portable.js) |
| Local API | Python 3.12, FastAPI, Pydantic, Uvicorn | [Server](ClauseTrace.py) |
| Document import | pypdf, Python ZIP and streaming XML readers, RapidOCR, ONNX Runtime | [PDF](engine.py) · [Word](word_import.py) · [Scans](scans.py) |
| Search and ranking | NumPy, scikit-learn, BM25, TF-IDF, truncated SVD, logistic regression | [Ranker](engine.py) |
| Optional local RAG | MiniLM embeddings, Qwen2.5 0.5B Instruct, llama-cpp-python | [Retrieval](research.py) · [Drafts](generation.py) · [Model checks](model_files.py) |
| Clause comparison | English rules, value normalization, word-level differences | [Evidence](evidence.py) · [Permissions](obligations.py) · [Revisions](revisions.py) |
| Visual inspection | PDFium, Pillow, SHA-256 | [Inspector](inspection.py) |
| Storage and reports | SQLite, SHA-256, Ed25519 | [Storage](storage.py) · [Ledger](ledger.py) · [Verifier](verify_report.py) |
| Testing | unittest, Node.js, Playwright, GitHub Actions | [Tests](tests/) · [Workflow](.github/workflows/check.yml) |

## Benchmarks

[![Windows and Linux checks](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml)

[Recorded results](docs/demo-results.json) · [Timing samples](docs/demo-speed.json) · [Latest CI runs](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml)

| Check on the bundled examples | Result |
| --- | ---: |
| Correct handbook page ranked first | 14 / 15 |
| Correct handbook page in the top three | 15 / 15 |
| Unsupported handbook questions declined | 5 / 5 |
| PDF answers with the required quote and page | 9 / 9 |
| Unsupported PDF questions declined | 4 / 4 |
| Three-document comparison | 12 excerpts, 3 differences, 1 match |
| Synthetic rule cases classified as labelled | 33 / 33 |

**Where search missed** · All three ranking methods tied on the fictional handbooks. For the South Campus study-room question, the right page ranked second and the app declined to answer. The [33 policy fixtures](samples/policy-checks.json) include deliberately ambiguous inputs. These checks measure regressions on bundled examples. Accuracy on unseen files remains unmeasured.

The recorded results cover standard search and comparison. Run `python verify_local_ai.py` after model setup for a separate four-case smoke test. No independent accuracy rate is available for generated answers or file inspection.

In one Linux CPU run, the first scanned FAQ import and reindex took **5.45 seconds**. The median of 20 warm scoped searches was **5.62 ms**. These times exclude app startup and browser rendering. Hardware, document layout and model initialization affect latency. See [the measured workload](measure_speed.py).

<details>
<summary><strong>Run the tests and rebuild the offline demo</strong></summary>

Run from the project root with the virtual environment active. In PowerShell you can replace `python` with `.\.venv\Scripts\python.exe`.

```bash
python ClauseTrace.py --self-test
python -m unittest discover -s tests -v
python evaluate.py
python measure_speed.py
python make_demo.py
git diff --exit-code -- docs/index.html
```

CI runs 14 self-checks, unittest discovery, evaluation and a demo freshness check on pushes and pull requests. The portable rules test also runs when Node is installed. The bundled evaluator exits nonzero on lower retrieval scores, lost PDF checks or a failing policy case. The speed measurement is a separate local exercise. Edit [the demo template](web/example.html) and rebuild it with [make_demo.py](make_demo.py) to update the offline example.

</details>

<details>
<summary><strong>Evaluate your own documents</strong></summary>

Copy [samples/checks.json](samples/checks.json) into a private `personal/` folder alongside the files. Label each question before running the test. Supply the file index starting at zero, the physical page starting at one and an exact phrase. Page zero and an empty phrase indicate an absent answer.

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

The evaluator uses an in-memory library. Keep the results private because they include excerpts. Reserve separate, unseen documents for the final check.

</details>

## Data and verification

**Upgrading from v3 or v4?** Close the app and back up the database. Start v5 with the same path. It keeps the original filename, imports unversioned v3 tables in a transaction and preserves the signing key. Read the [upgrade guide](docs/release-v5.md) before reverting.

> [!IMPORTANT]
> The desktop app is for one user on a trusted computer. The unencrypted database at `~/ClauseTrace-AI/clausetrace-v3.sqlite3` contains extracted text, filenames, history, feedback, review notes, activity and a private signing key. The app discards original upload bytes after processing. Keep the database and backups private, keep the server on localhost and review exports before sharing them. [Read the threat model](SECURITY.md).

<details>
<summary><strong>Check an original file or a signed report</strong></summary>

- **Check file** recomputes the SHA-256 fingerprint and compares it with the import. Stored text has its own fingerprint. This can detect later changes but cannot establish who wrote a file or whether it was genuine at import.
- The activity log links each event to the previous one. Someone with full database access could truncate or replace the log or use the signing key. Removing a document leaves its identifier and historical event records.
- **Counts only** exports unsigned totals without filenames, values, notes, quotes or fingerprints. Counts can still reveal information about a review.
- **Signed evidence** exports JSON with excerpts, source names, fingerprints and notes. Printable HTML and PDF copies are unsigned. Each export has its own timestamp.

Obtain the expected key fingerprint independently from the trusted workspace's **File integrity** screen. Replace the placeholder below before running the command.

```bash
python verify_report.py ClauseTrace-Evidence.json --fingerprint YOUR_TRUSTED_FINGERPRINT
```

To check the original bytes too, repeat `--source` for every original document in any order. For a signed three-notice sample export, run the following command using an independently obtained fingerprint.

```bash
python verify_report.py ClauseTrace-Evidence.json --fingerprint YOUR_TRUSTED_FINGERPRINT --source samples/Internship-Original.pdf --source samples/Internship-Revised.pdf --source samples/Placement-FAQ.pdf
```

The public key inside an unfamiliar report cannot establish the signer's identity by itself. To isolate a review, launch with `python ClauseTrace.py --db personal/review.sqlite3`. The app does not automatically import older IntelliDocs databases. Reimport original files to capture their fingerprints.

</details>

<details>
<summary><strong>File limits and known failure cases</strong></summary>

- Each file can contain up to 12 MiB, 250 pages, 750,000 extracted characters and 2,200 passages. The library holds 25 uploads and 5,000 passages.
- DOCX reads body paragraphs and table text. References count explicit page breaks, so they can differ from print layout. Headers, footers, footnotes and formatting are excluded. Resolve tracked changes or export a text PDF if the file contains embedded content. The DOCX XML body is limited to 8 MiB and the archive to 2,048 entries.
- Images are limited to 20 megapixels. Split PDFs that need OCR on more than ten pages. Only PDF pages without extracted text are OCR candidates. Check handwriting, skewed scans, tables and mixed text/image pages manually.
- Each field keeps up to 12 excerpts per document. Ambiguous wording, unlabelled numbers and segments over 600 characters may be missed. Check **Extraction coverage** for known skips or unreadable pages.
- Revision review supports 2,400 segments per version. It ignores simple moves and layout changes. Large rewrites may appear as separate additions and removals.

</details>

---

<p align="center">
  <a href="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/releases/tag/v5.0.0">Release v5.0.0</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="SECURITY.md">Security and privacy</a> ·
  <a href="LICENSE">MIT license</a> ·
  <a href="#quick-start">Back to setup</a>
</p>
