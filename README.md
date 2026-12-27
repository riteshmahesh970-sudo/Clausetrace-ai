# ![ClauseTrace AI v3](docs/images/clausetrace.svg)

<p align="center">
  <a href="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml"><img src="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml/badge.svg?branch=main" alt="Windows and Linux checks"></a>
  <a href="#quick-start"><img src="https://img.shields.io/badge/Python-3.12-316997?logo=python&amp;logoColor=white" alt="Python 3.12"></a>
  <a href="#tech-stack"><img src="https://img.shields.io/badge/FastAPI-08796B?logo=fastapi&amp;logoColor=white" alt="FastAPI"></a>
  <a href="#architecture"><img src="https://img.shields.io/badge/scikit--learn-924914?logo=scikitlearn&amp;logoColor=white" alt="scikit-learn"></a>
  <a href="#data-and-verification"><img src="https://img.shields.io/badge/SQLite-1C5068?logo=sqlite&amp;logoColor=white" alt="SQLite"></a>
</p>

<p align="center">
  <a href="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/archive/refs/heads/main.zip"><strong>Download ZIP</strong></a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#features">Features</a> ·
  <a href="#tech-stack">Tech stack</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#benchmarks">Benchmarks</a>
</p>

**ClauseTrace AI v3** compares notices, policies and revisions on your computer. It flags conflicting details, shows the exact page behind each answer and lets you record which source you used. After setup, it runs offline without an API key.

## Would a student with a 7.2 CGPA qualify?

In the sample internship, a 7.2 CGPA clears the **7.0** cutoff in the [revision](samples/Internship-Revised.pdf) but falls short of the **7.5** in both the [original notice](samples/Internship-Original.pdf) and the [FAQ](samples/Placement-FAQ.pdf). The evidence map shows why a majority vote could give the wrong answer.

<table>
  <tr>
    <td width="50%" align="center">
      <a href="docs/images/evidence-map.png"><img src="docs/images/evidence-map.png" alt="Evidence map connecting three documents to the two CGPA values"></a>
      <br><strong>Evidence map</strong>
    </td>
    <td width="50%" align="center">
      <a href="docs/images/review-changes.png"><img src="docs/images/review-changes.png" alt="Changes to the deadline, CGPA, required documents and stipend"></a>
      <br><strong>Review changes</strong>
    </td>
  </tr>
</table>

**Try it without Python.** [Download the ZIP](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/archive/refs/heads/main.zip) and extract it, then open [docs/index.html](docs/index.html) in your browser. Select **Minimum CGPA** and expand **Read source page**. This read-only demo uses the three sample PDFs. Run the full app to review your own files.

## Quick start

Use **64-bit Python 3.12**. The first installation needs internet access for packages and OCR models. There is no separate frontend build.

**Windows** · Extract the ZIP into a writable folder and double-click [Start-ClauseTrace.cmd](Start-ClauseTrace.cmd). The launcher creates a virtual environment, installs dependencies and opens the app.

**From source** · Clone the repository, then expand the setup instructions for your system. If you already extracted the ZIP, skip the clone and open a terminal in that folder.

```bash
git clone https://github.com/riteshmahesh970-sudo/Clausetrace-ai.git
cd Clausetrace-ai
```

<details>
<summary><strong>Windows PowerShell</strong></summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ClauseTrace.py
```

In VS Code, select `.venv\Scripts\python.exe` as the interpreter. Install Python with its launcher or add it to PATH. If ONNX Runtime reports a missing DLL, check the x64 Microsoft Visual C++ runtime.

</details>

<details>
<summary><strong>Linux or macOS</strong></summary>

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ClauseTrace.py
```

Minimal Linux installations may need system libraries for OpenCV. Recreate the virtual environment if you move the project folder.

</details>

Keep the terminal open. The app tries `http://127.0.0.1:8765` first. If that port is busy, use the address it prints. Press **Ctrl+C** to stop it.

## Features

