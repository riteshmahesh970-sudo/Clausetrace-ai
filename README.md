# ![ClauseTrace AI v5](docs/images/clausetrace.svg)

<p align="center">
  <a href="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml"><img src="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/actions/workflows/check.yml/badge.svg?branch=main" alt="Windows and Linux checks"></a>
  <a href="LICENSE"><strong>MIT License</strong></a> ·
  <a href="#tech-stack"><code>Python 3.12</code> <code>FastAPI</code> <code>scikit-learn</code> <code>SQLite</code></a>
</p>

<p align="center">
  <a href="https://github.com/riteshmahesh970-sudo/Clausetrace-ai/archive/refs/heads/main.zip"><strong>Download ZIP</strong></a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#features">Features</a> ·
  <a href="#tech-stack">Tech stack</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#benchmarks">Benchmarks</a>
</p>

**ClauseTrace AI v5** compares notices, policies and revisions on your computer. It flags conflicting details, shows the exact page behind each answer and lets you record which source you used. After setup, it runs offline without an API key.

**On a phone?** Save [the portable edition](docs/index.html) using GitHub’s **Download raw file** action and open the saved HTML file in a browser with JavaScript enabled. Tap **Compare my text**. Paste two notices or open UTF-8 TXT or Markdown files, one detail per line. Tap **Try example** for an instant comparison. Choose **Check files** to compare two copies of a file or highlight differences in two photos.

| What you need | Portable HTML | Full Python app |
| --- | --- | --- |
| Compare wording with line references | Two texts, 500 lines and 64,000 characters each | Search, revisions and a field map for 2–8 sources |
| Compare files | Byte comparison and compatible image previews | PDF and image metadata, nonprinting text and changed pixels |
| Ask a question | Filter your comparison by phrase | Cited search plus optional offline retrieval-augmented generation (RAG) |
| Read sample evidence | Four fields with expandable source pages | The sample library plus your own files |
| Read PDFs, Word files and scans | Paste the relevant text | Local parsing and CPU OCR |
| Keep a decision or sign a report | Print visible results, no saved library | Persistent workspace, signed JSON and counts-only export |

The portable tool groups matching labels and compares wording. It ignores extra spaces and line order. Similar wording can have different meanings, and equivalent quantities written differently may be flagged. It makes no network requests and uses no browser storage. Clear the inputs after use on shared devices.

[Release notes and upgrade guide](docs/release-v5.md) · [Contributing](CONTRIBUTING.md) · [Privacy and limits](SECURITY.md)

## New in v5

- **Research** combines the existing keyword ranker with optional MiniLM embeddings. A local Qwen model can draft a short answer from the leading passage. Read each source and check its page. When the retrieved values disagree, the app can withhold the draft.
- **Inspect files** checks a PDF or image in memory. Add a second version for a visual comparison. Changed pixels, hidden text and metadata are clues for a reviewer. They cannot establish forgery.
- **Policy checks** now cover salary and four types of permission, including remote work. A difference in audience or an exception can move a result to **Check context**.

| Research with a cited page | Visual comparison of the sample PDFs |
| --- | --- |
| [![Question, answer and source](docs/images/research.png)](docs/images/research.png) | [![Highlighted changed pixels](docs/images/inspection.png)](docs/images/inspection.png) |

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

In the portable edition, tap **Sample case → Minimum CGPA → Read source page** to inspect the quoted text from each sample PDF.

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

### Optional local AI

On Windows, double-click [Setup-Local-AI.cmd](Setup-Local-AI.cmd). Alternatively run `python setup_local_ai.py` inside the project environment. Setup uses the internet once for packages and about 515 MB of model files. Restart the app and select **Research**. [Setup, local checks and limits](docs/release-v5.md#optional-local-ai) include the smaller embeddings-only option.

Try **Compare CGPA requirements** in Research, then select **Internship-Revised.pdf** and ask the same question. The draft uses the first result only and may be wrong. Ordinary search works without the model download.

## Features

| Workspace | What you can do |
| --- | --- |
| **Research** | Ask a question, optionally include the previous question and open numbered sources. |
| **Inspect files** | Review PDF or image metadata and differences. Choose **Try sample PDFs** for a walkthrough. |
| **Evidence map** | Filter by **Needs review** or **Reviewed**. Inspect the reasons, missing sources and quotes. Pick a source or leave a note. |
| **Review changes** | Compare two versions word by word. Filter additions, removals and edits, add notes and export a review. |
| **Ask library** | Ask a question and get quoted passages with page numbers. Inspect ranking signals or flag a result as irrelevant. |
| **Compare answers** | Ask the same question of two documents side by side. |
| **Documents** | Import PDFs, DOCX, PNGs, JPEGs, UTF-8 text or Markdown. Read scanned pages with CPU OCR and browse extractive summaries. |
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

The command uses a temporary in-memory library. By default it prints only counts and a `needs_review` flag. Add `--full` for unsigned JSON with names, hashes and quoted text. With `--fail-on-review`, exit 1 means a difference, gap, uncertainty, scan, blank page, known skip or no supported fields. Exit 2 means invalid input. An exit of 0 cannot establish that a source is authoritative or complete.

## Tech stack

| Layer | Technology | Where to start |
| --- | --- | --- |
| Browser interface | HTML, CSS, JavaScript, SVG | [web/](web/) |
| Local API | Python, FastAPI, Pydantic, Uvicorn | [ClauseTrace.py](ClauseTrace.py) |
| Word document body | ZIP and streaming XML parsing with Python’s standard library | [word_import.py](word_import.py) |
| PDF and image processing | pypdf, PDFium, Pillow, RapidOCR, ONNX Runtime | [scans.py](scans.py) · [engine.py](engine.py) |
| Search and ranking | NumPy, scikit-learn, BM25, TF-IDF, truncated SVD, logistic regression | [engine.py](engine.py) |
| Comparison | English extraction rules, value normalization, text similarity and word-level differences | [evidence.py](evidence.py) · [revisions.py](revisions.py) |
| Optional local inference | [MiniLM retrieval](research.py), [Qwen generation](generation.py), [model checks](model_files.py) |
| PDF and image inspection | [PDFium, Pillow and SHA-256](inspection.py) |
| Storage and integrity | SQLite, SHA-256, Ed25519 | [storage.py](storage.py) · [ledger.py](ledger.py) · [verify_report.py](verify_report.py) |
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
    Q --> S["Optional MiniLM reranking"]
    S --> G["Optional Qwen draft"]
    G --> R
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
| Synthetic rule cases classified as labelled | 33 / 33 |

All three ranking methods tied on this small fictional set. The correct page for the South Campus study-room question ranked second, and the app declined to answer. These examples cannot establish accuracy on unseen files. The [33 policy fixtures](samples/policy-checks.json) exercise hand-written rules and include deliberately ambiguous inputs. These regression tests cannot establish accuracy on independent documents.

The recorded checks exercise the standard search and comparison engine. Run `python verify_local_ai.py` after model setup for a separate four-case smoke test. No independent accuracy rate is available for generated answers or file inspection.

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

**Single-user, local storage.** The unencrypted database at `~/ClauseTrace-AI/clausetrace-v3.sqlite3` contains extracted text, filenames, history, feedback, review notes, activity and a private signing key. The app discards original upload bytes after processing. Protect the database and backups, keep the server on localhost and review exports before sharing them.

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
