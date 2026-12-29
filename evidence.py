"""Conservative, page-grounded extraction for comparable English notices and policies."""

from collections import Counter, OrderedDict
from datetime import date
from decimal import Decimal
import json
import re
from pathlib import Path

from ledger import now
from obligations import TOPICS, permissions, policy_reasons
from verify_report import canonical, digest

ENGINE_VERSION = "5.0.1"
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
    "probation": "Probation period",
    "retention": "Data retention",
    "refund": "Refund window",
    "salary": "Salary",
    **{key: topic[0] for key, topic in TOPICS.items()},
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
MONEY_FIELDS = {"stipend", "fee", "deposit", "salary"}
PAY_RATES = {
    "month": r"\bmonthly\b|(?:\b(?:per|a)\s+|/\s*)(?:month|mo)\b",
    "year": r"\b(?:annually|annual|yearly)\b|(?:\b(?:per|a|an)\s+|/\s*)(?:year|yr|annum)\b",
    "week": r"\bweekly\b|(?:\b(?:per|a)\s+|/\s*)(?:week|wk)\b",
    "day": r"\bdaily\b|(?:\b(?:per|a)\s+|/\s*)day\b",
    "hour": r"\bhourly\b|(?:\b(?:per|an)\s+|/\s*)(?:hour|hr)\b",
    "semester": r"(?:\b(?:per|a)\s+|/\s*)(?:semester|sem)\b",
}
EXTRAS = re.compile(r"[+%]|\b(?:plus|tax(?:es)?|gst|vat|excluding|including|extra|additional|surcharge)\b")
AMBIGUOUS_NUMBER = re.compile(r"\d,\d|(?<!\d)[.,]\d|[-−–]\s*\d")
ONES = "one two three four five six seven eight nine".split()
TEENS = "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
WORDS = {word: n for n, word in enumerate(ONES + TEENS, 1)}
WORDS.update({word: n * 10 for n, word in enumerate(TENS, 2)})
NUMBER = re.compile(r"\b(?:" + "|".join(WORDS) + r"|zero|hundred|thousand|half|quarter|million)\b|\d")
PERIOD = re.compile(
    r"(?<![\w.,/])(\d{1,4}|(?:" + "|".join(TENS) + r")[ \-‑‐]+(?:"
    + "|".join(ONES) + r")|" + "|".join(WORDS) + r")"
    r"(?:\s*|[‑‐-])((?:(?:business|working|calendar)[ -])?days?|weeks?|months?|years?)\b"
)
PERIOD_FIELDS = {"notice", "duration", "payment", "probation", "retention", "refund"}
CAUTION = re.compile(
    r"\b(?:no|not|except|unless|either|before|after|maximum|instead|up to|less than|more than|above|below|between|waived|optional|approximately|estimated|tentative|old|previous|if|subject to|excluding|may vary|roughly|at most|at least|or more|or less|per hour|hourly)\b|\d\s*[-–/]\s*\d(?!\d*-)"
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
        tail = s[c.end():]
        if zone:
            result += " " + zone[1].upper()
            tail = tail[zone.end():]
        # Don't silently drop a timezone abbreviation, offset or seconds.
        if re.match(r"\s*(?:[+\-−:]|\(?[a-z]{2,5}\b)", tail) and not re.match(
            r"\s*(?:on|via|using|for|through|by|in the|at the)\b", tail
        ):
            return
    elif re.search(r"\b(?:noon|midnight|at\s+\d|[ap]\.m\.?)\b", s):
        return
    return result


def money(s):
    if re.search(r"\d\s*(?:-|–|to)\s*\d", s):
        return
    matches = list(MONEY.finditer(s))
    if len(matches) != 1 or re.search(r"\b(?:lakh|lakhs|crore|million|thousand|billion)\b", s):
        return
    match = matches[0]
    if re.search(r"[-−–]\s*$", s[:match.start()]):
        return
    # Keep explicit percentage conditions for review, but never silently drop a second amount.
    rest = s[:match.start()] + " " + s[match.end():]
    if re.search(r"\d", re.sub(r"\d+(?:\.\d+)?\s*%", "", rest)):
        return
    cur, amount = match.groups()
    amount = amount.rstrip(",")
    if not re.fullmatch(
        r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?", amount
    ):
        return
    value = Decimal(amount.replace(",", ""))
    period = ""
    for term, pattern in PAY_RATES.items():
        if re.search(pattern, s):
            if period:
                return
            period = " / " + term
    return CURRENCY[cur.rstrip(".")] + " " + f"{value:,.2f}".removesuffix(".00") + period


def period(s):
    match = PERIOD.search(s)
    if not match:
        return
    # Reject dangling quantities, ranges and unsupported compounds rather
    # than interpreting the tail of "one hundred and five" as 5.
    before, after = s[:match.start()], s[match.end():]
    if NUMBER.search(before + " " + after) or re.search(r"(?:[-+−–—/]|point)\s*$", before):
        return
    words, unit = match.groups()
    if words.isdigit():
        number = int(words)
    else:
        number = sum(WORDS[w] for w in re.split(r"[ \-‑‐]+", words))
    if not number:
        return
    unit = unit.replace("-", " ").rstrip("s")
    return f"{number} {unit}" + ("s" if number != 1 else "")


def candidates(sentence):
    """Match explicit labels only. Never extrapolate missing currency, date or units."""
    s = sentence.lower()
    yield from permissions(sentence)
    if re.search(
        r"\b(?:apply by|applications? (?:deadline|close|due|must be submitted)|last date to apply|deadline (?:for applications|to apply)|closing date for applications)\b",
        s,
    ):
        yield "deadline", deadline(s)
    if "cgpa" in s and re.search(r"\b(?:minimum|min|at least|required|eligibility)\b|>=", s):
        s_grade = re.sub(r"(?<=\d)\s*(?:/|out of)\s*10\b(?![.,]\d)", "", s)
        values = re.findall(r"\d+(?:\.\d+)?", s_grade)
        if (len(values) == 1 and "%" not in s_grade and not AMBIGUOUS_NUMBER.search(s_grade)
                and re.fullmatch(r"\d{1,2}(?:\.\d{1,6})?", values[0]) and Decimal(values[0]) <= 10):
            value = format(Decimal(values[0]).normalize(), "f")
            yield "cgpa", value if "." in value else value + ".0"
        else:
            yield "cgpa", None
    if "attendance" in s and re.search(r"\b(?:minimum|min|required|at least)\b", s):
        values = re.findall(r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s*%", s)
        if len(values) == 1 and not AMBIGUOUS_NUMBER.search(s) and Decimal(values[0]) <= 100:
            yield "attendance", format(Decimal(values[0]).normalize(), "f") + "%"
        else:
            yield "attendance", None
    amounts = [
        k
        for k, label in (
            ("salary", "salary"),
            ("stipend", "stipend"),
            ("fee", "application fee"),
            ("deposit", "security deposit"),
        )
        if re.search(r"\b" + label + r"\b", s)
    ]
    for field in amounts:
        yield field, money(s) if len(amounts) == 1 else None
    # Multiple period labels cannot safely share one number.
    matched = []
    if re.search(r"\bprobation(?:ary)? period\b", s):
        matched.append("probation")
    if re.search(r"\b(?:data retention(?: period)?|retain(?:s)? (?:your |personal )?data for)\b", s):
        matched.append("retention")
    if re.search(r"\brefund (?:period|window)\b", s):
        matched.append("refund")
    if "notice period" in s or re.search(r"\bdays?['’] notice\b", s):
        matched.append("notice")
    if re.search(r"\b(?:payment (?:terms?|is due|due|within)|payable within|net payment)\b", s):
        matched.append("payment")
    if re.search(
        r"(?:internship|programme|program|course|training|contract)(?:\s+(?:will|shall|is))?\s*"
        r"(?:runs? for|lasts?|duration|length|for|is for)|duration of (?:the )?(?:internship|course|program|contract)",
        s,
    ):
        matched.append("duration")
    for field in matched:
        yield field, period(s) if len(matched) == 1 else None


def extract(pages, omitted=None):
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
                    if omitted is not None:
                        omitted[field] += 1
                    skipped += 1
                    continue
                counts[field] += 1
                context = DATES.sub("", quote.lower())
                if field == "cgpa":
                    context = re.sub(r"(?<=\d)\s*/\s*10\b", "", context)
                if field in ("cgpa", "attendance"):
                    context = context.replace("at least", "")
                risky = field not in TOPICS and bool(CAUTION.search(context))
                if field in MONEY_FIELDS:
                    rate = value.partition(" / ")[2]
                    remainder = re.sub(PAY_RATES[rate], "", context) if rate else context
                    risky |= bool(EXTRAS.search(context) or re.search(r"\bper\b|/\s*[a-z]", remainder))
                elif field == "attendance":
                    risky |= len(re.findall(r"\d+(?:\.\d+)?", context)) > 1
                elif field in PERIOD_FIELDS:
                    risky |= bool(re.search(r"\b(?:from|starting|following|upon)\b", context))
                claims.append(dict(field=field, value=value, quote=quote, page=page, caution=risky))
    return claims, skipped


def assess(field, refs, incomplete=False):
    """Separate observed differences from cases that require interpretation."""
    reasons = []
    by_source = {}
    for r in refs:
        by_source.setdefault(r["doc"], set()).add(r["value"])
    if incomplete:
        reasons.append("At least one labelled value was unclear or exceeded the excerpt limit.")
    if any(r["ocr"] for r in refs):
        reasons.append("A scan supplied a value. Check its digits against the image.")
    if any(r["caution"] for r in refs):
        reasons.append("The wording includes a condition, limit or exception.")
    if any(len(values) > 1 for values in by_source.values()):
        reasons.append("One document gives multiple values for this field.")
    values = {r["value"] for r in refs}
    if field in TOPICS:
        reasons.extend(policy_reasons(field, refs))
    if field == "salary":
        basis = {tuple(re.findall(r"\b(?:base|net|gross|basic|fixed|starting|take.home)\b", r["quote"].casefold()))
                 for r in refs}
        if len(basis) > 1 or any(" / " not in v for v in values):
            reasons.append("Salary bases differ or a pay period is missing.")
    if field in MONEY_FIELDS:
        if len({v.split()[0] for v in values}) > 1:
            reasons.append("Currencies differ or use different symbols.")
        if len({v.partition(" / ")[2] for v in values}) > 1:
            reasons.append("Payment frequencies differ or are missing.")
    if field == "deadline":
        if len({"·" in v for v in values}) > 1:
            reasons.append("Some deadlines omit the time of day.")
        elif len({v.split()[-1] if v.split()[-1].isalpha() else "" for v in values}) > 1:
            reasons.append("Time zones differ or are missing.")
    if field in PERIOD_FIELDS and len({v.partition(" ")[2].rstrip("s") for v in values}) > 1:
        reasons.append("Time units or day types differ. No conversion was assumed.")
    if len(by_source) < 2:
        return "single", ["Only one source supplies a usable value.", *reasons]
    if reasons:
        return "context", reasons
    if len(values) == 1:
        return "aligned", ["The extracted values agree across the cited sources."]
    if field in TOPICS:
        return "different", ["The quoted rules appear to conflict for the same audience. Confirm dates and scope."]
    return "different", ["The cited sources give different values on the same basis."]


def assessment(field, refs):
    return assess(field, refs)[0]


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
                omitted = Counter()
                self.cache[key] = (*extract(pages, omitted), dict(omitted))
                if len(self.cache) > 32:
                    self.cache.popitem(last=False)
            self.cache.move_to_end(key)
            rows, skipped, omitted = self.cache[key]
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
                    skipped_fields=omitted,
                    manual_sections=name.lower().endswith(".docx"),
                    text_consistent=(
                        digest(canonical(pages)) == meta["text_sha256"]
                        if meta["text_sha256"] else None
                    ),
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
            seen = {r["doc"] for r in refs}
            missing = [key for key in ids if key not in seen]
            incomplete = any(field in src["skipped_fields"] for src in sources)
            status, reasons = assess(field, refs, incomplete)
            if missing:
                reasons.append(f"No usable value in {len(missing)} selected source(s).")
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
                    reasons=reasons,
                    missing_sources=missing,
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
            engine_version=ENGINE_VERSION,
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