| Workspace | What you can do |
| --- | --- |
| **Evidence map** | Compare 2–8 files. Follow a value to the source page, choose a reference and save a reason or leave a question open. |
| **Review changes** | Compare two versions word by word. Filter additions, removals and edits, add notes and export a review. |
| **Ask library** | Ask a question and get quoted passages with page numbers. Inspect ranking signals or flag a result as irrelevant. |
| **Compare answers** | Ask the same question of two documents side by side. |
| **Documents** | Import PDFs, PNGs, JPEGs, UTF-8 text or Markdown. Read scanned pages with CPU OCR and browse extractive summaries. |
| **File integrity** | Compare a file with its imported fingerprint, inspect the local activity log and verify signed JSON reports. |
| **ML lab** | Inspect model weights and compare keyword search, a weighted blend and a trained ranker on the same questions. |

<details>
<summary><strong>Walk through the sample review</strong></summary>

1. In **Sample library → Ask library**, leave **All documents** selected and ask *What is the minimum CGPA?* Follow **See evidence** to the conflicting values.
2. Select the revised notice in **Evidence map → Review field** and record your reasoning. Decisions stay with that set of sources.
3. Open **Review changes**. The two notices contain three edits, one addition and one removal. Mark one reviewed, then filter by **Pending**.
4. Choose **Evidence map → Export → Signed evidence**. Check the JSON under **File integrity → Verify JSON**.
5. To test OCR, import the two notices and [Scanned-FAQ.pdf](samples/Scanned-FAQ.pdf) together with **Add documents**. Check the recognized numbers against the scan.

![A search for minimum CGPA flags two values above three page citations](docs/images/ask-library.png)

</details>

<details>
<summary><strong>Which fields and warnings does the map support?</strong></summary>

The English extraction rules cover application deadlines, minimum CGPA, stipends, programme duration, application fees, security deposits, minimum attendance, notice periods and payment terms.

- **Values differ** flags comparable values that disagree. Check the cohort, effective date and authority.
- **Values match** means the extracted values agree. A shared mistake can still pass this check.
- **Check context** flags OCR, uncertain wording, multiple values in one source or incompatible units and currencies.
- **One source** means only one document supplied a value. Missing evidence never counts as agreement.

Library-wide search checks the leading quote against up to seven other recent documents. For a specific comparison, choose the sources in **Evidence map**.

</details>

## Tech stack

| Layer | Technology | Where to start |
| --- | --- | --- |
| Browser interface | HTML, CSS, JavaScript, SVG | [web/](web/) |
| Local API | Python, FastAPI, Pydantic, Uvicorn | [ClauseTrace.py](ClauseTrace.py) |
| PDF and image processing | pypdf, PDFium, Pillow, RapidOCR, ONNX Runtime | [scans.py](scans.py) · [engine.py](engine.py) |
| Search and ranking | NumPy, scikit-learn, BM25, TF-IDF, truncated SVD, logistic regression | [engine.py](engine.py) |
| Comparison | English extraction rules, value normalization, text similarity and word-level differences | [evidence.py](evidence.py) · [revisions.py](revisions.py) |
| Storage and integrity | SQLite, SHA-256, Ed25519 | [ledger.py](ledger.py) · [verify_report.py](verify_report.py) |
| Testing | unittest and GitHub Actions on Windows and Linux | [Tests](tests/) · [Workflow](.github/workflows/check.yml) |

## Architecture

The browser talks to a local FastAPI server. Each passage keeps its document and page number, so search, comparison and review can use the same source text.

```mermaid
flowchart TD
    F["Document import"] --> T["Extract text by page"]
    T -->|Readable text| L["Local document library"]
    T -->|Image or scanned page| O["CPU OCR"]
    O --> L
    L --> Q["Rank passages"]
    L --> E["Compare field values"]
    L --> D["Align two versions"]
    Q --> R["Review cited pages"]
    E --> R
    D --> R
    classDef core fill:#10353c,stroke:#42847f,color:#ffffff
    classDef action fill:#e0f7ef,stroke:#2c8b7c,color:#103c36
    classDef input fill:#f0f0fc,stroke:#7976b4,color:#333264
    class F,L,R core
    class Q,E,D action
    class T,O input
```

