// Text comparison, review history and the portable export.
const kinds = {
  all: "All changes",
  edited: "Edited",
  added: "Added",
  removed: "Removed",
  pending: "Pending",
};
let pair = [],
  changes = null,
  filter = "all",
  visibleCount = 30,
  reviewError = "",
  saving = false;

function pairBody() {
  return { sample: demo, left: pair[0], right: pair[1] };
}
function choosePair() {
  const list = docs();
  if (pair.length === 2 && pair.every((id) => list.some((d) => d.id === id))) return;
  pair = demo ? ["early", "late"] : list.slice(-2).map((d) => d.id);
}
function initReview() {
  choosePair();
  if (pair.length === 2) loadChanges();
}
async function loadChanges() {
  const run = ++seq;
  changes = null;
  filter = "all";
  visibleCount = 30;
  reviewError = "";
  render();
  if (pair[0] === pair[1]) {
    reviewError = "Choose two different documents to compare.";
    render();
    return;
  }
  try {
    const result = await api("changes", pairBody());
    if (run !== seq || view !== "revisions") return;
    changes = result;
  } catch (e) {
    if (run !== seq) return;
    reviewError = e.message;
  }
  render();
}
function changeColumn(item, k, index) {
  const ref = item[k],
    old = k === "before",
    role = old ? "Original" : "Revised";
  if (!ref)
    return `<div class="version missing"><span>${role}</span><p>${old ? "No matching text in the original." : "No matching text in the revision."}</p></div>`;
  const content = ref.parts.map(([word, on]) => (on ? `<mark>${esc(word)}</mark>` : esc(word))).join("");
  return `<div class="version ${k}">
    <button data-source="${index},${k}" title="Open the extracted text on page ${ref.page}">${role} · p. ${ref.page} ${icon("link")}</button>
    <p>${content}</p></div>`;
}
function changeCard(item, index) {
  const status = item.done ? "Reviewed" : "Mark reviewed";
  return `<article class="change ${item.done ? "reviewed" : ""}">
  <div class="spread head wrap">
    <div class="row"><span class="counter">${String(index + 1).padStart(2, "0")}</span><h3>${esc(item.topic)}</h3>
    <span class="kind ${item.kind}">${kinds[item.kind]}</span></div>
    <div class="row actions">
      <button title="${item.note ? "Edit note" : "Add note"}" aria-label="${item.note ? "Edit note" : "Add note"} for change ${index + 1}" data-note="${index}" class="square ${item.note ? "noted" : ""}">${icon("note")}</button>
      <button class="check" data-done="${index}" aria-pressed="${item.done}">${icon(item.done ? "check" : "circle")}${status}</button></div>
  </div>
  <div class="versiongrid">${changeColumn(item, "before", index)}${changeColumn(item, "after", index)}</div>
  ${item.note ? `<p class="mynote">${esc(item.note)}</p>` : ""}
  </article>`;
}
function changeResults() {
  if (reviewError) return `<p class="notice top">${esc(reviewError)}</p>`;
  if (!changes) return '<p class="top small" role="status">Matching passages across pages…</p>';
  const total = changes.items.length;
  const done = changes.items.filter((i) => i.done).length;
  const allCounts = { all: total, ...changes.counts, pending: total - done };
  const blanks = changes.sources
    .filter((d) => d.blanks.length)
    .map(
      (d) =>
        `<p class="notice mt any">${esc(d.name)} has no readable text on page${d.blanks.length > 1 ? "s" : ""} ${d.blanks.join(", ")}. Check these pages manually or use OCR.</p>`,
    )
    .join("");
  const list = changes.items
    .map((v, i) => [v, i])
    .filter(([c]) => filter === "all" || (filter === "pending" ? !c.done : filter === c.kind));
  const message = !total
    ? "The extracted text matches. Layout, page order and image differences are excluded."
    : filter === "pending"
      ? "Every listed change has been reviewed."
      : "No changes of this type.";
  return (
    blanks +
    `<div class="filterbar">
     <div class="filters" role="group" aria-label="Filter changes">${Object.keys(kinds)
       .map(
         (k) =>
           `<button data-filter="${k}" aria-pressed="${filter === k}">${kinds[k]} <span>${allCounts[k]}</span></button>`,
       )
       .join("")}</div>
     <div class="progress" role="status"><progress max="${total || 1}" value="${done}"></progress> ${done}/${total} reviewed</div>
   </div>
   <div class="gap">${
     list
       .slice(0, visibleCount)
       .map(([c, i]) => changeCard(c, i))
       .join("") || `<div class="empty">${message}</div>`
   }</div>
   ${list.length > visibleCount ? `<button class="secondary mt" data-more="1">Show more changes · ${list.length - visibleCount} left</button>` : ""}
   <details class="method"><summary>How this comparison works · ${changes.unchanged} matches hidden · ${changes.elapsed_ms} ms</summary>
     <p class="small">The app skips identical text even if it moved. Character TF-IDF matches similar sentences, and a word comparison marks the edits. Topic labels use keyword rules. A major rewrite may appear as separate additions and removals. Check the cited text against your source PDF. The time shown covers matching on this device.</p>
   </details>`
  );
}
function reviewView() {
  choosePair();
  const heading = `<div class="reviewTitle spread wrap"><div><h1>Review changes</h1>
   <p>${demo ? "Explore two fictional notices, or add your own documents." : "Check edits against the source pages and save your notes."}</p></div>
   <button class="secondary export" data-export="1" ${changes ? "" : "disabled"}>${icon("download")} Export report</button></div>`;
  if (docs().length < 2) return heading + empty(2);
  const select = (i) => `<label class="pick"><span>${i ? "Revised" : "Original"}</span>
      <select id="ver${i}" aria-label="${i ? "Revised" : "Original"} document">${options(pair[i])}</select></label>`;
  return (
    heading +
    `<div class="choose">${select(0)}
    <button class="square swap" aria-label="Swap versions" title="Swap versions" data-swap="1">${icon("swap")}</button>
    ${select(1)}</div><div id="diffBody">${changeResults()}</div>`
  );
}
function refreshChanges() {
  if ($("diffBody")) $("diffBody").innerHTML = changeResults();
}
document.addEventListener("change", (e) => {
  if (["ver0", "ver1"].includes(e.target.id)) {
    pair = [$("ver0").value, $("ver1").value];
    loadChanges();
  }
});
async function saveDecision(i, done, note) {
  if (saving || !changes) return;
  const snapshot = changes,
    item = snapshot.items[i];
  saving = true;
  try {
    const response = await api("decide", { ...pairBody(), change_id: item.id, done, note });
    if (snapshot !== changes) return;
    Object.assign(item, response);
    if ($("modal").open) $("modal").close();
    refreshChanges();
    toast(done ? "Review saved locally." : note ? "Note saved locally." : "Saved locally.", 1900);
  } finally {
    saving = false;
  }
}
function editNote(i) {
  const item = changes.items[i];
  modal(
    dialogHead("Note on change " + (i + 1)) +
      `<p class="small mt">Notes are saved with this version pair and included in exports.</p>
    <textarea id="noteText" maxlength="1000" rows="5" placeholder="What needs follow-up?" aria-label="Review note">${esc(item.note)}</textarea>
    <div class="spread mt"><button class="secondary" data-close="1">Cancel</button><button class="primary" id="saveNote">Save note</button></div>`,
  );
  $("noteText").focus();
  $("saveNote").onclick = () => saveDecision(i, item.done, $("noteText").value);
}
async function exportReport(button) {
  if (saving) {
    toast("Wait until the review is saved.");
    return;
  }
  button.disabled = true;
  try {
    const r = await fetch("/api/report", {
      method: "POST",
      headers: { "X-Local-Token": "__LOCAL_TOKEN__", "Content-Type": "application/json" },
      body: JSON.stringify(pairBody()),
    });
    if (!r.ok) throw Error("Could not export. Reopen the comparison and try again.");
    const link = document.createElement("a");
    const url = URL.createObjectURL(await r.blob());
    link.href = url;
    link.download = "ClauseTrace-Review.html";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
    toast("Report exported with all changes and saved notes.");
  } finally {
    button.disabled = false;
  }
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled || view !== "revisions") return;
  const a = b.dataset;
  if (a.swap) {
    pair.reverse();
    await loadChanges();
  }
  if (a.filter) {
    filter = a.filter;
    visibleCount = 30;
    refreshChanges();
    document.querySelector('[data-filter="' + filter + '"]')?.focus({ preventScroll: true });
  }
  if (a.more) {
    visibleCount += 30;
    refreshChanges();
  }
  if (a.source) {
    const [i, k] = a.source.split(","),
      ref = changes.items[+i][k];
    await page(pair[k === "before" ? 0 : 1], ref.page, ref.text);
  }
  if (a.note !== undefined) editNote(+a.note);
  if (a.done !== undefined) {
    const i = +a.done,
      c = changes.items[i];
    await saveDecision(i, !c.done, c.note);
    document.querySelector('[data-done="' + i + '"]')?.focus({ preventScroll: true });
  }
  if (a.export) await exportReport(b);
});

// Start only after both parts of the client have loaded.
(async () => {
  await refresh();
  demo = !state.docs.some((d) => !d.sample);
  go(docs().length < 2 ? "docs" : "evidence");
})();
