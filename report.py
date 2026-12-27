"""Portable, print-friendly reports with no scripts or remote assets."""

from html import escape

CSS = """
*{box-sizing:border-box}
body{margin:auto;padding:35px 34px 28px;max-width:920px;color:#14253e;font:15px/1.54 'Segoe UI',Arial,sans-serif}
header,.row,article>div:first-child{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header{border-bottom:2px solid #254fb6;padding-bottom:12px;color:#254fb6;font-weight:700;letter-spacing:-.55px;font-size:20px}
small,.note,footer,span.status{font-size:12px;color:#566780;font-weight:400;letter-spacing:0}
header small{font-weight:600;letter-spacing:1.2px;font-size:11px}
h1{margin:24px 0 6px;font-size:34px;letter-spacing:-1.3px;line-height:1.2}
p{margin:4px 0;overflow-wrap:anywhere}
.stats{margin:14px 0 18px;color:#40526c}
.stats b{color:#162945}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.cols>*{min-width:0;overflow-wrap:anywhere}
.names{background:#eff4fc;padding:13px 14px;border-radius:6px;margin-bottom:6px}
.names strong{display:block;font-size:14px}
.names small,.eyebrow{font-size:10px;text-transform:uppercase;letter-spacing:1.15px;font-weight:700}
article{padding:14px 14px 13px;border-bottom:1px solid #d7dfe9;break-inside:avoid}
article b{font-size:15px}
.tag{font-size:10px;text-transform:uppercase;font-weight:700;letter-spacing:.6px;padding:3px 6px;border-radius:4px;margin-left:8px;vertical-align:2px;background:#e7eeff;color:#1e4eae}
.added,ins{background:#cff7e5;color:#07593d}
.removed,del{background:#ffe1dd;color:#8b251f}
del,ins{font-weight:600;border-radius:3px;text-decoration:none}
small{display:inline-block;font-variant-numeric:tabular-nums;margin-top:3px}
.note{border-left:2px solid #9fbbf9;margin-top:8px;padding-left:10px;white-space:pre-wrap}
footer{margin-top:22px}
.warn{color:#8d440a;background:#fff3ce;padding:12px;margin:12px 0}
@media screen and (max-width:580px){
body{padding:22px 14px}h1{font-size:27px}.cols{grid-template-columns:1fr;gap:10px}
article,.names{padding:12px 7px}.stats{font-size:14px}header small{font-size:9px}}
@page{size:A4;margin:14mm 13mm}
@media print{
 *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
 body{padding:0;font-size:11.25pt;line-height:1.5}
 h1{font-size:23pt;margin:15px 0 0}article{padding:15px 11px}
 .names{padding:9px 11px}.stats{margin:9px 0 13px}footer{margin-top:19px;font-size:10pt} article small{font-size:10pt} article b{font-size:16px}
}
"""


def column(ref, earlier):
    name = "Original" if earlier else "Revised"
    if not ref:
        return f"<div><small>{name} · No paired text</small></div>"
    tag = "del" if earlier else "ins"
    parts = [f"<{tag}>{escape(t)}</{tag}>" if changed else escape(t) for t, changed in ref["parts"]]
    return f'<div><small>{name} · p. {ref["page"]}</small><p>{"".join(parts)}</p></div>'


def export_html(data):
    def source(role, doc):
        return f'<div><small>{role}</small><strong>{escape(doc["name"])}</strong></div>'

    a, b = data["sources"]
    rows, counts = data["items"], data["counts"]
    done = sum(c["done"] for c in rows)
    label = "FICTIONAL EXAMPLE" if data["sample"] else "LOCAL REVIEW"
    out = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>ClauseTrace AI | Revision report</title><style>{CSS}</style></head>
<body><header>ClauseTrace AI<small>{label}</small></header>
<h1>Revision report</h1>
<p class="stats"><b>{counts['edited']}</b> edited &nbsp; · &nbsp; <b>{counts['added']}</b> added &nbsp; · &nbsp; <b>{counts['removed']}</b> removed &nbsp; · &nbsp; <b>{done} of {len(rows)}</b> reviewed</p>
<div class="cols names">{source("Original",a)}{source("Revised",b)}</div>"""]
    for doc in (a, b):
        if doc["blanks"]:
            out.append(
                '<p class="warn">No readable text in '
                + escape(doc["name"])
                + " on pages "
                + ", ".join(map(str, doc["blanks"]))
                + ". Check these pages manually.</p>"
            )
    if not rows:
        out.append("<p>No changes found in the extracted text.</p>")
    for i, c in enumerate(rows, 1):
        kind = c["kind"]
        status = "Reviewed" if c["done"] else "Pending"
        note = '<p class="note">' + escape(c["note"]) + "</p>" if c["note"] else ""
        out.append(
            f"""<article><div><b>{i:02d} &nbsp; {escape(c['topic'])}<span class="tag {kind}">{kind}</span></b>
<span class="status">{status}</span></div>
<div class="cols">{column(c['before'],True)}{column(c['after'],False)}</div>{note}</article>"""
        )
    out.append(
        f"""<footer>{data['unchanged']} matching text segments omitted. This report compares extracted text.
    Layout, images and moved text may not appear. Check the original pages before acting on a change.
    The comparison order was selected in ClauseTrace.</footer></body></html>"""
    )
    return "".join(out)
