"""Run two separate evaluations without using or modifying the user's database.

python evaluate.py [path/to/checks.json] [--output results.json]
"""

import argparse
import json
from pathlib import Path

from engine import ROOT, Store, evaluate


def measure_manifest(manifest):
    labels = json.loads(manifest.read_text(encoding="utf-8-sig"))
    store = Store(":memory:")
    try:
        ids = []
        for filename in labels["files"]:
            path = manifest.parent / filename
            doc, _ = store.add(path.name, path.read_bytes())
            ids.append(doc)
        results = []
        for question, file_index, target, phrase in labels["questions"]:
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", type=Path, default=ROOT / "samples" / "checks.json")
    parser.add_argument(
        "--output", type=Path, help="Includes document excerpts. Keep private files local."
    )
    args = parser.parse_args()
    base = evaluate()
    check = measure_manifest(args.manifest)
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
    if args.output:
        args.output.write_text(
            json.dumps({"handbooks": base, "document_checks": check}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
