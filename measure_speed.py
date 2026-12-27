"""Small, repeatable CPU exercise. No personal files, network or persistent database."""

from statistics import median
from time import perf_counter
import json
from engine import ROOT, Store
from revisions import compare_pages
from evidence import EvidenceBook


def elapsed(call):
    start = perf_counter()
    result = call()
    return result, (perf_counter() - start) * 1000


def measure():
    desk = Store(":memory:")
    try:
        filenames = ["Internship-Original.pdf", "Internship-Revised.pdf"]

        def load():
            return [desk.add(n, (ROOT / "samples" / n).read_bytes())[0] for n in filenames]

        keys, ms = elapsed(load)
        files = [desk.docs[k][1] for k in keys]

        def compare_demo():
            return compare_pages(*files)

        compare_demo()
        demo = [elapsed(compare_demo)[1] for _ in range(20)]

        def queries():
            return desk.ask("How much is the monthly stipend?", False, keys[-1], False)

        queries()
        lookup = [elapsed(queries)[1] for _ in range(20)]

        evidence = EvidenceBook(desk, ROOT / "samples")

        def map_compare():
            return evidence.compare(True, ["early", "late", "faq"])

        _, cold = elapsed(map_compare)
        warm = [elapsed(map_compare)[1] for _ in range(20)]

        def scan():
            file = ROOT / "samples" / "Scanned-FAQ.pdf"
            return desk.add(file.name, file.read_bytes())

        _, ocr = elapsed(scan)

        def make_pages(revised):
            return [
                " ".join(
                    f"Workshop {n} offers {40 + int(revised and n%10==0)} seats in building {n%7}."
                    for n in range(20 * i, 20 * (i + 1))
                )
                for i in range(50)
            ]

        pair = [make_pages(old) for old in (False, True)]
        result, stress = elapsed(lambda: compare_pages(*pair))
        return dict(
            scope="Local wall time in milliseconds. Excludes setup, server startup, network and browser. Illustrative synthetic workload only.",
            two_sample_pdfs_ingest_and_index_ms=round(ms, 1),
            median_20_uncached_text_comparisons_ms=round(median(demo), 2),
            median_20_scoped_searches_ms=round(median(lookup), 2),
            first_three_document_map_ms=round(cold, 2),
            median_20_cached_map_refreshes_ms=round(median(warm), 2),
            scanned_faq_first_ocr_and_reindex_ms=round(ocr, 1),
            synthetic_50_page_pair_1000_sentences_each_100_edits_ms=round(stress, 2),
            synthetic_detected_counts=result["counts"],
            synthetic_matches=result["unchanged"],
        )
    finally:
        desk.db.close()


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
