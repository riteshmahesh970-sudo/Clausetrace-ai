"""Conservative, page-grounded extraction for comparable English notices and policies."""

from collections import Counter, OrderedDict
from datetime import date
from decimal import Decimal
import json
import re
from pathlib import Path

from ledger import now
from verify_report import canonical, digest

FIELDS = {
    "deadline": "Application deadline",
    "cgpa": "Minimum CGPA",
    "stipend": "Stipend",
    "duration": "Programme duration",
    "fee": "Application fee",
    "deposit": "Security deposit",
    "attendance": "Minimum attendance",
    "notice": "Notice period",
    "payment": "Payment term",
}
STATUSES = {
    "different": "Values differ",
    "aligned": "Values match",
    "context": "Check context",
    "single": "One source",
}
MONTHS = (
    "January February March April May June July August September October November December".split()
)
MONTH = {key.lower(): i for i, m in enumerate(MONTHS, 1) for key in [m, m[:3]]}
MONTH["sept"] = 9
DATES = re.compile(
    r"\b(?:(\d{4})-(\d{2})-(\d{2})|(\d{1,2})(?:st|nd|rd|th)?[ \-]+([a-z]{3,9})\.?[, \-]+(\d{4})|([a-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?[,\s]+(\d{4}))\b"
)
CLOCK = re.compile(r"\b(?:at\s*)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\b(\d{1,2}):(\d{2})\b")
CURRENCY = {
    "rs": "INR",
    "inr": "INR",
    "₹": "INR",
    "$": "$",
    "usd": "USD",
    "€": "EUR",
    "eur": "EUR",
    "£": "GBP",
    "gbp": "GBP",
}
MONEY = re.compile(
    r"(?<!\w)(inr|rs\.?|usd|gbp|eur|[₹$£€])\s*(\d[\d,]{0,16}(?:\.\d{1,2})?)(?!\d|\.\d|[a-z])"
)
WORDS = {
    s: i + 1
    for i, s in enumerate("one two three four five six seven eight nine ten eleven twelve".split())
}
WORDS.update(
    thirteen=13,
    fourteen=14,
    fifteen=15,
    sixteen=16,
    seventeen=17,
    eighteen=18,
    nineteen=19,
    twenty=20,
    thirty=30,
    forty=40,
    fifty=50,
    sixty=60,
    ninety=90,
)
PERIOD = re.compile(
    r"(?<![\d.,])(\d{1,4}|\b(?:"
    + "|".join(WORDS)
    + ")"
    + r")[ -]*((?:business |working |calendar )?days?|weeks?|months?|years?)\b"
)
CAUTION = re.compile(
    r"\b(?:no|not|except|unless|either|before|after|maximum|instead|up to|less than|more than|above|below|between|waived|optional|approximately|estimated|tentative|old|previous|only if|subject to)\b|\d\s*[-–/]\s*\d(?!\d*-)"
)


def deadline(s):
    dates = list(DATES.finditer(s))
    if len(dates) != 1:
        return
    match = dates[0]
    try:
        if match[1]:
            d = date(*map(int, match.groups()[:3]))
        elif match[4]:
            d = date(int(match[6]), MONTH[match[5]], int(match[4]))
        else:
            d = date(int(match[9]), MONTH[match[7]], int(match[8]))
    except (KeyError, ValueError):
        return
    result = f"{d.day} {MONTHS[d.month-1][:3]} {d.year}"
    clocks = list(CLOCK.finditer(s))
    if len(clocks) > 1:
        return
    if clocks:
        c = clocks[0]
        hour, minute = int(c[1] or c[4]), int(c[2] or c[5] or 0)
        if minute >= 60 or hour >= 24 or (c[3] and not 1 <= hour <= 12):
            return
        if c[3]:
            hour = hour % 12 + (12 if c[3] == "pm" else 0)
        result += f" · {hour:02}:{minute:02}"
        zone = re.match(r"\s*(ist|utc|gmt|[epcm][ds]t)\b", s[c.end() :])
        if zone:
            result += " " + zone[1].upper()
    return result


