"""Standalone print report. Escape user text and keep all fonts and styles local."""

from html import escape

CSS = """
@page {size:A4;margin:16mm 15mm}
*{box-sizing:border-box}
body{font:14px/1.5 "Segoe UI",Arial,sans-serif;background:white;color:#172c37;padding:0;margin:auto;max-width:850px;-webkit-print-color-adjust:exact;print-color-adjust:exact}
header,footer,h3,.row{display:flex;gap:12px;justify-content:space-between;align-items:center}
header{border-bottom:1.5px solid #183743;padding:0 0 13px;margin-bottom:25px;font-size:13px}
header strong{font-size:18px;letter-spacing:-.6px}
header span,b.tag{color:#09685f}
h1,h2,h3,p{margin:0}
h1{font-size:36px;letter-spacing:-1.7px;line-height:1.25;margin:3px 0 8px}
h2{margin:25px 0 7px;font-size:16px}
h3{font-size:14px;line-height:1.3;margin:0 0 6px}
p,small,footer{color:#526773}
.ey,footer{font-size:10px;text-transform:uppercase;letter-spacing:1.5px;font-weight:700}
.ey{color:#086f69}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);border:1px solid #dce5e7;background:#f4f9f8;padding:14px 0;border-radius:8px;margin-top:20px}
.tiles div{padding-left:16px;border-right:1px solid #d1e0df;color:#47616a;font-size:12px}
.tiles div:last-child{border:none}
.tiles strong{display:block;font-size:26px;line-height:1.2;color:#123a41}
.list,article,.key{padding:11px 0;border-top:1px solid #dae2e4;break-inside:avoid}
.list{display:flex;gap:12px}
.list b{font-size:13px}
.symbol{color:#166862;background:#ebf6f4;border-radius:4px;display:inline-grid;place-items:center;min-width:23px;height:23px;font-size:12px}
.tag{font-size:11px;display:inline-block;padding:4px 8px;background:#e6f5ef;color:#046751;border-radius:5px;letter-spacing:0;font-weight:600}
.tag.different,.tag.context{background:#fff0db;color:#914910}
.tag.single{background:#edf1f4;color:#45606a}
.notice{font-size:12px;background:#f4f7f9;padding:12px;border-left:3px solid #49727a;margin-top:20px}
.note{font-size:12px;color:#0c5657;margin-top:6px;white-space:pre-wrap}
code,.key{font:10px/1.45 monospace;color:#50656b;overflow-wrap:anywhere}
p,div,b,span{overflow-wrap:anywhere}
footer{border-top:1px solid #b3c5c8;padding:12px 0;margin-top:19px}
.lines{display:grid;grid-template-columns:54px minmax(0,1fr);gap:4px 12px;font-size:12px}
.lines strong{color:#08675d;font-size:11px}
.detail{break-before:page}
@media screen{body{padding:30px 20px}.detail{margin-top:48px}}
@media(max-width:550px){.tiles{grid-template-columns:1fr 1fr;gap:10px}h1{font-size:29px}}
"""


