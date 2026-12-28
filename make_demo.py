"""Generate the standalone example from the actual bundled PDF excerpts."""

from html import escape
from pathlib import Path

from engine import ROOT, Store
from evidence import EvidenceBook


def demo():
    store = Store(":memory:")
    try:
        keys = ["early", "late", "faq"]
        result = EvidenceBook(store, ROOT / "samples").compare(True, keys)
        groups = result["groups"]
        names = ["Original notice", "Revised notice", "Placement FAQ"]
        choices, cards = [], []
        labels = ["Deadline", "Minimum CGPA", "Stipend", "Duration"]
        for i, group in enumerate(groups):
            choices.append(
                f'<a href="#item-{i}" data-tab="{i}" aria-current="{"true" if i==0 else "false"}">{labels[i]}</a>'
            )
            quotes = []
            for r in group["refs"]:
                pos = keys.index(r["doc"])
                page = store.by_doc(r["doc"])[0][1][r["page"] - 1]
                quote = escape(r["quote"])
                assert r["quote"] in page
                highlighted = escape(page).replace(quote, f"<mark>{quote}</mark>", 1)
                quotes.append(
                    f"""<article>
                <div class="doc"><b>{chr(65+pos)}</b> {names[pos]} <small>p. {r["page"]}</small></div>
                <strong>{escape(r["value"])}</strong>
                <p>{quote}</p>
                <details><summary>Read source page</summary>
                <div class="copy"><b>{escape(r["name"])}</b><br><br>{highlighted}</div></details></article>"""
                )
            cards.append(
                f"""<section data-panel class="panel" id="item-{i}"><div class="line"><h2>{group["label"]}</h2><span class="{group["status"]}">{group["description"]}</span></div>
              <div class="docs">{"".join(quotes)}</div></section>"""
            )
        data = (ROOT / "web" / "example.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "portable.js").read_text(encoding="utf-8")
        if "</script" in script.lower():
            raise ValueError("Escape closing script tags in the portable client.")
        data = data.replace("/*__PORTABLE__*/", script)
        return data.replace("<!--FIELDS-->", "".join(choices)).replace(
            "<!--PANELS-->", "".join(cards)
        )
    finally:
        store.db.close()


if __name__ == "__main__":
    output = ROOT / "docs" / "index.html"
    output.write_text(demo(), encoding="utf-8")
    print(output)