def money(s):
    if re.search(r"\d\s*(?:-|–|to)\s*\d", s):
        return
    matches = MONEY.findall(s)
    if len(matches) != 1 or re.search(r"\b(?:lakh|lakhs|crore|million|thousand|billion)\b", s):
        return
    cur, amount = matches[0]
    amount = amount.rstrip(",")
    if not re.fullmatch(
        r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?", amount
    ):
        return
    value = Decimal(amount.replace(",", ""))
    period = ""
    for term, pattern in [
        ("month", r"\bmonthly\b|(?:per\s+|/\s*)month\b"),
        ("year", r"\b(?:annually|annual|yearly)\b|(?:per\s+|/\s*)(?:year|annum)\b"),
        ("week", r"\bweekly\b|(?:per\s+|/\s*)week\b"),
        ("day", r"\bdaily\b|(?:per\s+|/\s*)day\b"),
    ]:
        if re.search(pattern, s):
            if period:
                return
            period = " / " + term
    return CURRENCY[cur.rstrip(".")] + " " + f"{value:,.2f}".removesuffix(".00") + period


def period(s):
    if re.search(r"\d\s*(?:-|–|to)\s*\d", s):
        return
    matches = PERIOD.findall(s)
    if len(matches) != 1:
        return
    number, unit = matches[0]
    number = int(WORDS.get(number, number))
    if number <= 0:
        return
    return f"{number} {unit.rstrip('s')}" + ("s" if number != 1 else "")


def candidates(sentence):
    """Match explicit labels only. Never extrapolate missing currency, date or units."""
    s = sentence.lower()
    if re.search(
        r"\b(?:apply by|applications? (?:deadline|close|due|must be submitted)|last date to apply|deadline (?:for applications|to apply)|closing date for applications)\b",
        s,
    ):
        yield "deadline", deadline(s)
    if "cgpa" in s and re.search(r"\b(?:minimum|min|at least|required|eligibility)\b|>=", s):
        s_grade = re.sub(r"(?<=\d)\s*(?:/|out of)\s*10\b", "", s)
        values = re.findall(r"(?<![\d.,])(\d{1,2}(?:\.\d+)?)(?!\d|\.\d)", s_grade)
        if len(values) == 1 and 0 <= float(values[0]) <= 10:
            value = format(Decimal(values[0]).normalize(), "f")
            yield "cgpa", value if "." in value else value + ".0"
        else:
            yield "cgpa", None
    if "attendance" in s and re.search(r"\b(?:minimum|min|required|at least)\b", s):
        values = re.findall(r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s*%", s)
        if len(values) == 1 and float(values[0]) <= 100:
            yield "attendance", format(Decimal(values[0]).normalize(), "f") + "%"
        else:
            yield "attendance", None
    amounts = [
        k
        for k, label in (
            ("stipend", "stipend"),
            ("fee", "application fee"),
            ("deposit", "security deposit"),
        )
        if label in s
    ]
    if len(amounts) == 1:
        yield amounts[0], money(s)
    if "notice period" in s or "days' notice" in s:
        yield "notice", period(s)
    elif re.search(r"\b(?:payment (?:terms?|is due|due|within)|payable within|net payment)\b", s):
        yield "payment", period(s)
    elif re.search(
        r"(?:internship|programme|program|course|training|contract)(?:\s+(?:will|shall|is))?\s*(?:runs? for|lasts?|duration|length|for|is for)|duration of (?:the )?(?:internship|course|program|contract)",
        s,
    ):
        yield "duration", period(s)


def extract(pages):
    claims = []
    skipped = 0
    counts = Counter()
    for page, text in enumerate(pages, 1):
        for quote in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z])", text):
            quote = quote.strip()
            if not quote or quote.endswith("?"):
                continue
            if len(quote) > 600:
                skipped += 1
                continue
            for field, value in candidates(quote):
                if not value or counts[field] >= 12:
                    skipped += 1
                    continue
                counts[field] += 1
                context = DATES.sub("", quote.lower())
                if field == "cgpa":
                    context = re.sub(r"(?<=\d)\s*/\s*10\b", "", context)
                risky = bool(CAUTION.search(context))
                claims.append(dict(field=field, value=value, quote=quote, page=page, caution=risky))
    return claims, skipped


def assessment(field, refs):
    if len({c["doc"] for c in refs}) < 2:
        return "single"
    if any(c["caution"] or c["ocr"] for c in refs):
        return "context"
    if any(
        len({r["value"] for r in refs if r["doc"] == key}) > 1 for key in {r["doc"] for r in refs}
    ):
        return "context"
    values = {r["value"] for r in refs}
    if (
        field in {"stipend", "fee", "deposit"}
        and len({(v.split()[0], v.partition(" / ")[2]) for v in values}) > 1
    ):
        return "context"
    if (
        field == "deadline"
        and len({("·" in v, v.split()[-1] if v.split()[-1].isalpha() else "") for v in values}) > 1
    ):
        return "context"
    if (
        field in {"notice", "duration", "payment"}
        and len({v.split(" ", 1)[1].rstrip("s") for v in values}) > 1
    ):
        return "context"
    return "aligned" if len(values) == 1 else "different"


