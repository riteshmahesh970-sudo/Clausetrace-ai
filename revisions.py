"""Page-aware text comparison and local review decisions.

First cancel exact, whitespace-normalized copies even if they moved.
Then propose one-to-one edits from character n-gram TF-IDF similarity.
Nothing left unmatched disappears from the report.
"""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from difflib import SequenceMatcher
from hashlib import sha256
import json
import re
import time

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from engine import sentences

MAX_UNITS = 2400
MIN_SIMILARITY = 0.54
TOKEN = re.compile(r"\d+(?:[.,:/-]\d+)*|[^\W\d_]+|\s+|.", re.UNICODE)
TOPICS = [
    ("Deadline", r"\b(deadlines?|due date|apply by|last date|submit by|closes? on)\b"),
    ("Eligibility", r"\b(eligible|eligibility|cgpa|gpa|qualifications?|minimum grade)\b"),
    ("Stipend", r"\b(stipend|salary|remuneration|compensation)\b"),
    ("Documents", r"\b(documents?|attach|resume|printed copy|certificate|transcript|upload)\b"),
    ("Schedule", r"\b(interview|exam|orientation|session|appointment)\b"),
    ("Payment", r"\b(price|payment|fee|deposit|costs?|payable|refund)\b"),
    ("Duration", r"\b(hours?|days?|weeks?|months?|duration)\b"),
]


@dataclass(frozen=True)
class Unit:
    page: int
    index: int
    text: str


def units(pages):
    parts = []
    for number, page in enumerate(pages, 1):
        for i, line in enumerate(sentences(page)):
            parts.append(Unit(number, i, line))
            if len(parts) > MAX_UNITS:
                raise ValueError(
                    "This comparison exceeds 2,400 text segments in one document. "
                    "Compare smaller sections. Search still works on the full file."
                )
    return parts


def compare_tokens(before, after):
    """Return plain text runs. Both the browser and the HTML writer escape them."""
    a, b = TOKEN.findall(before), TOKEN.findall(after)
    x, y = [], []
    for op, i, j, k, m in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if j > i:
            x.append(["".join(a[i:j]), op != "equal"])
        if m > k:
            y.append(["".join(b[k:m]), op != "equal"])
    return x, y


def align(older, newer):
    """Yield high-similarity pairs first. Blocked multiplication bounds peak memory."""
    if not older or not newer:
        return []
    lines = [u.text for u in older + newer]
    vector = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 4),
        dtype=np.float32,
        max_features=50000,
        sublinear_tf=True,
    )
    features = vector.fit_transform(lines)
    left, right = features[: len(older)], features[len(older) :]
    candidates = []
    for start in range(0, len(older), 64):
        block = (left[start : start + 64] @ right.T).toarray()
        for offset, row in enumerate(block):
            i = start + offset
            eligible = np.flatnonzero(row >= MIN_SIMILARITY)
            nearest = sorted(eligible, key=lambda j: (-float(row[j]), abs(i - j)))[:6]
            for j in nearest:
                candidates.append((-float(row[j]), abs(i - int(j)), i, int(j)))
    used_left, used_right, pairs = set(), set(), []
    for negative, _, i, j in sorted(candidates):
        if i not in used_left and j not in used_right:
            pairs.append((i, j, min(1, round(-negative, 3))))
            used_left.add(i)
            used_right.add(j)
    return pairs


def make_change(before, after, similarity=None):
    a = before.text if before else ""
    b = after.text if after else ""
    left_runs, right_runs = compare_tokens(a, b)
    topic = next(
        (title for title, pattern in TOPICS if re.search(pattern, a + " " + b, re.I)), "Text"
    )

    def ref(u, parts):
        if u is None:
            return None
        return dict(page=u.page, index=u.index, text=u.text, parts=parts)

    key = sha256(
        json.dumps([vars(u) if u else None for u in (before, after)], sort_keys=True).encode()
    ).hexdigest()[:24]
    return dict(
        id=key,
        kind="edited" if a and b else ("added" if b else "removed"),
        topic=topic,
        before=ref(before, left_runs),
        after=ref(after, right_runs),
        similarity=similarity,
    )


def compare_pages(left, right):
    """Treat each occurrence separately. Match page-independent copies before fuzzy edits."""
    originals, revisions = units(left), units(right)
    buckets = defaultdict(deque)
    for j, line in enumerate(revisions):
        buckets[" ".join(line.text.split())].append(j)
    unchanged, remaining = set(), []
    for line in originals:
        pool = buckets[" ".join(line.text.split())]
        if pool:
            unchanged.add(pool.popleft())
        else:
            remaining.append(line)
    others = [u for j, u in enumerate(revisions) if j not in unchanged]
    matches = align(remaining, others)
    taken = {i for i, _, _ in matches}
    mapping = {j: (remaining[i], score) for i, j, score in matches}
    output = []
    for j, unit in enumerate(others):
        before, score = mapping.get(j, (None, None))
        output.append(make_change(before, unit, score))
    output.extend(make_change(u, None) for i, u in enumerate(remaining) if i not in taken)
    counts = Counter(c["kind"] for c in output)
    assert len(originals) == len(unchanged) + counts["edited"] + counts["removed"]
    assert len(revisions) == len(unchanged) + counts["edited"] + counts["added"]
    return dict(
        items=output,
        unchanged=len(unchanged),
        counts={k: counts[k] for k in ("edited", "added", "removed")},
    )


class ReviewBook:
    """One in-memory pair cache. Each decision belongs to an ordered pair in SQLite."""

    def __init__(self, store):
        self.store = store
        self.pair = None
        self.data = None

    def invalidate(self, doc):
        if self.pair and doc in self.pair:
            self.pair = self.data = None

    def _compute(self, sample, left, right):
        docs, _ = self.store.collection(sample)
        if left == right or left not in docs or right not in docs:
            raise ValueError("Choose two different documents from the same library.")
        if self.pair != (left, right):
            start = time.perf_counter()
            result = compare_pages(docs[left][1], docs[right][1])
            result["elapsed_ms"] = round(1000 * (time.perf_counter() - start), 1)
            result["sources"] = [
                dict(
                    id=k,
                    name=docs[k][0],
                    pages=len(docs[k][1]),
                    blanks=[i for i, s in enumerate(docs[k][1], 1) if not s.strip()],
                )
                for k in (left, right)
            ]
            result["sample"] = sample
            self.pair, self.data = (left, right), result
        return self.data

    def compare(self, sample, left, right):
        data = self._compute(sample, left, right)
        saved = {
            r["change_id"]: (bool(r["done"]), r["note"])
            for r in self.store.db.execute(
                "SELECT change_id, done, note FROM decisions WHERE older=? AND newer=?",
                (left, right),
            )
        }
        items = []
        for c in data["items"]:
            done, note = saved.get(c["id"], (False, ""))
            items.append(dict(c, done=done, note=note))
        return dict(data, items=items)

    def record(self, sample, left, right, change_id, done, note):
        data = self._compute(sample, left, right)
        if not any(c["id"] == change_id for c in data["items"]):
            raise ValueError("The comparison has changed. Reopen it and try again.")
        note = note.strip()
        with self.store.db:
            self.store.db.execute(
                "INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?)",
                (left, right, change_id, int(done), note),
            )
            self.store.ledger.log(
                "Revision reviewed" if done else "Revision updated",
                [left, right],
                [change_id, done, note],
            )
        return dict(done=bool(done), note=note)