def render_report(data):
    src, groups = data["sources"], data["groups"]
    letters = {d["id"]: chr(65 + i) for i, d in enumerate(src)}
    label = "Fictional sample" if data["sample"] else "Personal library"
    stamp = escape(data["created"].replace("T", " ").replace("+00:00", " UTC"))
    header = f"<header><strong>ClauseTrace <span>AI</span></strong><span>{label} &nbsp; / &nbsp; {stamp}</span></header>"
    rows, details, docs, hashes = [], [], [], []
    for d in src:
        letter = letters[d["id"]]
        flags = []
        if d.get("manual_sections"):
            flags.append("Word sections count manual page breaks, not printed pages.")
        if d["ocr_pages"]:
            flags.append(
                "OCR used on " + str(len(d["ocr_pages"])) + " page(s). Check the original."
            )
        if d["blank_pages"]:
            flags.append(f'{len(d["blank_pages"])} blank or unreadable page(s).')
        if d["skipped"]:
            flags.append(f'{d["skipped"]} long, uncertain or excess segments skipped.')
        docs.append(
            f'<div class="list"><b class="symbol">{letter}</b><div><b>{escape(d["name"])}</b> &nbsp; <small>{d["pages"]} page{"s" if d["pages"]!=1 else ""} · {d["matches"]} excerpts</small><p>{" ".join(flags)}</p></div></div>'
        )
        value = d["sha256"] or d["text_sha256"]
        kind = "file" if d["sha256"] else "text"
        hashes.append(f"<div>{letter} {kind} &nbsp; {escape(value)}</div>")
    for group in groups:
        refs = group["refs"]
        decision = group["decision"] or {}
        picked = next((r for r in refs if r["ref"] == decision.get("ref")), None)
        values = {}
        quotes = []
        for r in refs:
            key = letters[r["doc"]]
            values.setdefault(r["value"], [])
            if key not in values[r["value"]]:
                values[r["value"]].append(key)
            scan = " · OCR" if r["ocr"] else ""
            quotes.append(
                f'<strong>{key} · p. {r["page"]}</strong><span>{escape(r["quote"])}{scan}</span>'
            )
        items = [f'<b>{", ".join(k)}</b> &nbsp; {escape(v)}' for v, k in values.items()]
        title = f'<h3>{escape(group["label"])} <span class="tag {group["status"]}">{group["description"]}</span></h3>'
        note = ""
        if decision:
            caption = (
                f'Chosen source {letters[picked["doc"]]} · {escape(picked["value"])}'
                if picked
                else "Review pending"
            )
            note = f'<div class="note"><b>{caption}</b> &nbsp; {escape(decision["note"])}</div>'
        reasons = escape(" ".join(group.get("reasons", [])))
        rows.append(
            f'<article>{title}<p>{" &nbsp; &nbsp; | &nbsp; &nbsp; ".join(items)}</p>'
            f'<small>{reasons}</small>{note}</article>'
        )
        details.append(
            f'<article><h3>{escape(group["label"])}</h3><div class="lines">{"".join(quotes)}</div></article>'
        )
    counts = data["counts"]
    numbers = [
        (len(src), "Documents"),
        (len(groups), "Fields found"),
        (counts.get("different", 0), "Differences"),
        (counts.get("aligned", 0), "Matches"),
    ]
    tiles = "".join(f"<div><strong>{n}</strong>{caption}</div>" for n, caption in numbers)
    alert = (
        "" if data["activity"]["valid"] else "<b>Activity log failed its consistency check.</b> "
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>ClauseTrace AI · Evidence report</title><style>{CSS}</style></head><body>{header}
    <div class="ey">Document review</div><h1>Evidence report</h1>
    <p>Compare the reported values, then check each excerpt against the original.</p>
    <div class="tiles">{tiles}</div>
    <h2>Sources</h2>{"".join(docs)}
    <h2>Findings</h2>{"".join(rows) or "<p>No supported fields found. Read the original documents.</p>"}
    <p class="notice">{alert}A difference may reflect a revision, a different audience or an extraction error.
    Check which source applies before acting. This review covers selected English fields and cannot establish authenticity.</p>
    <footer><span>ClauseTrace AI</span><span>Review summary</span></footer>
    <div class="detail">{header}<div class="ey">Page references</div><h1>Source excerpts</h1>
    <p>Letters refer to the documents listed in the review summary.</p><br>
    {"".join(details)}
    <h2>File and signing key fingerprints</h2>
    <div class="key">{"".join(hashes)}<div>Key &nbsp; &nbsp; {escape(data["fingerprint"])}</div></div>
    <p class="notice">Each SHA-256 fingerprint identifies specific bytes. Verify the separate signed JSON export to check the evidence data. This printable copy is unsigned.</p>
    <footer><span>ClauseTrace AI</span><span>Evidence and provenance</span></footer></div></body></html>"""