class EvidenceBook:
    def __init__(self, store, samples):
        self.store = store
        self.db = store.db
        self.cache = OrderedDict()
        self.samples = Path(samples)

    def invalidate(self, key):
        self.cache.pop(key, None)

    def compare(self, sample, ids):
        library = self.store.collection(sample)[0]
        if (
            not 2 <= len(ids) <= 8
            or len(ids) != len(set(ids))
            or not all(k in library for k in ids)
        ):
            raise ValueError("Choose two to eight different files from the same library.")
        sources, groups = [], []
        claims = {f: [] for f in FIELDS}
        for key in ids:
            name, pages = library[key]
            if key not in self.cache:
                self.cache[key] = extract(pages)
                if len(self.cache) > 32:
                    self.cache.popitem(last=False)
            self.cache.move_to_end(key)
            rows, skipped = self.cache[key]
            meta = self.store.ledger.metadata(key)
            if sample:
                path = self.samples / name
                meta["sha256"] = digest(path.read_bytes()) if path.is_file() else None
                meta["text_sha256"] = digest(canonical(pages))
            sources.append(
                dict(
                    id=key,
                    name=name,
                    pages=len(pages),
                    matches=len(rows),
                    skipped=skipped,
                    blank_pages=[n for n, p in enumerate(pages, 1) if not p.strip()],
                    **meta,
                )
            )
            for i, r in enumerate(rows):
                claims[r["field"]].append(
                    dict(
                        **r,
                        doc=key,
                        name=name,
                        ref=f"{key}-{i}",
                        ocr=r["page"] in meta["ocr_pages"],
                    )
                )
        scope = json.dumps(sorted(ids), separators=(",", ":"))
        for field, refs in claims.items():
            if not refs:
                continue
            status = assessment(field, refs)
            signature = field + "-" + digest(canonical(sorted(refs, key=lambda r: r["ref"])))
            row = self.db.execute(
                "SELECT ref,note,modified FROM choices WHERE scope=? AND field=?",
                (scope, signature),
            ).fetchone()
            groups.append(
                dict(
                    field=field,
                    label=FIELDS[field],
                    status=status,
                    description=STATUSES[status],
                    signature=signature,
                    refs=refs,
                    decision=dict(row) if row else None,
                )
            )
        return dict(
            sample=sample,
            sources=sources,
            groups=groups,
            counts=dict(Counter(g["status"] for g in groups)),
        )

    def alerts(self, sample, answer):
        """Surface disagreement next to the first result of an unscoped search."""
        library = self.store.collection(sample)[0]
        if not answer["accepted"] or len(library) < 2:
            return []
        hit = answer["hits"][0]
        if not any(value for _, value in candidates(hit["quote"])):
            return []
        keys = list(library)[-8:]
        if hit["doc"] not in keys:
            keys[0] = hit["doc"]
        result = self.compare(sample, keys)
        notices = []
        for group in result["groups"]:
            refs = group["refs"]
            if group["status"] not in {"different", "context"}:
                continue
            if not any(
                r["doc"] == hit["doc"]
                and r["page"] == hit["page"]
                and (hit["quote"] in r["quote"] or r["quote"] in hit["quote"])
                for r in refs
            ):
                continue
            ids = list(dict.fromkeys(r["doc"] for r in refs))
            values = list(dict.fromkeys(r["value"] for r in refs))
            notices.append(
                dict(
                    ids=ids,
                    field=group["field"],
                    label=group["label"],
                    status=group["description"],
                    values=values,
                    checked=len(keys),
                    total=len(library),
                )
            )
        return notices

    def save(self, sample, ids, signature, ref, note):
        result = self.compare(sample, ids)
        item = next((g for g in result["groups"] if g["signature"] == signature), None)
        if not item or (ref and ref not in [r["ref"] for r in item["refs"]]):
            raise ValueError("The evidence changed. Refresh and review this field again.")
        scope = json.dumps(sorted(ids), separators=(",", ":"))
        note = note.strip()
        if len(note) > 1000:
            raise ValueError("Keep notes within 1,000 characters.")
        with self.db:
            if ref or note:
                self.db.execute(
                    "INSERT OR REPLACE INTO choices VALUES(?,?,?,?,?)",
                    (scope, signature, ref, note, now()),
                )
            else:
                self.db.execute("DELETE FROM choices WHERE scope=? AND field=?", (scope, signature))
            self.store.ledger.log("Review updated · " + item["label"], ids, [signature, ref, note])
        return self.compare(sample, ids)
