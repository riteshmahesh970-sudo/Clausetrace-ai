# ClauseTrace AI 5.0.1

Compare documents on a local computer, inspect a changed PDF or image, or check two files directly on a phone. No API key is needed. The phone edition is a standalone HTML file. The Python app adds OCR, saved review decisions, report signing and optional local language models.

## What changed in 5.0.1

- **Phone** · When a replacement file fails to load, the old comparison disappears. Edit the affected text or choose another file to compare again. The file checker also does less work per pixel.
- **Search** · Changing your question or selection hides stale results. Late responses cannot replace a newer search. Search filters out bare questions and checks for conflicting fee labels such as application and late fees.
- **Evidence** · An extra tax, a different payment frequency or a conditional notice period can trigger review. Ambiguous numbers such as a CGPA of `7,5` are skipped. Read the source before treating two amounts as equivalent.
- **Local drafts** · Reordered facts, dropped units and shortened conditional clauses can cause a draft to be withheld. The original passages remain available. Language checks can reject a valid paraphrase or miss a change in meaning.

The database format is unchanged. Download a fresh copy of the standalone HTML to get the phone fixes. Files saved to your device do not update automatically.

## Try a real comparison

1. Open **Inspect files → Try sample PDFs**. The highlighted digits show where the deadline and eligibility rules changed. Layout changes also affect the highlighted area.
2. Open **Research → Compare CGPA requirements**. The sample notices disagree, so both numbers are shown for review. Open any source button to see the quoted page.
3. Select **Internship-Revised.pdf** and ask “What is the minimum CGPA?” The revised notice says 7.0. With the optional models, the local draft appears above its source. Without them you can read the passages directly.
4. In **Evidence map**, compare all three notices and save the reason for choosing a source. Check effective dates and authority yourself.

![Local research answer and its source](images/research.png)

## Upgrade and rollback

Stop the app and back up the SQLite file and any SQLite sidecars privately. Keep the old program folder. Extract v5 to a new folder and follow [Quick start](../README.md#quick-start). The default remains `~/ClauseTrace-AI/clausetrace-v3.sqlite3`. For a custom path keep using `python ClauseTrace.py --db PATH`. Verify the signing fingerprint and review notes before retiring the backup.

The v4 schema stays at version 1. A v3 database uses the existing transactional migration. New rule matches and changed excerpt positions can require a fresh decision. Previously signed evidence reports remain verifiable with `verify_report.py`. For rollback use a copy of the pre-upgrade database and the prior release. Work since the backup will be absent.

## Optional local AI

Use a 64-bit Python 3.12 environment. Install the core requirements first. On Windows run **Setup-Local-AI.cmd** from the extracted folder. For a supported CPU wheel on other platforms, run these commands inside the project environment.

```bash
python setup_local_ai.py
python model_files.py --check
python verify_local_ai.py
```

Setup installs optional Python packages, a CPU wheel from the [llama-cpp-python project](https://github.com/abetlen/llama-cpp-python) and three model files totaling about 515 MB. Allow extra disk space for the runtime and dependencies. No document is needed for setup. Restart the app afterwards. If a compatible wheel is unavailable, base features still work.

The model files are [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) with its tokenizer and [Qwen2.5 0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) in Q4_K_M format. Their upstream terms apply separately. Files are pinned to revisions and SHA-256 digests in [model_files.py](../model_files.py). Set `CLAUSETRACE_MODELS` before both setup and launch to use a custom directory. Otherwise models live under `~/ClauseTrace-AI/models`. Copy that directory to an offline machine with the same dependencies if needed.

For embeddings alone, install `python -m pip install -r requirements-ai.txt` in the core environment and run `python model_files.py --semantic-only`. Uncheck **Draft answer locally**. Model installation is explicit. Neither the research endpoint nor the normal launcher downloads model weights.

### What Research does

- Rank passages in the selected library using the existing keyword model. For scopes larger than 384 passages, limit the embedding pass to keyword candidates and passages with the most question terms in common. The UI shows coverage.
- MiniLM encodes at most 256 tokens per passage. The app mean-pools the visible tokens, normalizes vectors and combines cosine similarity with the original relevance score. Thresholds are heuristics. Vectors stay in memory and are scoped to the index.
- Return up to four passages, preferring a mix of sources. Differences in recognized values, digits or negative wording can suppress drafting. This can flag unrelated clauses or overlook incompatible statements.
- When enabled, Qwen receives the question, an optional previous question and the first retrieved excerpt. The app assigns the source ID. It withholds drafts that fail checks for numbers, key qualifiers, units or vocabulary. These checks cannot establish that the answer follows logically from the source. Compare the exact quote and the full page.
- The page keeps at most eight turns. Changing the search scope, leaving the view or refreshing clears them. A follow-up uses only the previous question when selected. The separate **Ask library** feature still stores search history.
- The application serializes research jobs. A changed document index invalidates an in-flight result. The standard app remains available when models are absent. CPU inference, especially first use, can be slow.

## Inspecting originals

Use **Inspect files** or run the following command. The optional second file enables a comparison.

```bash
python inspection.py samples/Internship-Original.pdf samples/Internship-Revised.pdf
```

The inspector reads PDFs, PNGs and JPEGs up to 12 MiB each. It reports file fingerprints, selected metadata, multiple PDF revision markers, invisible or clip-only text, small font settings, annotations and embedded-file indicators. Extracted metadata is untrusted. It does not open attachments or validate embedded PDF signatures. Keep the CLI output private.

Object checks stop after 40 PDF pages or 20,000 objects and descend six levels. Pixel comparisons pair the first 12 pages by ordinal, render to at most 1,440 pixels per edge, and mark differences of at least 24 levels in one RGB channel. Different rendered dimensions skip the comparison. Up to four changed previews appear in the web app. Lost detail, OCR layers, compression, fonts and layout shifts can all mislead the reviewer. A matching hash needs a trusted baseline. No check establishes intent, authorship or truth.

The portable **Check files** tab can compare the exact bytes of two nonempty files up to 12 MiB each. SHA-256 display depends on Web Crypto. Compatible same-size PNGs and JPEGs up to 12 megapixels and 16,000 pixels per edge can also be compared on a white background with a preview up to 1,024 pixels per edge. It cannot parse PDF pages, classify synthetic media or run the desktop AI.

## Measured scope

The [recorded evaluation](demo-results.json) covers the existing rankers, bundled PDFs and 33 synthetic policy cases. The [timing run](demo-speed.json) measures the standard engine on Linux CPU. Neither measures generated answer accuracy or forensic detection rates. The opt-in real-model check exercises a paraphrased lookup, a scoped answer, a conflict and a declined question. Independent field performance remains unmeasured. See [security and privacy](../SECURITY.md).
