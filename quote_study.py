"""Reproduce the ClauseTrace excerpt study with python quote_study.py.

The baseline and candidate share engine.py, the index, the ranker and the
acceptance rules. Only the candidate run temporarily replaces reference()
in this process. No database, network requests or application changes.
Use --json for results by question. See QUOTE_STUDY.md for limitations.
"""

from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import re
from unittest.mock import patch

import engine
from engine import has_detail, pairs, sentences, terms


# Time expressions are deliberately narrow. They cannot supply an answer.
_WEEKDAY = re.compile(r"\b(?:weekdays?|monday\s*(?:to|through|[-–])\s*friday)\b", re.I)
_WEEKEND = re.compile(r"\bweekends?\b", re.I)
_DAY = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b", re.I)
_DURATION = re.compile(
    r"\b(?:\d+(?:\.\d+)?|an?|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|fifteen|twenty|thirty|sixty|ninety)\s*[-– ]?\s*"
    r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b", re.I
)
_ASKS_DURATION = re.compile(
    r"\b(?:how long|duration|how many (?:seconds|minutes|hours|days|weeks|months|years))\b",
    re.I,
)


def day_labels(text):
    labels = set()
    if _WEEKDAY.search(text):
        labels.add("weekday")
    if _WEEKEND.search(text):
        labels.add("weekend")
    labels.update(_DAY.findall(_WEEKDAY.sub("", text.casefold())))
    return labels


def time_fit(wanted, duration, sentence):
    """Score one unambiguous cue. Leave mixed questions to the baseline."""
    if len(wanted) + int(duration) != 1:
        return 0
    if duration:
        return int(bool(_DURATION.search(sentence)))
    found = day_labels(sentence)
    if len(found) != 1:
        return 0
    if found == wanted:
        return 1
    # Only penalize an explicit weekday/weekend conflict.
    weekend = {"weekend", "saturday", "sunday"}
    return -int(bool(wanted & weekend) != bool(found & weekend))


def candidate_reference(p, question=""):
    """Adapt engine.reference, retaining its source fields and ordering rules."""
    choices = sentences(p.text) or [p.text]
    words = terms(question)
    query, bigrams = set(words), pairs(words)
    wanted = day_labels(question)
    duration = bool(_ASKS_DURATION.search(question))

    def quality(sentence):
        tokens = terms(sentence)
        shared = query.intersection(tokens)
        lexical = len(shared) + 0.45 * len(bigrams & pairs(tokens))
        # An explicit cue can outweigh one extra word and a matching pair.
        bonus = 1.5 * time_fit(wanted, duration, sentence) if shared else 0
        return (
            bool(shared),
            has_detail(question, sentence),
            lexical + bonus,
            -0.0001 * len(sentence),
        )

    excerpt = max(choices, key=quality) if query else choices[0]
    return {
        "doc": p.doc, "name": p.name, "page": p.page,
        "position": p.position, "text": p.text, "quote": excerpt,
    }


# Labels are for scoring only. engine.TEST_SET supplies document and page.
PHRASES = {
    "What time does the North Campus reading room close on weekdays?": ["9 pm", "Monday to Friday"],
    "What is the South Campus study room booking limit?": ["90 minutes"],
    "Where can I get an accessible copy of a textbook?": ["email the accessibility team"],
    "How can I reserve the podcast studio?": ["campus booking portal"],
    "How much does a replacement library card cost?": ["₹100"],
    "How long can I borrow a camera?": ["48 hours"],
    "What does a camera kit include?": ["battery", "memory card", "tripod"],
    "How do I book a 3D printer?": ["maker lab calendar"],
    "Which file should I upload to the print queue?": ["STL file"],
    "When are project proposals due?": ["first Friday in March"],
    "What must a proposal include?": ["budget", "team members", "working prototype"],
    "How long is each team given to present a prototype?": ["five minutes", "present"],
    "How do I get independent access to the maker lab?": ["online induction", "supervised workshop"],
    "How long can I keep the robotics kit?": ["30 days"],
    "When are South Campus laptop renewals unavailable?": ["during exams"],
}


