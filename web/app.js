"use strict";

const icons = {
  research: "M3 4h18v13H9l-5 4V4M7 8h10M7 12h6",
  inspect: "M3 8V3h5M16 3h5v5M21 16v5h-5M8 21H3v-5M7 12a5 5 0 1 1 10 0a5 5 0 1 1-10 0M16 16l3 3",
  evidence: "M2 3h6v5H2zM2 16h6v5H2zM16 9h6v6h-6zM8 5.5C14 5.5 10 12 16 12M8 18.5C14 18.5 10 12 16 12",
  audit: "M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM8 12l3 3 5-6",
  adjust: "M3 7h4m4 0h10M3 17h11m4 0h3M7 5h4v4H7zM14 15h4v4h-4z",
  revisions: "M6 4h12a2 2 0 0 1 2 2v14H4V6a2 2 0 0 1 2-2M8 2v4M16 2v4M8 10h4M8 15h8M14 13v4",
  link: "M8 16 19 5m-9 0h9v9",
  swap: "M3 7h17l-4-4M21 17H4l4 4",
  note: "M4 4h16v12H10l-6 4zM8 8h8M8 12h5",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  circle: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0",
  check: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M8 12l3 3 5-6",
  ask: "M20 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0M18 16l5 6M9 10h6M12 7v6",
  docs: "M5 3h10l5 5v13H5zM14 3v6h6M9 13h7M9 17h5",
  compare: "M3 5h7v14H3zM14 5h7v14h-7z",
  lab: "M3 3v18h18M8 16v-5M13 16V5M18 16V9",
  plus: "M12 5v14M5 12h14",
  arrow: "M4 12h16m-7-7 7 7-7 7",
  menu: "M3 6h18M3 12h18M3 18h18",
  time: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
  close: "M5 5l14 14M5 19 19 5",
  remove: "M5 7h14l-1 14H6zM3 7h18M9 7V3h6v4M10 11v6M14 11v6",
  up: "M3 10h4v11H3zM7 10l5-8c4 0 2 5 2 7h5q3 0 2 4l-2 7H7",
  down: "M3 14h4V3H3zM7 14l5 8c4 0 2-5 2-7h5q3 0 2-4l-2-7H7",
  book: "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
};
const icon = (k) =>
  `<svg class="ic" aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[k]}"/></svg>`;
const $ = (id) => document.getElementById(id);
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
let state,
  view = "evidence",
  demo = true,
  scope = "",
  current = "",
  hits = [],
  timer,
  seq = 0,
  answer = null,
  selected = [];
const labels = {
  evidence: "Evidence map",
  research: "Research",
  inspect: "Inspect files",
  revisions: "Review changes",
  ask: "Ask library",
  compare: "Compare answers",
  docs: "Documents",
  audit: "File integrity",
  lab: "ML lab",
};
const docs = () => state.docs.filter((x) => x.sample === demo);
const options = (id) =>
  docs()
    .map((d) => `<option value="${d.id}" ${d.id === id ? "selected" : ""}>${esc(d.name)}</option>`)
    .join("");
