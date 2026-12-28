"""Match a small set of explicit English permissions. Retain the exact source sentence."""

import re

# Full clauses only. A failed parse is a coverage gap, never an implied permission.
TOPICS = {
    "remote": ("Remote work", r"remote work|working (?:remotely|from home)|work from home",
               r"work (?:remotely|from home)"),
    "outside": ("Outside employment", r"outside employment|secondary employment|a second job",
                r"(?:take|hold) a second job"),
    "ai_use": ("AI tool use", r"(?:use of |using )?(?:generative )?ai tools?",
               r"use (?:generative )?ai tools?"),
    "recording": ("Meeting recording", r"recording meetings|meeting recordings?",
                  r"record meetings"),
}
SUBJECT = r"(?:employees|staff|contractors|interns|students|applicants|participants)"
MODAL = r"must not|may not|cannot|can not|must|may|can|are (?:not )?(?:permitted|allowed) to"
STATE = r"not (?:permitted|allowed|required)|allowed|permitted|prohibited|forbidden|required|mandatory|optional"
MEANINGS = {
    "Allowed": {"may", "can", "allowed", "permitted", "are allowed to", "are permitted to"},
    "Required": {"must", "mandatory", "required"},
    "Optional": {"optional", "not required"},
    "Prohibited": {"must not", "may not", "cannot", "can not", "are not allowed to",
                   "are not permitted to", "not allowed", "not permitted", "prohibited", "forbidden"},
}
CONDITION = r"(?P<condition>,? (?:only |if |unless |except |when |with |without |subject to |after |before ).+)?"
RULES = {
    key: (re.compile(rf"\b(?:{noun}|{action})\b"),
          re.compile(rf"(?:(?P<actor>{SUBJECT}) (?P<modal>{MODAL}) (?:{action})|"
                     rf"(?:{noun})(?: (?:is|are)|:)? (?P<state>{STATE}))"
                     rf"(?: for (?P<group>{SUBJECT}))?{CONDITION}"))
    for key, (_, noun, action) in TOPICS.items()
}


def permissions(sentence):
    text = " ".join(sentence.casefold().rstrip(".!").split())
    for field, (topic, rule) in RULES.items():
        if not topic.search(text):
            continue
        match = rule.fullmatch(text)
        if not match or (match["actor"] and match["group"]):
            if re.search(r"\b(?:allowed|may|must|permitted|prohibited|forbidden|can|cannot|required|mandatory|optional)\b", text):
                yield field, None
            continue
        modal = match["modal"] or match["state"]
        meaning = next(label for label, words in MEANINGS.items() if modal in words)
        yield field, meaning


def scope(field, quote):
    match = RULES[field][1].fullmatch(" ".join(quote.casefold().rstrip(".!").split()))
    return (match["actor"] or match["group"] or "", bool(match["condition"])) if match else ("", True)


def policy_reasons(field, refs):
    scopes = [scope(field, ref["quote"]) for ref in refs]
    reasons = []
    if len({who for who, _ in scopes}) > 1:
        reasons.append("The named groups differ or one clause omits its audience.")
    if field == "ai_use" and len({"generative" in r["quote"].casefold() for r in refs}) > 1:
        reasons.append("One rule names generative AI specifically. Check the technologies covered.")
    if any(condition for _, condition in scopes):
        reasons.append("A permission has a condition or exception. Check its scope.")
    values = {r["value"] for r in refs}
    if len(values) > 1 and not (("Prohibited" in values and values & {"Allowed", "Required"})
                                or {"Required", "Optional"} <= values):
        reasons.append("These terms may coexist. Check whether the obligation changed.")
    return reasons
