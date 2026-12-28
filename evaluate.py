"""Run two separate evaluations without using or modifying the user's database.

python evaluate.py [path/to/checks.json] [--output results.json]
"""

import argparse
from collections import Counter
import json
from pathlib import Path

from engine import ROOT, Store, evaluate
from evidence import assess, extract

BUNDLED = ROOT / "samples" / "checks.json"


def measure_manifest(manifest):
    labels = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not isinstance(labels, dict) or not isinstance(labels.get("files"), list) or not (
        isinstance(labels.get("questions"), list) and labels["questions"]
    ):
        raise ValueError("Provide a file list and at least one labelled question.")
    store = Store(":memory:")
    try:
        ids = []
        for filename in labels["files"]:
            path = manifest.parent / filename
            doc, _ = store.add(path.name, path.read_bytes())
            ids.append(doc)
        results = []
        for question, file_index, target, phrase in labels["questions"]:
            if not (type(file_index) is int and 0 <= file_index < len(ids)
                    and type(target) is int and target >= 0
                    and isinstance(phrase, str) and bool(target) == bool(phrase.strip())
                    and isinstance(question, str) and question.strip()):
                raise ValueError("Invalid question, file index, page or required text.")
            doc = ids[file_index]
            pages = store.docs[doc][1]
            if target and (
                not 1 <= target <= len(pages)
                or not phrase
                or phrase.casefold() not in pages[target - 1].casefold()
            ):
                raise ValueError(f"Check the label and page for {question!r}")
            answer = store.ask(question, False, doc, remember=False)
            best = answer["hits"][0] if answer["accepted"] else None
            page = best["page"] if best else 0
            quote = best["quote"] if best else ""
            if not target:
                status = "false_accept" if best else "correct_decline"
            elif not best:
                status = "missed"
            elif page == target and phrase.casefold() in quote.casefold():
                status = "correct_excerpt"
            else:
                status = "wrong_excerpt"
            results.append(
                dict(
                    question=question,
                    file=labels["files"][file_index],
                    expected_page=target,
                    required_text=phrase,
                    returned_page=page,
                    excerpt=quote,
                    status=status,
                )
            )
        names = ("correct_excerpt", "wrong_excerpt", "missed", "correct_decline", "false_accept")
        summary = {k: sum(r["status"] == k for r in results) for k in names}
        return dict(counts=summary, rows=results)
    finally:
        store.db.close()


def measure_policies():
    """Fixed, synthetic extraction and comparison cases, independent of retrieval."""
    rows = []
    cases = json.loads((ROOT / "samples" / "policy-checks.json").read_text(encoding="utf-8"))
    for field, expected, left, right in cases:
        refs, omitted = [], Counter()
        for doc, sentence in enumerate((left, right)):
            claims, _ = extract([sentence], omitted)
            refs.extend(dict(r, doc=doc, ocr=False) for r in claims if r["field"] == field)
        actual = assess(field, refs, bool(omitted[field]))[0] if refs else "absent"
        rows.append(dict(field=field, expected=expected, actual=actual, correct=expected == actual))
    return dict(correct=sum(r["correct"] for r in rows), total=len(rows), rows=rows)


def regressions(base, check, policy, bundled=True):
    """Floors come from the v3 samples. Do not impose those PDF labels on user manifests."""
    failures = []
    if (base["known"], base["unknown"]) != (15, 5) or len(base["metrics"]) != 3:
        failures.append("handbook set or methods changed")
    for m in base["metrics"]:
        if m["top1"] < 14 or m["top3"] < 15 or m["mrr"] < 0.967:
            failures.append(m["method"] + " retrieval")
    if base["answered"] < 14 or base["declined"] < 5:
        failures.append("handbook support filter")
    counts = check["counts"]
    if bundled and (counts["correct_excerpt"] != 9 or counts["correct_decline"] != 4
                    or any(counts[k] for k in ("wrong_excerpt", "missed", "false_accept"))):
        failures.append("bundled PDF excerpts or declines")
    if policy["total"] != 33 or policy["correct"] != policy["total"]:
        failures.append("policy classification")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", type=Path, default=BUNDLED)
    parser.add_argument(
        "--output", type=Path, help="Includes document excerpts. Keep private files local."
    )
    args = parser.parse_args()
    base = evaluate()
    try:
        check = measure_manifest(args.manifest)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    policy = measure_policies()
    failures = regressions(base, check, policy, args.manifest.resolve() == BUNDLED.resolve())
    print("Page retrieval on three fictional handbooks, before filtering")
    for m in base["metrics"]:
        print(
            f"  {m['method']:12} Top 1 = {m['top1']}/{base['known']}   Top 3 = {m['top3']}/{base['known']}   MRR = {m['mrr']}"
        )
    print(
        f"After filtering, correct pages = {base['answered']}/{base['known']}, correct declines = {base['declined']}/{base['unknown']}"
    )
    print("Document-specific excerpt checks (correct page AND quoted phrase)")
    print(check["counts"])
    for r in check["rows"]:
        if not r["status"].startswith("correct_"):
            print(r["status"], r["question"], r["returned_page"], r["excerpt"])
    print(f"Synthetic policy cases = {policy['correct']}/{policy['total']}")
    for row in policy["rows"]:
        if not row["correct"]:
            print(row)
    if args.output:
        args.output.write_text(
            json.dumps({"handbooks": base, "document_checks": check, "policies": policy},
                       indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    if failures:
        parser.exit(1, "Evaluation regression: " + ", ".join(failures) + "\n")


if __name__ == "__main__":
    main()