const intro = (title, sub) => `<div class="headline"><h1>${title}</h1><p>${sub}</p></div>`;
function toast(s, wait = 4000) {
  clearTimeout(timer);
  $("toast").textContent = s;
  if (wait) timer = setTimeout(() => ($("toast").textContent = ""), wait);
}
async function api(path, data = null, method = "GET") {
  const opts = { method, headers: { "X-Local-Token": "__LOCAL_TOKEN__" } };
  if (data !== null) {
    opts.method = "POST";
    opts.body = data instanceof File ? data : JSON.stringify(data);
    if (!(data instanceof File)) opts.headers["Content-Type"] = "application/json";
  }
  const r = await fetch("/api/" + path, opts);
  const j = await r.json().catch(() => ({}));
  if (!r.ok)
    throw Error(
      typeof j.detail === "string"
        ? j.detail
        : "Unable to complete that request. Check the input and try again.",
    );
  return j;
}
function fail(e) {
  toast(e.message || String(e), 6500);
}
window.addEventListener("unhandledrejection", (e) => fail(e.reason));
function menu(open) {
  $("side").classList.toggle("open", open);
  $("veil").hidden = !open;
}
$("menu").innerHTML = icon("menu");
$("menu").onclick = () => menu(true);
$("veil").onclick = () => menu(false);
$("upload").innerHTML = icon("plus") + "Add documents";
$("upload").onclick = () => $("files").click();
$("space").onchange = () => {
  demo = $("space").value === "demo";
  go(view);
};
$("clear").onclick = async () => {
  if (confirm("Clear recent searches from both libraries?")) {
    await api("history", null, "DELETE");
    await refresh();
  }
};
$("files").onchange = async (e) => {
  const files = [...e.target.files];
  e.target.value = "";
  if (!files.length) return;
  const errors = [];
  let n = 0;
  const ids = new Set();
  $("upload").disabled = true;
  try {
    for (const f of files) {
      toast("Reading " + f.name + "…", 0);
      try {
        if (f.size > 12582912) throw Error("Larger than 12 MB.");
        const result = await api("upload?name=" + encodeURIComponent(f.name), f);
        ids.add(result.id);
        n = ids.size;
      } catch (e) {
        errors.push(f.name + " — " + e.message);
      }
    }
    await refresh();
    if (n) {
      demo = false;
      go(n > 2 ? "evidence" : n === 2 ? "revisions" : "docs", Array.from(ids).slice(-8));
    }
    toast(
      (n ? n + (n === 1 ? " file" : " files") + " available in My documents. " : "") + errors.join(" "),
      errors.length ? 9000 : 3200,
    );
  } finally {
    $("upload").disabled = false;
  }
};
function navigation() {
  $("space").value = demo ? "demo" : "mine";
  $("location").textContent = labels[view];
  $("nav").innerHTML = Object.entries(labels)
    .map(
      ([k, name]) =>
        `<button data-go="${k}" class="${k === view ? "on" : ""}">${icon(k)}${name}${k === "docs" ? '<span class="n">' + docs().length + "</span>" : ""}</button>`,
    )
    .join("");
  let list = state.history.filter((x) => !!x.sample === demo).slice(0, 6);
  $("clear").hidden = !state.history.length;
  $("recent").innerHTML =
    list
      .map(
        (x) =>
          `<button data-recent="${x.id}" title="${esc(x.question)}">${icon("time")}<span class="ell">${esc(x.question)}</span></button>`,
      )
      .join("") || '<p class="small" style="padding:3px 8px">Your questions will appear here.</p>';
}
async function refresh() {
  state = await api("state");
  navigation();
}
function go(where, preferred = [], field = "") {
  view = where;
  answer = null;
  current = "";
  scope = "";
  hits = [];
  selected = [];
  seq++;
  changes = null;
  reviewError = "";
  if (preferred.length === 2) pair = preferred;
  menu(false);
  if (view === "evidence" || view === "audit") openTrace(preferred, field);
  else render();
  if (view === "revisions") initReview();
  window.scrollTo(0, 0);
}
const art = `<svg class="hero" viewBox="0 0 178 117" aria-hidden="true"><defs><linearGradient id="paper" x2="1" y2="1"><stop stop-color="#e8e6ff"/><stop offset="1" stop-color="#b2a9fc"/></linearGradient></defs><ellipse cx="92" cy="100" rx="73" ry="10" fill="#f2f2ff"/><g transform="rotate(-17 70 60)"><rect x="36" y="19" width="70" height="83" rx="8" fill="url(#paper)" stroke="#a194f8"/><path d="M46 36h38M46 46h38M46 56h27" stroke="#887ce8" stroke-width="3"/></g><g transform="rotate(10 98 58)"><rect x="64" y="11" width="65" height="89" rx="7" fill="#fcfcff" stroke="#8273e6" stroke-width="1.7"/><path d="M76 29h31M76 39h41M76 49h41M76 60h23M76 70h22M76 80h29" stroke="#b4acef" stroke-width="3.2" stroke-linecap="round"/><path d="M76 29h18" stroke="#5845ce" stroke-width="5"/></g><path d="M125 78l22 22" stroke="#4232a0" stroke-width="9" stroke-linecap="round"/><circle cx="112" cy="66" r="22" fill="#eeebff" stroke="#5c4ad3" stroke-width="6"/><path d="M99 62h27M99 71h20" stroke="#8e7df3" stroke-width="5"/><path d="M151 14q0 13 12 13-12 1-12 13-1-12-12-13 11-1 12-13M21 55q0 9 9 9-8 0-9 9-1-9-9-9 9-1 9-9" fill="#8972e7"/></svg>`;
function fileList() {
  return docs()
    .map(
      (d, i) => `<div class="item"><span class="fileicon t${i % 3}">${icon("docs")}</span>
 <div class="grow"><button class="name" data-page="${d.id}" title="Open page 1">${esc(d.name)}</button>
 <div class="small">${d.pages} page${d.pages === 1 ? "" : "s"} · ${d.passages} passages${d.ocr_pages?.length ? " · OCR on " + d.ocr_pages.length + " page(s)" : ""}${d.blanks ? " · " + d.blanks + " blank or unreadable" : ""}</div></div>
 <div class="row"><button class="light" data-sum="${d.id}">Summary</button><button class="flat" data-ask="${d.id}">Ask ${icon("arrow")}</button>
 ${!demo ? '<button class="square" data-remove="' + d.id + '" aria-label="Remove ' + esc(d.name) + '">' + icon("remove") + "</button>" : ""}</div></div>`,
    )
    .join("");
}
function empty(n) {
  return `<div class="empty">${icon("docs")}<h3>${n === 2 ? "Choose two documents to compare" : "Add your first document"}</h3><p class="small">PDF, DOCX, JPEG, PNG, UTF-8 text or Markdown · Up to 12 MiB per file</p><button class="primary" data-add="1">Choose files</button><button class="flat" data-demo="1">Use sample library</button></div>`;
}
function composer(compare) {
  const picks = selected.length
    ? selected
    : docs()
        .slice(0, 2)
        .map((d) => d.id);
  const isPair = compare && picks.includes("early") && picks.includes("late");
  const prompts = isPair
    ? [
        "When is the application deadline?",
        "What is the minimum CGPA?",
        "How much is the monthly stipend?",
      ]
    : compare
      ? [
          "How long can I borrow a laptop?",
          "What is the printing allowance?",
          "What is the late fee for laptops?",
        ]
      : [
          "How can I book a 3D printer?",
          "How long can I borrow a laptop?",
          "What are the cafeteria prices?",
        ];
  return `<form id="query">
 ${compare ? '<div class="cols" style="margin:0 0 20px">' + picks.map((id, i) => '<label class="small">Document ' + (i + 1) + '<select class="wide" id="doc' + i + '">' + options(id) + "</select></label>").join("") + "</div>" : ""}
 <div class="query"><input id="q" required maxlength="500" autocomplete="off" aria-label="Question" value="${esc(current)}" placeholder="${compare ? "Ask both documents the same question…" : "Ask a question about your documents…"}">
 <div class="spread mt">${compare ? '<span class="small">Side by side</span>' : '<select id="scope" aria-label="Search scope"><option value="">All documents (' + docs().length + ")</option>" + options(scope) + "</select>"}
 <button class="primary" id="submit">${compare ? "Compare" : "Search"} ${icon("arrow")}</button></div></div>
 ${demo && !answer && !scope ? '<div class="suggestions">' + prompts.map((q) => '<button type="button" data-q="' + esc(q) + '">' + esc(q) + "</button>").join("") + "</div>" : ""}</form>`;
}
function card(h, q) {
  const i = hits.push({ ...h, q }) - 1;
  return `<article class="box result"><div class="spread wrap"><button class="source any" data-hit="${i}">${icon("book")} ${esc(h.name)} · p. ${h.page}${h.ocr ? " · OCR" : ""}</button></div>
 <p class="excerpt">${esc(h.quote)}</p>
 <details><summary>See passage and ranking signals</summary><p class="context">${esc(h.text)}</p>
 <div class="mt">${h.features.map((v, j) => meter(state.features[j], v)).join("")}</div>
 <p class="small mt">Model contributions to log odds</p><div class="signals">${h.contributions.map((v, j) => `<span>${esc(state.features[j])} <b>${v > 0 ? "+" : ""}${v.toFixed(2)}</b></span>`).join("")}</div>
 <p class="small mt">Rank score ${h.score.toFixed(3)} · Estimates relevance. Check the source for accuracy.</p></details>
 <div class="spread tools"><button class="flat" data-hit="${i}">Open page ${h.page} ${icon("arrow")}</button>
 <div class="row"><small>Useful?</small>${[1, 0].map((v) => '<button class="' + (h.vote === v ? "chosen" : "") + '" aria-label="' + (v ? "Helpful" : "Irrelevant") + '" data-rate="' + i + "," + v + '">' + icon(v ? "up" : "down") + "</button>").join("")}</div></div></article>`;
}
function meter(name, v) {
  return `<div class="metric"><span>${esc(name)}</span><div class="meter"><i style="width:${Math.min(100, Math.max(0, v * 100))}%"></i></div><span>${v.toFixed(2)}</span></div>`;
}
function results(a, compare = false) {
  const visible = a.hits.filter((h) => h.supported);
  return `<div class="gap">${searchAlerts(a)}${
    a.accepted
      ? visible
          .slice(0, compare ? 1 : 3)
          .map((h) => card(h, current))
          .join("")
      : '<div class="notice"><strong>No clear match</strong><p>I couldn’t find enough supporting text in this selection. Try another term or check the source document.</p></div>'
  }
 ${
   a.hits.length > (a.accepted ? Math.min(visible.length, compare ? 1 : 3) : 0)
     ? '<details><summary>Other possible matches</summary><div class="gap mt">' +
       a.hits
         .filter((h) => !a.accepted || !visible.slice(0, compare ? 1 : 3).includes(h))
         .map((h) => card(h, current))
         .join("") +
       "</div></details>"
     : ""
 }</div>`;
}
async function submit(q) {
  const button = $("submit");
  if (!q.trim() || !button || button.disabled) return;
  const run = ++seq,
    compare = view === "compare";
  button.disabled = true;
  button.textContent = "Searching…";
  try {
    const scopeNow = compare ? "" : $("scope").value;
    const sel = compare ? [$("doc0").value, $("doc1").value] : [];
    const reply = await api(compare ? "compare" : "ask", {
      q: q.trim(),
      sample: demo,
      doc: scopeNow,
      left: sel[0],
      right: sel[1],
    });
    if (run !== seq) return;
    await refresh();
    if (run !== seq) return;
    selected = sel;
    scope = scopeNow;
    current = q.trim();
    answer = reply;
    render();
  } catch (e) {
    if (run !== seq) return;
    fail(e);
    button.disabled = false;
    button.textContent = compare ? "Compare" : "Search";
  }
}