def measure(index, model, question, doc, page):
    reply = engine.search(index, question, model)
    hit = reply["hits"][0] if reply["accepted"] else None
    quote = hit["quote"] if hit else None
    if hit and (not quote or quote not in hit["text"]):
        raise ValueError(f"Quote absent from source for {question!r}")
    correct_page = bool(hit and doc and (hit["doc"], hit["page"]) == (doc, page))
    if doc:
        passed = correct_page and all(s.casefold() in quote.casefold() for s in PHRASES[question])
    else:
        passed = hit is None
    return {
        "right_page": correct_page, "passed": passed, "quote": quote,
        "top_two": [(h["doc"], h["page"], h["score"]) for h in reply["hits"][:2]],
    }


def compare():
    questions = [q for q, doc, page in engine.TEST_SET if doc]
    if set(questions) != set(PHRASES) or len(questions) != len(PHRASES):
        raise ValueError("Handbook questions changed. Review the phrase labels.")
    index = engine.SearchIndex(engine.samples())
    model = engine.train_ranker()
    rows = []
    for q, doc, page in engine.TEST_SET:
        rows.append({"question": q, "doc": doc, "page": page, "required": PHRASES.get(q, [])})
    counts = {}
    for mode in ("baseline", "candidate"):
        scope = nullcontext() if mode == "baseline" else patch.object(engine, "reference", candidate_reference)
        with scope:
            for row in rows:
                row[mode] = measure(index, model, row["question"], row["doc"], row["page"])
        known = [r[mode] for r in rows if r["doc"]]
        missing = [r[mode] for r in rows if not r["doc"]]
        counts[mode] = {
            "right_page": sum(r["right_page"] for r in known),
            "page_and_phrase": sum(r["passed"] for r in known), "answerable": len(known),
            "correct_declines": sum(r["passed"] for r in missing), "unsupported": len(missing),
        }
    return {"counts": counts, "cases": rows}


# Each new contrast checks two sentence orders so position alone cannot win.
# These test excerpt selection in isolation. They do not test retrieval.
CONTRASTS = [
    ("When does the clinic close on weekdays?",
     "The clinic closes at 6 pm Monday through Friday.", "On Sundays the clinic closes at 2 pm."),
    ("When does the pool open on weekends?",
     "The pool opens at 10 am on weekends.", "The pool opens at 7 am on weekdays."),
    ("When does the gallery close on Sunday?",
     "The gallery closes at 1 pm on Sundays.", "The gallery closes at 5 pm on Saturdays."),
    ("How long can I borrow a microscope?",
     "The microscope loan lasts three days.", "Borrow a microscope at reception."),
    ("How many hours can I use a kayak?",
     "Kayak rentals last 2 hours.", "Use a kayak only with a life vest."),
    ("How long can I keep the badge?",
     "Keep your badge for one week.", "A locker rental lasts 30 days."),
    ("Where is the telescope stored?",
     "The telescope is stored in room 8.", "The telescope loan lasts two hours."),
    ("When does the pharmacy open on weekdays?",
     "The pharmacy opens at 8 am on weekdays.", "The pharmacy opens at 7 am on Saturdays."),
]


def contrast_checks():
    failures = []
    for question, good, other in CONTRASTS:
        for text in (good + " " + other, other + " " + good):
            passage = engine.Passage("contrast", "Contrast", 1, text, 0)
            actual = candidate_reference(passage, question)["quote"]
            if actual != good:
                failures.append({"question": question, "expected": good, "actual": actual})
    return {"checks": 2 * len(CONTRASTS), "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print every result as JSON")
    args = parser.parse_args()
    results = compare()
    results["contrast"] = contrast_checks()
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for mode, c in results["counts"].items():
            print(f"{mode:10} page {c['right_page']}/{c['answerable']}   "
                  f"page + phrase {c['page_and_phrase']}/{c['answerable']}   "
                  f"declines {c['correct_declines']}/{c['unsupported']}")
        for row in results["cases"]:
            if not row["baseline"]["passed"] or not row["candidate"]["passed"]:
                print(row["question"])
                for mode in ("baseline", "candidate"):
                    print(f"  {mode:10} {row[mode]['quote'] or '[declined]'}")
        checks = results["contrast"]
        print(f"Contrast checks: {checks['checks']} run, {len(checks['failures'])} failed")
        for failure in checks["failures"]:
            print(failure)
    if any(r["baseline"]["passed"] and not r["candidate"]["passed"] for r in results["cases"]):
        raise SystemExit("Candidate lost a previously passing example.")
    if results["contrast"]["failures"]:
        raise SystemExit("Check contrast failures above.")


if __name__ == "__main__":
    main()
