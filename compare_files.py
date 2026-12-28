"""Compare two to eight local files without modifying a workspace or creating a signing identity on disk."""

import argparse
import json
from pathlib import Path
import sys

from engine import MAX_BYTES, ROOT, Store
from evidence import EvidenceBook


def summary(result):
    """Build from an allowlist of aggregate counts. Never copy nested evidence or notes."""
    sources, groups = result["sources"], result["groups"]
    counts = {key: sum(g["status"] == key for g in groups)
              for key in ("aligned", "different", "single", "context")}
    gaps = sum(bool(g["missing_sources"]) for g in groups)
    skipped = sum(src["skipped"] for src in sources)
    blanks = sum(len(src["blank_pages"]) for src in sources)
    scans = sum(len(src["ocr_pages"]) for src in sources)
    unchecked = sum(src["text_consistent"] is not True for src in sources)
    return dict(
        format="ClauseTrace/counts-v1",
        source_count=len(sources),
        fields=len(groups),
        counts=counts,
        reviewed=sum(bool((g["decision"] or {}).get("ref")) for g in groups),
        fields_with_gaps=gaps,
        skipped=skipped,
        blank_pages=blanks,
        ocr_pages=scans,
        unconfirmed_texts=unchecked,
        needs_review=bool(not groups or counts["aligned"] != len(groups) or gaps
                          or skipped or blanks or scans or unchecked),
    )


def compare_files(paths):
    if not 2 <= len(paths) <= 8:
        raise ValueError("Choose two to eight files.")
    store = Store(":memory:")
    try:
        ids = []
        for path in paths:
            with path.open("rb") as src:
                data = src.read(MAX_BYTES + 1)
            doc, _ = store.add(path.name, data)
            if doc in ids:
                raise ValueError("Choose different documents. Two inputs have identical bytes.")
            ids.append(doc)
        return EvidenceBook(store, ROOT / "samples").compare(False, ids)
    finally:
        store.db.close()


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("files", type=Path, nargs="+")
    cli.add_argument("--full", action="store_true", help="Include filenames, hashes and excerpts")
    cli.add_argument("--fail-on-review", action="store_true",
                     help="Return 1 for differences, missing or uncertain evidence")
    args = cli.parse_args(argv)
    try:
        report = compare_files(args.files)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    counts = summary(report)
    print(json.dumps(report if args.full else counts, indent=2))
    return int(args.fail_on_review and counts["needs_review"])


if __name__ == "__main__":
    sys.exit(main())