function lab() {
  return (
    intro("ML lab", "See what the ranker learns, then measure it against a simpler method.") +
    `<div class="box"><div class="spread wrap"><h2>Local relevance model</h2><span class="badge">Logistic regression</span></div>
 <p class="muted mt">The model learns which passages match a question. BM25 scores words by rarity and frequency. TF-IDF compares word patterns. Truncated SVD learns topics from the current library.</p>
 <div class="cols mt"><div class="scoreline"><strong>${state.training}</strong> training pairs</div><div class="scoreline"><strong>${state.votes}</strong> active user labels</div></div>
 <details class="mt"><summary>Explore model coefficients</summary><p class="small">Positive values raise the score. Related features can share the same signal. The model uses up to 500 recent labels across both libraries.</p>
 <div class="mt">${state.weights.map((w, i) => '<div class="spread small"><span>' + state.features[i] + "</span><b>" + (w > 0 ? "+" : "") + w.toFixed(3) + "</b></div>").join("")}</div>
 <button class="secondary mt" data-reset="1">Clear all feedback and retrain</button></details></div>
 <div class="box top"><div class="spread wrap"><h2>Retrieval benchmark</h2><button class="primary" data-eval="1">Run evaluation ${icon("arrow")}</button></div>
 <p class="muted mt">20 fixed questions on three fictional handbooks. We compare keyword search, a weighted blend and the trained model before personal feedback. No uploaded documents are used.</p><div id="metrics" aria-live="polite"></div></div>
 <p class="small top">Practice task · Try a new PDF, write ten questions and note the answer pages. Test them before adjusting any thresholds. Save a second set for your final evaluation.</p>`
  );
}
function render() {
  navigation();
  hits = [];
  const cmp = view === "compare";
  let v = "";
  if (view === "evidence") v = mapView();
  else if (view === "audit") v = auditView();
  else if (view === "revisions") v = reviewView();
  else if (view === "research") v = researchView();
  else if (view === "inspect") v = inspectionView();
  else if (view === "lab") v = lab();
  else if (view === "docs")
    v =
      intro("Documents", "Open a page, read an extractive summary or search a single file.") +
      `<p class="small">${demo ? "These fictional documents are separate from your own files." : "PDF, DOCX, PNG, JPEG, TXT or Markdown · 12 MiB per file · Up to 250 PDF pages, including 10 scanned pages. Word references count explicit page breaks only."}</p>
 <div class="top">${docs().length ? fileList() : empty(1)}</div>`;
  else {
    v = cmp
      ? intro("Compare documents", "Ask one question and check the evidence in each source.")
      : answer
        ? '<div class="spread" style="margin-bottom:23px"><h2>Search results</h2><button class="flat" data-go="ask">New search +</button></div>'
        : `<div class="intro"><div><div class="eyebrow accent">${demo ? "Sample library" : "My documents"}</div><h1>Ask your documents</h1><p>Find the original words and open the page they came from.</p></div>${art}</div>`;
    if (docs().length < (cmp ? 2 : 1)) v += empty(cmp ? 2 : 1);
    else {
      v += composer(cmp);
      if (answer) {
        v +=
          '<div id="passages"><div class="top spread wrap" style="margin-bottom:13px"><h2>' +
          (cmp ? "Source comparison" : "Source passages") +
          '</h2><span class="small">Check the document version and open the cited page.</span></div>';
        v += cmp
          ? '<div class="cols">' +
            answer
              .map(
                (r, i) =>
                  '<div class="grow"><h3 class="any" style="margin-bottom:12px">' +
                  esc(docs().find((d) => d.id === selected[i])?.name) +
                  "</h3>" +
                  results(r, true) +
                  "</div>",
              )
              .join("") +
            "</div>"
          : results(answer);
        v += "</div>";
      } else if (!cmp)
        v += `<div class="spread" style="margin:39px 0 6px"><h2>Library overview</h2><button class="flat" data-go="docs">View all ${icon("arrow")}</button></div>
   <div class="small">${docs().length} document${docs().length === 1 ? "" : "s"} · ${docs().reduce((n, d) => n + d.pages, 0)} page${docs().reduce((n, d) => n + d.pages, 0) === 1 ? "" : "s"}${demo ? " · Fictional samples" : ""}</div>${fileList()}</div>`;
    }
  }
  if (!demo && docs().some((d) => d.name.toLowerCase().endsWith(".docx")) && view !== "lab") {
    v += '<p class="small mt">DOCX page numbers refer to sections separated by manual page breaks. Check the original for layout, headers and footnotes.</p>';
  }
  $("content").innerHTML = v;
  if (view === "research") bindResearch();
  if (view === "inspect") bindInspection();
  if (view === "evidence") drawWires();
  if ($("query")) {
    $("q").oninput = () => {
      seq++;
      const button = $("submit");
      if (button.disabled) {
        button.disabled = false;
        button.textContent = cmp ? "Compare" : "Search";
      }
      if ($("passages")) $("passages").hidden = $("q").value.trim() !== current;
    };
    $("query").onsubmit = (e) => {
      e.preventDefault();
      submit($("q").value);
    };
  }
  if ($("scope"))
    $("scope").onchange = () => {
      seq++;
      scope = $("scope").value;
      current = $("q").value;
      answer = null;
      render();
      $("q").focus();
    };
  for (const id of ["doc0", "doc1"])
    if ($(id))
      $(id).onchange = () => {
        seq++;
        selected = [$("doc0").value, $("doc1").value];
        current = $("q").value;
        answer = null;
        render();
      };
}
async function benchmark(b) {
  b.disabled = true;
  try {
    const m = await api("eval");
    if (!$("metrics")) return;
    $("metrics").innerHTML =
      `<div class="scroll mt"><table><thead><tr><th>Method</th><th>Top 1</th><th>Top 3</th><th>MRR</th></tr></thead><tbody>${m.metrics.map((r) => "<tr><td>" + r.method + "</td><td>" + r.top1 + "/" + m.known + "</td><td>" + r.top3 + "/" + m.known + "</td><td>" + r.mrr + "</td></tr>").join("")}</tbody></table></div>
 <p class="small mt">Top 1 and Top 3 count correct pages at those ranks before filtering. Mean reciprocal rank (MRR) rewards earlier hits. Higher is better.</p>
 <p class="mt">After filtering, the ML model returned the right page first for <b>${m.answered}/${m.known}</b> answerable questions. It declined <b>${m.declined}/${m.unknown}</b> unsupported questions.</p>
 <p class="small mt">A page match measures retrieval. Read the excerpt to judge the answer itself. These examples are too few to predict real-world accuracy.</p>
 <details class="mt"><summary>Inspect all 20 cases</summary>${m.rows.map((r) => '<div style="padding:9px 0;border-top:1px solid var(--line)"><b>' + esc(r.question) + '</b><p class="small">Expected · ' + (r.doc ? esc(state.docs.find((d) => d.id === r.doc).name) + " · p. " + r.page : "Declined") + '</p><p class="small">Returned · ' + esc(r.returned) + "</p></div>").join("")}</details>`;
  } finally {
    b.disabled = false;
  }
}
function modal(html) {
  const d = $("modal");
  d.innerHTML = html;
  if (!d.open) d.showModal();
  d.scrollTop = 0;
  const mark = d.querySelector("mark");
  if (mark) mark.scrollIntoView({ block: "center" });
}
const dialogHead = (t) =>
  `<div class="spread"><h2 class="any">${esc(t)}</h2><button class="square" data-close="1" aria-label="Close">${icon("close")}</button></div>`;