**How search learns.** The ranker starts with fictional question and passage pairs. It combines seven signals, including BM25, word and character TF-IDF, topic similarity and term coverage. Each vote refits the model using up to 500 recent labels across both libraries. A title match can also affect ordering. Weak evidence can produce **No clear match**.

**How comparison works.** The evidence map normalizes explicit values such as *eight weeks* and *8 weeks*. Revision review first matches unchanged passages, then pairs similar passages and highlights the words that changed. A reviewer decides which document applies.

## Benchmarks

[Recorded results](docs/demo-results.json) · [Timing samples](docs/demo-speed.json) · [Latest CI runs](https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml)

| Check on the bundled examples | Result |
| --- | ---: |
| Correct handbook page ranked first | 14 / 15 |
| Correct handbook page in the top three | 15 / 15 |
| Unsupported handbook questions declined | 5 / 5 |
| PDF answers with the required quote and page | 9 / 9 |
| Unsupported PDF questions declined | 4 / 4 |
| Three-document comparison | 12 excerpts, 3 differences, 1 match |

All three ranking methods tied on this small fictional set. The correct page for the South Campus study-room question ranked second, and the app declined to answer. These examples cannot establish accuracy on unseen files. The first OCR request also loads models, so it can take longer than text search.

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

CI runs the 14 self-checks, 34 unit tests, evaluation and demo freshness check on pushes and pull requests. The speed measurement is a separate local exercise. Edit [the demo template](web/example.html) and rebuild it with [make_demo.py](make_demo.py) to update the offline example.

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

**Single-user, local storage.** The unencrypted database at `~/ClauseTrace-AI/clausetrace-v3.sqlite3` contains extracted text, filenames, history, feedback, review notes, activity and a private signing key. The app discards original upload bytes after processing. Protect the database and backups, keep the server on localhost and review exports before sharing them.

<details>
<summary><strong>Check an original file or a signed report</strong></summary>

- **Check file** recomputes the SHA-256 fingerprint and compares it with the import. Stored text has its own fingerprint. This can detect later changes but cannot establish who wrote a file or whether it was genuine at import.
- The activity log links each event to the previous one. Someone with full database access could truncate or replace the log or use the signing key. Removing a document leaves its identifier and historical event records.
- **Signed evidence** exports JSON with excerpts, source names, fingerprints and notes. Printable HTML and PDF copies are unsigned. Each export has its own timestamp.

Obtain the expected key fingerprint independently from the trusted workspace's **File integrity** screen. Replace the placeholder below before running the command.

```bash
python verify_report.py ClauseTrace-Evidence.json --fingerprint YOUR_TRUSTED_FINGERPRINT
```

The public key inside an unfamiliar report cannot establish the signer's identity by itself. To isolate a review, launch with `python ClauseTrace.py --db personal/review.sqlite3`. V3 leaves older IntelliDocs databases untouched. Reimport original files to capture their fingerprints.

</details>

<details>
<summary><strong>File limits and known failure cases</strong></summary>

- Each file can contain up to 12 MiB, 250 pages, 750,000 extracted characters and 2,200 passages. The library holds 25 uploads and 5,000 passages.
- Images are limited to 20 megapixels. Split PDFs that need OCR on more than ten pages. Only PDF pages without extracted text are OCR candidates. Check handwriting, skewed scans, tables and mixed text/image pages manually.
- Each field keeps up to 12 excerpts per document. Ambiguous wording, unlabelled numbers and segments over 600 characters may be missed. Check **Extraction coverage** for known skips or unreadable pages.
- Revision review supports 2,400 segments per version. It ignores simple moves and layout changes. Large rewrites may appear as separate additions and removals.

</details>
