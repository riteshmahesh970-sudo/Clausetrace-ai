"""Local document retrieval, feedback learning and SQLite storage."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import hashlib
import io
import json
import math
import os
import re
import sqlite3
import threading
import unicodedata

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

import numpy as np
from pypdf import PdfReader
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize

from storage import initialize
from word_import import read_docx
from scans import read_scans, read_image

ROOT = Path(__file__).resolve().parent
MAX_BYTES, MAX_PAGES = 12 * 1024 * 1024, 250
MAX_CHARS, MAX_PASSAGES = 750_000, 2200
MAX_DOCS, LIBRARY_PASSAGES = 25, 5000
DATA_PATH = Path.home() / "ClauseTrace-AI" / "clausetrace-v3.sqlite3"
# Each tuple of paragraphs forms one physical page in the examples.
BENCHMARK_DOCS = {
    "north": (
        "North Campus Handbook",
        [
            "The North Campus library opens at 8 am on weekdays. The reading room closes at 9 pm from Monday to Friday. On Saturdays, the reading room closes at 5 pm. It is closed on Sundays.\n\nStudents can reserve a study room online for two hours per day. Each room seats up to six people. Unclaimed bookings expire after fifteen minutes.",
            "Students can borrow a laptop for 7 days with a valid campus ID. A laptop may be renewed once for 3 extra days if nobody is waiting. Return the laptop and its charger to the equipment desk.\n\nThe late fee for laptops is ₹50 per day, capped at ₹500. Report lost equipment to the equipment desk within 24 hours.",
            "Course books may be borrowed for 21 days. Students can check out up to five books at a time. Reference books must stay in the library.\n\nTo request an accessible copy of a textbook, email the accessibility team with the title and course code. The team normally responds within two working days.",
            "Reserve the podcast studio through the campus booking portal at least 24 hours in advance. The studio seats four people and includes two microphones. A staff member must unlock the studio.\n\nThe printing allowance is 100 black and white pages per semester. Colour printing costs ₹5 per page.",
        ],
    ),
    "south": (
        "South Campus Handbook",
        [
            "The South Campus library opens at 9 am on weekdays. The reading room closes at 7 pm on weekdays and at 4 pm on Saturdays.\n\nGroups can reserve a study room for 90 minutes per day. Bring a campus ID to collect the key from reception.",
            "Students can check out up to three course books for 14 days. Journals and archives can only be used in the reading room.\n\nA library card can be replaced at reception for ₹100. Bring a photograph and a valid campus ID.",
            "Students can borrow a laptop for 14 days from the South Campus service desk. Laptop renewals are unavailable during exams. Return all laptops by 4 pm on the due date.\n\nThe late fee for laptops is ₹25 per day, capped at ₹250. Students must report damage to the service desk before returning equipment.",
            "The printing allowance is 150 black and white pages per semester. Colour printing costs ₹4 per page.\n\nStudents can book the recording booth by visiting reception on the day of use. The booth can accommodate two people.",
        ],
    ),
    "lab": (
        "Maker Lab Field Guide",
        [
            "Complete the online induction and the supervised workshop before using the maker lab independently. A lab mentor records completion on the student access card.\n\nThe maker lab is open from 10 am to 6 pm on weekdays. Visitors must be accompanied by a mentor.",
            "Book a 3D printer using the maker lab calendar. Each student has a weekly allowance of 4 hours of 3D printing. Only the lab technician may approve longer printing jobs.\n\nUpload an STL file to the print queue before your session. The technician checks dimensions and confirms the estimated print time.",
            "Students can borrow a camera for 48 hours with a valid campus ID. A camera kit includes a battery, a memory card and a tripod.\n\nTo reserve a robotics kit, submit the team name and course code through the project portal. A team can keep the kit for 30 days.",
            "Project proposals are due on the first Friday in March. Each proposal must include a budget, the team members and a working prototype plan.\n\nThe annual showcase is held in the auditorium. Each team has five minutes to present a prototype and three minutes for questions.",
        ],
    ),
}

# The positive label belongs to one passage. Every query also gets competitive
# negatives from other passages. These texts never enter a user's search index.
TRAINING = [
    (
        "Participants can submit travel receipts within ten days of the visit.",
        [
            "When should I submit travel receipts?",
            "How many days do participants have to send receipts?",
        ],
    ),
    (
        "Travel grants cover train fares and lodging but exclude personal meals.",
        ["Does the travel grant cover meals?", "Which expenses are covered by travel grants?"],
    ),
    (
        "A supervisor must sign the internship agreement before the first shift.",
        ["Who signs the internship agreement?", "When should the supervisor sign the agreement?"],
    ),
    (
        "Interns record their weekly progress in the project journal every Monday.",
        ["Where do interns record progress?", "When is the weekly project journal updated?"],
    ),
    (
        "Project teams upload the final report as a PDF to the course portal.",
        ["How do teams submit the final report?", "Which file format is required for the report?"],
    ),
    (
        "The final report must include an abstract and a list of references.",
        ["What must the final report include?", "Are references required in the report?"],
    ),
    (
        "The summer internship lasts eight weeks with flexible start dates.",
        ["How long is the summer internship?", "How many weeks does the internship last?"],
    ),
    (
        "To reset a forgotten password, use the recovery link in the account settings.",
        ["How do I reset a password?", "Where is the recovery link?"],
    ),
    (
        "Project account access expires sixty days after graduation.",
        ["When does project account access expire?", "Can I use my account after graduation?"],
    ),
    (
        "Submit the design contest entry before noon on Thursday.",
        ["When is the design contest deadline?", "When should I submit a contest entry?"],
    ),
    (
        "The design contest winner receives a certificate and a cash prize.",
        ["What does the contest winner receive?", "Does the design contest award a prize?"],
    ),
    (
        "Equipment repair requests require a ticket number and a description of the fault.",
        [
            "What details does an equipment repair request need?",
            "Is a ticket number required for repairs?",
        ],
    ),
    (
        "A training badge is valid for six months from the date of issue.",
        ["How long is a training badge valid?", "When does the badge expire?"],
    ),
    (
        "The bicycle rental charge is 40 rupees per hour. Payment is collected at the gate.",
        ["What is the bicycle rental charge?", "Where do I pay for a bicycle rental?"],
    ),
    (
        "The bicycle parking area is located behind the east gate.",
        ["Where can I park my bicycle?", "Where is the bicycle parking area?"],
    ),
    (
        "The evening bus departs from the east gate at 6 pm.",
        ["Where does the evening bus depart from?", "What time is the evening bus?"],
    ),
    (
        "The maximum file size for a portfolio upload is 25 MB.",
        ["How large can a portfolio file be?", "What is the upload size limit for a portfolio?"],
    ),
    (
        "Students must include a sketch and a biography in their design portfolio.",
        [
            "What should students include in the portfolio?",
            "Is a sketch needed in the design portfolio?",
        ],
    ),
    (
        "Catering orders can be cancelled until 24 hours before the event.",
        [
            "When can a catering order be cancelled?",
            "How many hours before the event can I cancel catering?",
        ],
    ),
    (
        "Visitors collect event passes from the west gate on presentation of a ticket.",
        ["Where can visitors collect passes?", "How do visitors get event passes?"],
    ),
    (
        "Staff members can reserve an office for three days each month.",
        ["Who can reserve an office?", "For how many days can staff members reserve an office?"],
    ),
    (
        "A medical certificate is required for an absence longer than five days.",
        ["What is required for a long absence?", "When is a medical certificate required?"],
    ),
    (
        "Students may apply for the music scholarship by sending a recorded audition.",
        ["How to apply for the music scholarship?", "What does the scholarship application need?"],
    ),
    (
        "The music hall closes at 8 pm during the summer term.",
        ["What time does the music hall close?", "When is the hall closed in summer?"],
    ),
]
TRAIN_MISSES = [
    "Is there a bicycle repair warranty?",
    "What is the travel grant lottery number?",
    "Where can I buy event souvenirs?",
    "How many people passed the internship exam?",
    "What does the music scholarship cost?",
    "Is there a summer weather forecast?",
    "Who won the chess tournament?",
    "What is the graduate salary?",
]

# Gold labels are (exact sample document, physical page). Different documents
# and questions from TRAINING. A blank source means the answer is absent.
TEST_SET = [
    ("What time does the North Campus reading room close on weekdays?", "north", 1),
    ("What is the South Campus study room booking limit?", "south", 1),
    ("Where can I get an accessible copy of a textbook?", "north", 3),
    ("How can I reserve the podcast studio?", "north", 4),
    ("How much does a replacement library card cost?", "south", 2),
    ("How long can I borrow a camera?", "lab", 3),
    ("What does a camera kit include?", "lab", 3),
    ("How do I book a 3D printer?", "lab", 2),
    ("Which file should I upload to the print queue?", "lab", 2),
    ("When are project proposals due?", "lab", 4),
    ("What must a proposal include?", "lab", 4),
    ("How long is each team given to present a prototype?", "lab", 4),
    ("How do I get independent access to the maker lab?", "lab", 1),
    ("How long can I keep the robotics kit?", "lab", 3),
    ("When are South Campus laptop renewals unavailable?", "south", 3),
    ("Who won the football championship?", "", 0),
    ("What is the tuition refund deadline?", "", 0),
    ("How much is a scholarship worth?", "", 0),
    ("What are the campus cafeteria prices?", "", 0),
    ("Where is the laptop assembly factory?", "", 0),
]


@dataclass(frozen=True)
class Passage:
    doc: str
    name: str
    page: int
    text: str
    position: int


def clean(text):
    text = unicodedata.normalize("NFC", text).replace("\u00ad", "")
    text = re.sub(r"[\x00-\x09\x0b-\x1f]+", " ", text)
    # Preserve paragraph boundaries, collapse hard line wraps within a page.
    return "\n\n".join(
        " ".join(part.split()) for part in re.split(r"\n\s*\n", text) if part.strip()
    )


def sentences(text):
    pieces = re.split(r"(?<=[.!?。।])\s+|\n+", text)
    return [
        v.strip() for s in pieces for v in re.findall(r".{1,570}(?:\s+|$)|.{1,570}", s) if v.strip()
    ]


def make_passages(doc, name, pages):
    """Never cross page boundaries. Overlap one sentence in long paragraphs."""
    for page, text in enumerate(pages, 1):
        position = 0
        for para in text.split("\n\n"):
            group = []
            for sentence in sentences(para):
                if group and sum(map(len, group)) + len(group) + len(sentence) > 790:
                    yield Passage(doc, name, page, " ".join(group), position)
                    position += 1
                    group = (
                        group[-1:]
                        if len(group) > 1 and len(group[-1]) + len(sentence) < 740
                        else []
                    )
                group.append(sentence)
            if group:
                yield Passage(doc, name, page, " ".join(group), position)
                position += 1


def samples():
    return [
        p
        for doc, (title, pages) in BENCHMARK_DOCS.items()
        for p in make_passages(doc, title, pages)
    ]


# ---- Retrieval and supervised learning ---------------------------------
FEATURE_NAMES = [
    "BM25",
    "TF-IDF",
    "Spelling",
    "Topic similarity",
    "Term coverage",
    "Sentence match",
    "Word pairs",
]
STOP = (
    set(ENGLISH_STOP_WORDS)
    | {
        "does",
        "did",
        "tell",
        "know",
        "need",
        "needs",
        "want",
        "explain",
        "long",
        "like",
        "information",
        "document",
        "documents",
        "according",
        "please",
        "give",
        "required",
    }
) - {"before", "after", "not", "without", "system"}
WORD = re.compile(r"(?u)\b\w[\w+#-]*")


def terms(text):
    out = []
    for x in WORD.findall(text.casefold()):
        if x in STOP or len(x) < 2 and not x.isdigit():
            continue
        if len(x) > 5 and x.endswith("ies"):
            x = x[:-3] + "y"
        elif len(x) > 4 and x.endswith("s") and not x.endswith(("us", "ss", "is", "ics")):
            x = x[:-1]
        out.append(x)
    return out


def dense_col(matrix, q):
    return (matrix @ q.T).toarray().ravel()


def pairs(words):
    return set(zip(words, words[1:]))


class SearchIndex:
    """One shared sparse matrix per collection. Local LSA learns latent topics."""

    def __init__(self, passages):
        self.rows = passages
        self.n = len(passages)
        if not self.n:
            return
        self.tokens = [terms(p.text) for p in passages]
        texts = [" ".join(t) or "_empty" for t in self.tokens]
        self.word = TfidfVectorizer(
            ngram_range=(1, 2),
            tokenizer=str.split,
            token_pattern=None,
            sublinear_tf=True,
            max_features=42000,
        )
        self.X = self.word.fit_transform(texts)
        self.char = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 4), sublinear_tf=True, max_features=35000
        )
        self.C = self.char.fit_transform(texts)
        self.tf = [Counter(t) for t in self.tokens]
        self.avg = max(1, float(np.mean(list(map(len, self.tokens)))))
        df = Counter(w for counts in self.tf for w in counts)
        self.idf = {w: math.log(1 + (self.n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.topic = None
        dims = min(40, self.n // 2, self.X.shape[1] - 1)
        if dims >= 2 and len(set(texts)) > 2:
            self.topic = TruncatedSVD(n_components=dims, random_state=42, n_iter=6)
            self.Z = normalize(self.topic.fit_transform(self.X))
        self.sentence_sets = [[set(terms(s)) for s in sentences(p.text)] for p in passages]
        self.grams = [pairs(t) for t in self.tokens]

    def features(self, question):
        """Return one row per passage. Columns have the order of FEATURE_NAMES."""
        qt = terms(question)
        unique = set(qt)
        text = " ".join(qt)
        vector = self.word.transform([text])
        word = dense_col(self.X, vector)
        char = dense_col(self.C, self.char.transform([text]))
        latent = np.zeros(self.n)
        if self.topic is not None:
            latent = np.maximum(0, self.Z @ normalize(self.topic.transform(vector))[0])
        bm = np.zeros(self.n)
        coverage = np.zeros(self.n)
        best = np.zeros(self.n)
        bigrams = np.zeros(self.n)
        g = pairs(qt)
        for i, counts in enumerate(self.tf):
            # BM25 term saturation and passage length normalization.
            denominator = 1.5 * (0.25 + 0.75 * len(self.tokens[i]) / self.avg)
            raw = sum(
                self.idf[w] * counts[w] * 2.5 / (counts[w] + denominator)
                for w in unique
                if w in counts
            )
            bm[i] = raw / (raw + 3.0)
            coverage[i] = len(unique.intersection(counts)) / max(1, len(unique))
            best[i] = max((len(unique & s) for s in self.sentence_sets[i]), default=0) / max(
                1, len(unique)
            )
            bigrams[i] = len(self.grams[i] & g) / max(1, len(g))
        return np.column_stack([bm, word, char, latent, coverage, best, bigrams]).clip(0, 1)

    def summary(self, doc, limit=4):
        """Extract diverse passages by balancing centrality and redundancy."""
        ids = [i for i, p in enumerate(self.rows) if p.doc == doc]
        if not ids:
            return []
        subset = self.X[ids]
        center = normalize(np.asarray(subset.mean(axis=0)))[0]
        central = subset @ center
        redundancy = np.zeros(len(ids))
        picked = []
        for _ in range(min(limit, len(ids))):
            priority = 0.7 * central - 0.3 * redundancy
            priority[picked] = -1
            i = int(np.argmax(priority))
            if picked and redundancy[i] > 0.91:
                break
            picked.append(i)
            redundancy = np.maximum(redundancy, dense_col(subset, subset[i]))
        return [reference(self.rows[ids[j]]) for j in sorted(picked)]


def shortlist(values, n=5):
    return np.argsort(-values, kind="stable")[:n]


def hybrid(F):
    return F @ np.array([0.30, 0.23, 0.12, 0.12, 0.12, 0.06, 0.05])


def training_pairs():
    """Positive passages and the three most competitive wrong answers per query."""
    source = [Passage("train", "Training", i + 1, s, 0) for i, (s, _) in enumerate(TRAINING)]
    idx = SearchIndex(source)
    X, y = [], []
    for i, (_text, questions) in enumerate(TRAINING):
        for question in questions:
            F = idx.features(question)
            negatives = [j for j in shortlist(hybrid(F), 4) if j != i][:3]
            X.extend([F[i], *F[negatives]])
            y.extend([1, 0, 0, 0])
    for question in TRAIN_MISSES:
        F = idx.features(question)
        X.extend(F[shortlist(hybrid(F), 3)])
        y.extend([0, 0, 0])
    return np.asarray(X), np.asarray(y)


BASE_X, BASE_Y = training_pairs()


def train_ranker(feedback=()):
    """Refit a regularized model on local labels. Each newer vote replaces its old one."""
    X, y = BASE_X, BASE_Y
    weights = np.where(y == 1, 2.4, 1.0)
    if feedback:
        X = np.vstack((X, [json.loads(r["features"]) for r in feedback]))
        y = np.append(y, [int(r["positive"]) for r in feedback])
        weights = np.append(weights, np.full(len(feedback), min(4.0, 150.0 / len(feedback))))
    # Keep the same regularization on scikit-learn releases using either parameter.
    modern = "alpha" in LogisticRegression().get_params()
    penalty = {"alpha": 1.0 / 3} if modern else {"C": 3.0}
    model = LogisticRegression(max_iter=500, random_state=42, **penalty)
    model.fit(X, y, sample_weight=weights)
    return model


def lexical_support(q, p):
    """Give a little weight to a title match when the query names a source."""
    query = set(terms(q))
    shared = query.intersection(terms(p.name)) - set(terms(p.text))
    return len(shared) / max(1, len(query))


def ranked(idx, question, model, allowed=None):
    F = idx.features(question)
    scores = model.predict_proba(F)[:, 1]
    for i, p in enumerate(idx.rows):
        # An exact document name can break ties. It cannot supply all the evidence.
        if allowed is not None and p.doc not in allowed:
            scores[i] = -1
        else:
            scores[i] = min(1.0, scores[i] + 0.18 * lexical_support(question, p))
    return F, scores


TIME_CUE = re.compile(
    r"\b(?:\d+|[a-z]+day|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
    r"june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|"
    r"noon|midnight|morning|evening|during|before|after|within|until|daily|annually|"
    r"weekly|monthly|end of|start of|to be announced|pending|postponed|cancelled)\b",
    re.I,
)
FEE_KIND = re.compile(
    r"\b(application|admission|exam(?:ination)?|tuition|late|registration|processing|"
    r"cancellation|renewal|delivery|service|booking|replacement)\s+(?:fees?|charges?)\b",
    re.I,
)


def fee_kinds(text):
    return {kind.casefold().replace("examination", "exam") for kind in FEE_KIND.findall(text)}


def has_detail(q, text):
    """Filter obvious heading-only or missing-detail matches. These are conservative rules."""
    if text.rstrip().endswith(("?", "？")):
        return False
    if len(text.split()) <= 4 and not re.search(r"[\d.!?@]", text):
        return False
    question = q.casefold()
    # A matching subject alone (applications, laptops) cannot supply the requested detail.
    if re.search(r"\bfees?\b", question):
        if not re.search(r"\b(?:fees?|costs?|charg(?:e|es|ed)|price|waived|free|payable)\b", text, re.I):
            return False
        requested, found = fee_kinds(question), fee_kinds(text)
        if requested and found and requested.isdisjoint(found):
            return False
    if re.search(r"\bbrands?\b", question) and not re.search(
        r"\b(?:brands?|manufacturer|make|model)\b", text, re.I
    ):
        return False
    if re.search(r"\b(phone|telephone|mobile|contact)\s*(number|no\b)", question):
        return bool(re.search(r"(?:\d[ +().-]*){7,}", text))
    if re.search(r"\be-?mail address\b", question):
        return "@" in text
    if re.search(r"\b(when|what time|what date|which date|deadline)\b", question):
        return bool(TIME_CUE.search(text))
    if re.search(r"\b(location|venue|which room|where is)\b", question):
        return bool(
            re.search(
                r"\b(in|at|located|room|hall|floor|campus|location|venue|address|online|building)\b",
                text,
                re.I,
            )
        )
    return True


def supported(q, passage, features, score, excerpt):
    title = lexical_support(q, passage)
    return bool(
        score >= 0.35 and features[4] > 0 and features[4] + title >= 0.46 and has_detail(q, excerpt)
    )


def reference(p, question=""):
    choices = sentences(p.text) or [p.text]
    q = set(terms(question))

    def quality(s):
        words = terms(s)
        return (
            bool(q.intersection(words)),
            has_detail(question, s),
            len(q.intersection(words)) + 0.45 * len(pairs(terms(question)) & pairs(words)),
            -0.0001 * len(s),
        )

    excerpt = max(choices, key=quality) if q else choices[0]
    return {
        "doc": p.doc,
        "name": p.name,
        "page": p.page,
        "position": p.position,
        "text": p.text,
        "quote": excerpt,
    }


def search(index, question, model, allowed=None, limit=4):
    if not index.n or not terms(question):
        return {"accepted": False, "hits": []}
    F, scores = ranked(index, question, model, allowed)
    results = []
    for i in shortlist(scores, index.n):
        p = index.rows[i]
        if scores[i] < 0 or F[i, 4] == 0:
            continue
        if any(x["quote"] in p.text and p.doc == x["doc"] for x in results):
            continue
        hit = reference(p, question)
        results.append(
            dict(
                hit,
                score=round(float(scores[i]), 5),
                features=F[i].round(6).tolist(),
                supported=supported(question, p, F[i], scores[i], hit["quote"]),
            )
        )
        if len(results) >= limit:
            break
    # Present supported snippets first while preserving their model ordering.
    results.sort(key=lambda hit: not hit["supported"])
    return {"accepted": bool(results and results[0]["supported"]), "hits": results}


def evaluate():
    """Fixed offline test. Deliberately excludes personal feedback and uploads."""
    idx = SearchIndex(samples())
    model = train_ranker()
    rows = []
    for q, doc, page in TEST_SET:
        F, ml = ranked(idx, q, model)
        ranks = []
        for values in (F[:, 0], hybrid(F), ml):
            ordered = shortlist(values, len(values))
            rank = next(
                (
                    k + 1
                    for k, i in enumerate(ordered)
                    if values[i] > 0 and (idx.rows[i].doc, idx.rows[i].page) == (doc, page)
                ),
                0,
            )
            ranks.append(rank)
        reply = search(idx, q, model)
        accepted = reply["accepted"]
        hit = reply["hits"][0] if accepted else None
        rows.append(
            dict(
                question=q,
                doc=doc,
                page=page,
                ranks=ranks,
                accepted=accepted,
                right=bool(hit and (hit["doc"], hit["page"]) == (doc, page)),
                returned=hit["name"] + " · p. " + str(hit["page"]) if hit else "Declined",
            )
        )
    known = [r for r in rows if r["doc"]]
    missing = [r for r in rows if not r["doc"]]
    metrics = []
    for j, label in enumerate(["BM25", "Hybrid", "ML ranker"]):
        r = [x["ranks"][j] for x in known]
        metrics.append(
            {
                "method": label,
                "top1": r.count(1),
                "top3": sum(0 < i <= 3 for i in r),
                "mrr": round(sum(1 / i for i in r if i) / len(r), 3),
            }
        )
    return {
        "metrics": metrics,
        "known": len(known),
        "unknown": len(missing),
        "declined": sum(not r["accepted"] for r in missing),
        "answered": sum(r["right"] for r in known),
        "rows": rows,
    }


# ---- Local storage and text extraction ---------------------------------
def clean_pdf(text):
    """Separate short headings from prose and keep lines of normal paragraphs together."""
    blocks = []
    last = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            last = ""
            continue
        is_heading = (
            len(line) < 53
            and not re.search(r"[.!?,;]$", line)
            and (line.istitle() or line.isupper() or len(line.split()) <= 4)
        )
        new = (
            not last
            or last.endswith((".", "!", "?", ":", "।"))
            or is_heading
            or line.startswith(("•", "– ", "- "))
        )
        if new or not blocks:
            blocks.append(line)
        else:
            blocks[-1] += " " + line
        last = "" if is_heading else line
    return clean("\n\n".join(blocks))


def read_pages(name, data, ocr_pages=None):
    if ocr_pages is None:
        ocr_pages = []
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Choose a nonempty file up to 12 MB.")
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        if b"%PDF-" not in data[:1024]:
            raise ValueError("This file is not a readable PDF.")
        try:
            pdf = PdfReader(io.BytesIO(data))
            if pdf.is_encrypted and not pdf.decrypt(""):
                raise ValueError("Unlock the PDF first, then upload a readable copy.")
            if len(pdf.pages) > MAX_PAGES:
                raise ValueError("Split this PDF into files of at most 250 pages.")
            pages = []
            total = 0
            scan_indices = []
            for i, page in enumerate(pdf.pages):
                text = clean_pdf(page.extract_text() or "")
                total += len(text)
                if total > MAX_CHARS:
                    raise ValueError("Split large documents into smaller files first.")
                pages.append(text)
                if not text.strip() and "/Contents" in page:
                    scan_indices.append(i)
            if scan_indices:
                for i, text in read_scans(data, scan_indices).items():
                    pages[i] = clean(text.replace("\n", "\n\n"))
                    if pages[i]:
                        ocr_pages.append(i + 1)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("Could not extract this PDF. Try an unlocked text-based PDF.") from exc
    elif ext in (".png", ".jpg", ".jpeg"):
        pages = [clean(read_image(data).replace("\n", "\n\n"))]
        ocr_pages.append(1)
    elif ext == ".docx":
        pages = [clean(text) for text in read_docx(data, MAX_CHARS, MAX_PAGES)]
    elif ext in (".md", ".txt"):
        try:
            value = data.decode("utf-8-sig")
            if "\0" in value:
                raise ValueError("Choose a UTF-8 text file.")
        except UnicodeDecodeError as exc:
            raise ValueError("Please save your text as UTF-8 first.") from exc
        if value.count("\f") >= MAX_PAGES or len(value) > 2 * MAX_CHARS:
            raise ValueError("Split the file into smaller documents first.")
        # Preserve field boundaries in simple forms and key/value lists.
        pages = [clean(re.sub(r"(?<=\d)[ \t]*\r?\n", "\n\n", x)) for x in value.split("\f")]
    else:
        raise ValueError("Choose a PDF, DOCX, PNG, JPEG, TXT or Markdown file.")
    if len(pages) > MAX_PAGES or sum(map(len, pages)) > MAX_CHARS:
        raise ValueError("Split the file into smaller documents first.")
    if not any(terms(p) for p in pages):
        raise ValueError(
            "No searchable text found. Check the original or try a sharper scan for OCR."
        )
    return pages


# The two example notices are real PDFs, read through the same code as uploads.
# They are excluded from the original retrieval benchmark.
NOTICES = {}
for key, name in [("early", "Internship-Original.pdf"), ("late", "Internship-Revised.pdf")]:
    NOTICES[key] = (name, read_pages(name, (ROOT / "samples" / name).read_bytes()))
FAQ = "Placement-FAQ.pdf"
EXAMPLES = {
    **BENCHMARK_DOCS,
    **NOTICES,
    "faq": (FAQ, read_pages(FAQ, (ROOT / "samples" / FAQ).read_bytes())),
}


class Store:
    def __init__(self, path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(exist_ok=True, parents=True, mode=0o700)
            # Limit access for newly created files on systems with POSIX permissions.
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(fd)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        try:
            self.ledger = initialize(self.db)
            self.demo = SearchIndex(
                [p for k, (n, pages) in EXAMPLES.items() for p in make_passages(k, n, pages)]
            )
            self.docs, self.mine = self.build_index()
            self.model, self.votes = self.fit_ranker()
        except Exception:
            self.db.close()
            raise

    def build_index(self):
        docs = {
            r["id"]: (r["name"], json.loads(r["pages"]))
            for r in self.db.execute("SELECT * FROM docs ORDER BY rowid")
        }
        index = SearchIndex(
            [p for k, (n, pages) in docs.items() for p in make_passages(k, n, pages)]
        )
        return docs, index

    def fit_ranker(self):
        rows = self.db.execute(
            "SELECT features,positive FROM votes ORDER BY rowid DESC LIMIT 500"
        ).fetchall()
        return train_ranker(rows), len(rows)

    def add(self, name, data, prepared=None):
        if not data or len(data) > MAX_BYTES:
            raise ValueError("Choose a nonempty file up to 12 MiB.")
        name = name.replace("\\", "/").split("/")[-1].strip()
        if not name or len(name) > 180 or any(ord(c) < 32 for c in name):
            raise ValueError("Use a shorter document name.")
        key = hashlib.sha256(data).hexdigest()[:32]
        if key in self.docs:
            return key, "Already indexed"
        if len(self.docs) >= MAX_DOCS:
            raise ValueError("Remove a document first. The local limit is 25 files.")
        if prepared is None:
            ocr = []
            pages = read_pages(name, data, ocr)
        else:
            pages, ocr = prepared
        # Avoid ambiguous selectors when two versions have the same file name.
        if any(n.casefold() == name.casefold() for n, _ in self.docs.values()):
            name = f"{Path(name).stem} ({key[:6]}){Path(name).suffix}"
        n = sum(1 for _ in make_passages(key, name, pages))
        if n > MAX_PASSAGES or self.mine.n + n > LIBRARY_PASSAGES:
            raise ValueError("Too many passages. Split this file or remove older documents.")
        with self.db:
            self.db.execute("INSERT INTO docs VALUES(?,?,?)", (key, name, json.dumps(pages)))
            self.ledger.add(key, data, pages, ocr)
            fresh = self.build_index()
        self.docs, self.mine = fresh
        return key, "Indexed"

    def remove(self, key):
        if key not in self.docs:
            raise ValueError("Choose an uploaded document to remove.")
        with self.db:
            self.db.execute("DELETE FROM decisions WHERE older=? OR newer=?", (key, key))
            self.ledger.remove(key)
            self.db.execute("DELETE FROM docs WHERE id=?", (key,))
            self.db.execute("DELETE FROM votes WHERE doc=?", (key,))
            self.db.execute("DELETE FROM history WHERE sample=0 AND (scope=? OR scope='')", (key,))
            fresh = self.build_index()
            model = self.fit_ranker()
        self.docs, self.mine = fresh
        self.model, self.votes = model

    def collection(self, sample):
        return (EXAMPLES, self.demo) if sample else (self.docs, self.mine)

    def by_doc(self, key):
        docs, idx = self.collection(key in EXAMPLES)
        if key not in docs:
            raise ValueError("This document is unavailable. Refresh the library.")
        return docs[key], idx

    def state(self):
        documents = []
        for source in (True, False):
            docs, index = self.collection(source)
            counts = Counter(p.doc for p in index.rows)
            for k, (title, pages) in docs.items():
                documents.append(
                    dict(
                        id=k,
                        name=title,
                        sample=source,
                        pages=len(pages),
                        blanks=sum(not p for p in pages),
                        passages=counts[k],
                        ocr_pages=self.ledger.metadata(k)["ocr_pages"],
                    )
                )
        recent = [
            dict(r) for r in self.db.execute("SELECT * FROM history ORDER BY id DESC LIMIT 24")
        ]
        return dict(
            docs=documents,
            history=recent,
            votes=self.votes,
            features=FEATURE_NAMES,
            training=len(BASE_Y),
            weights=self.model.coef_[0].round(3).tolist(),
        )

    def remember(self, question, sample, scope):
        with self.db:
            self.db.execute(
                "DELETE FROM history WHERE question=? AND sample=? AND scope=?",
                (question, sample, scope),
            )
            self.db.execute(
                "INSERT INTO history(sample,question,scope) VALUES(?,?,?)",
                (sample, question, scope),
            )
            self.db.execute(
                "DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT 32)"
            )

    def ask(self, q, sample, scope="", remember=True):
        docs, index = self.collection(sample)
        if scope and scope not in docs:
            raise ValueError("That file is outside this library.")
        q = q.strip()
        if not q:
            raise ValueError("Type a question first.")
        result = search(index, q, self.model, {scope} if scope else None)
        for h in result["hits"]:
            vote = self.db.execute(
                "SELECT positive FROM votes WHERE doc=? AND question=? AND page=? AND pos=?",
                (h["doc"], q, h["page"], h["position"]),
            ).fetchone()
            h["vote"] = vote[0] if vote else None
            h["contributions"] = (self.model.coef_[0] * np.array(h["features"])).round(3).tolist()
            h["ocr"] = h["page"] in self.ledger.metadata(h["doc"])["ocr_pages"]
        if remember:
            self.remember(q, sample, scope)
        return result

    def rate(self, doc, question, page, position, positive):
        _document, idx = self.by_doc(doc)
        i = next(
            (
                i
                for i, p in enumerate(idx.rows)
                if (p.doc, p.page, p.position) == (doc, page, position)
            ),
            None,
        )
        if i is None:
            raise ValueError("The passage is unavailable.")
        features = idx.features(question)[i].round(6).tolist()
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO votes VALUES(?,?,?,?,?,?)",
                (doc, question.strip(), page, position, json.dumps(features), int(positive)),
            )
            model = self.fit_ranker()
        self.model, self.votes = model