async function page(doc, n = 1, quote = "") {
  const r = await api("document/" + doc + "?page=" + n);
  const text = quote ? esc(r.text).replace(esc(quote), (m) => "<mark>" + m + "</mark>") : esc(r.text);
  modal(
    dialogHead(r.title) +
      `<p class="small mt">${r.ocr ? "Optical character recognition · Check these words against the original image." : "Extracted page text"}</p><div class="dialogtext">${text || "No text on this page. A scan may need OCR."}</div>
 <div class="spread"><button class="secondary" data-page="${doc}" data-num="${n - 1}" ${n <= 1 ? "disabled" : ""}>Previous</button><span class="small">Page ${n} of ${r.pages}</span><button class="secondary" data-page="${doc}" data-num="${n + 1}" ${n >= r.pages ? "disabled" : ""}>Next</button></div>`,
  );
}
async function summary(doc) {
  const r = await api("summary/" + doc);
  modal(
    dialogHead(r.title) +
      '<p class="small mt">Key excerpts · Selected for relevance and variety</p>' +
      r.lines
        .map(
          (x) =>
            '<div class="top"><p class="any">' +
            esc(x.quote) +
            '</p><button class="flat" data-page="' +
            doc +
            '" data-num="' +
            x.page +
            '">Open page ' +
            x.page +
            " " +
            icon("arrow") +
            "</button></div>",
        )
        .join(""),
  );
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") menu(false);
});
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled) return;
  const a = b.dataset;
  if (a.go) {
    const fromReview = view === "revisions" && a.go === "compare" && changes;
    go(a.go);
    if (fromReview) {
      selected = pair.slice();
      render();
    }
  }
  if (a.add) $("files").click();
  if (a.demo) {
    demo = true;
    go(view);
  }
  if (a.close) $("modal").close();
  if (a.page) await page(a.page, Number(a.num || 1));
  if (a.sum) await summary(a.sum);
  if (a.ask) {
    go("ask");
    scope = a.ask;
    render();
    $("q").focus();
  }
  if (a.q) {
    $("q").value = a.q;
    await submit(a.q);
  }
  if (a.hit !== undefined) {
    const h = hits[+a.hit];
    await page(h.doc, h.page, h.quote);
  }
  if (a.recent) {
    const r = state.history.find((r) => r.id === +a.recent);
    go("ask");
    scope = r.scope;
    current = r.question;
    render();
    await submit(current);
  }
  if (a.rate) {
    const [i, v] = a.rate.split(",").map(Number);
    const h = hits[i];
    await api("rate", { doc: h.doc, q: h.q, page: h.page, position: h.position, positive: !!v });
    for (const el of b.parentElement.querySelectorAll("button")) el.classList.toggle("chosen", el === b);
    await refresh();
    toast("Model refitted. The next search will use your feedback.");
  }
  if (
    a.remove &&
    confirm(
      "Remove this document, related notes, feedback and search history? Activity records retain IDs.",
    )
  ) {
    await api("document/" + a.remove, null, "DELETE");
    await refresh();
    go("docs");
    toast("Document removed.");
  }
  if (a.eval) await benchmark(b);
  if (a.reset && confirm("Remove all personal labels from both libraries?")) {
    await api("votes", null, "DELETE");
    await refresh();
    render();
    toast("Restored the original model.");
  }
});
