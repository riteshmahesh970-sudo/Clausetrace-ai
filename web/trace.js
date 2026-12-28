// Evidence explorer. Compare only the files explicitly shown in the source picker.
let fieldFilter = "all";
let trace = null,
  traceError = "",
  fieldIndex = 0,
  inspectKey = "";
const baskets = { demo: ["early", "late", "faq"], mine: [] };
const basket = () => baskets[demo ? "demo" : "mine"];
const selection = () => ({ sample: demo, ids: basket() });
const letter = (i) => String.fromCharCode(i + 65);
const sourceLetter = (id) => letter(trace.sources.findIndex((s) => s.id === id));
const currentGroup = () => trace.groups[fieldIndex];
const colorList = [
  "#167d74",
  "#5c63bf",
  "#a75b11",
  "#9c3c72",
  "#1f749f",
  "#78553a",
  "#52762b",
  "#694b92",
];
const palette = (i) => colorList[i % colorList.length];
const tag = (g) => `<span class="signal ${g.status}">${esc(g.description)}</span>`;
const activeTitle =
  () => `<div class="spread wrap tracettl"><div><h1>Evidence map</h1><p class="muted">Compare key details and trace each value to the page it came from.</p></div>
<div class="row wrap"><button class="secondary" data-sources="1">${icon("adjust")} Sources (${basket().length})</button><button class="inkbtn" data-out="1" ${!trace ? "disabled" : ""}>${icon("download")} Export</button></div></div>`;

async function openTrace(preferred = [], field = "") {
  const run = ++seq;
  fieldIndex = 0;
  fieldFilter = "all";
  trace = null;
  traceError = "";
  const audit = view === "audit";
  if (!audit) {
    let selectedIds =
      preferred.length >= 2 ? preferred : basket().filter((id) => docs().some((d) => d.id === id));
    if (selectedIds.length < 2)
      selectedIds = docs()
        .slice(-8)
        .map((d) => d.id);
    baskets[demo ? "demo" : "mine"] = selectedIds;
  }
  render();
  if (!audit && basket().length < 2) return;
  try {
    const result = await (audit ? api("audit") : api("evidence", selection()));
    if (run !== seq) return;
    trace = result;
    if (field && !audit)
      fieldIndex = Math.max(
        0,
        result.groups.findIndex((g) => g.field === field),
      );
  } catch (e) {
    if (run !== seq) return;
    traceError = e.message;
  }
  render();
}
function chooseSources() {
  modal(
    dialogHead("Choose sources") +
      `<p class="small mt">Select 2–8 related files. Compare notices for the same programme, period and audience.</p>
  <div class="sourcecheck">${docs()
    .map(
      (d) =>
        `<label><input type="checkbox" name="chosen" value="${d.id}" ${basket().includes(d.id) ? "checked" : ""}><span class="grow any">${esc(d.name)}</span><small>${d.pages} pp.</small></label>`,
    )
    .join("")}</div>
  <div class="spread mt"><span id="selectedCount" class="small" aria-live="polite"></span><button class="primary" id="chooseTrace">Compare selected ${icon("arrow")}</button></div>`,
  );
  const getIds = () => [...$("modal").querySelectorAll("[name=chosen]:checked")].map((n) => n.value);
  function updatePicker() {
    const n = getIds().length;
    $("selectedCount").textContent = n + " selected";
    $("chooseTrace").disabled = n < 2 || n > 8;
  }
  $("modal")
    .querySelectorAll("[name=chosen]")
    .forEach((el) => (el.onchange = updatePicker));
  updatePicker();
  $("chooseTrace").onclick = () => {
    const ids = getIds();
    $("modal").close();
    openTrace(ids);
  };
}
function loadingTrace() {
  return `<div class="empty" role="status">${traceError ? esc(traceError) + '<button class="secondary" data-retry="1">Retry</button>' : "Reading evidence…"}</div>`;
}
function coverage() {
  const skipped = trace.sources.reduce((n, d) => n + d.skipped, 0);
  const absent = trace.sources.filter((d) => !d.matches).length;
  const ocr = trace.sources.some((d) => d.ocr_pages.length);
  const blank = trace.sources.some((d) => d.blank_pages.length);
  return `<details class="coverage" ${skipped || absent || ocr || blank ? "open" : ""}><summary>Extraction coverage · ${trace.sources.reduce((n, d) => n + d.matches, 0)} excerpts${skipped ? " · " + skipped + " skipped" : ""}${ocr ? " · Check OCR" : ""}${blank ? " · Missing page text" : ""}</summary>
 <p class="small">English rules look for application deadlines, minimum CGPA, stipends, programme duration, application fees, deposits, attendance, notice periods, payment terms, probation periods, data retention and refund windows. Unclear, long or excess excerpts may be skipped. Confirm the dates, audience and source authority yourself.</p>
 ${trace.sources.map((s, i) => `<p class="small any"><b>${letter(i)} · ${esc(s.name)}</b> · ${s.matches} excerpts · ${s.skipped} skipped ${s.ocr_pages.length ? " · OCR on page " + s.ocr_pages.join(", ") : ""} ${s.blank_pages.length ? " · Missing text on page " + s.blank_pages.join(", ") : ""}</p>`).join("")}</details>`;
}
function needsAttention(group) {
  return !group.decision?.ref && (group.status !== "aligned" || group.missing_sources.length);
}
function visibleFields(groups) {
  return groups.map((g, i) => i).filter((i) => {
    if (fieldFilter === "attention") return needsAttention(groups[i]);
    if (fieldFilter === "reviewed") return groups[i].decision?.ref;
    return true;
  });
}
function fieldFilters(groups) {
  const filters = [
    ["all", "All fields", groups.length],
    ["attention", "Needs review", groups.filter(needsAttention).length],
    ["reviewed", "Reviewed", groups.filter((g) => g.decision?.ref).length],
  ];
  return '<div class="fieldfilters" role="group" aria-label="Filter evidence">' +
    filters.map(([id, name, count]) =>
      '<button data-fields="' + id + '" aria-pressed="' + (id === fieldFilter) + '">' +
      name + ' <span>' + count + '</span></button>').join("") + "</div>";
}
function mapView() {
  const head = activeTitle();
  if (basket().length < 2) return head + empty(2);
  if (!trace) return head + loadingTrace();
  const { groups, sources, counts } = trace;
  if (!groups.length)
    return (
      head +
      `<div class="empty"><h2>No supported fields found</h2><p class="muted">Try comparing the wording or searching for a particular question.</p><button class="secondary" data-go="revisions">Review changes</button></div>` +
      coverage()
    );
  const visible = visibleFields(groups), filters = fieldFilters(groups);
  if (!visible.length)
    return head + filters + '<div class="empty" role="status"><h2>No fields in this view</h2>' +
      '<p>Check all fields and extraction coverage before deciding.</p>' +
      '<button class="secondary" data-fields="all">Show all fields</button></div>' + coverage();
  if (!visible.includes(fieldIndex)) fieldIndex = visible[0];
  const g = currentGroup();
  const reviewCount = groups.filter((item) => item.decision?.ref).length;
  const vals = [...new Set(g.refs.map((r) => r.value))],
    picked = g.refs.find((r) => r.ref === g.decision?.ref);
  const uniqueDocs = new Set(g.refs.map((r) => r.doc)).size;
  const compact = g.refs.length <= 8;
  const statistics = [
    [sources.length, "Sources", "docs", "blue"],
    [counts.different || 0, "Differences", "swap", "orange"],
    [counts.aligned || 0, "Matches", "check", "green"],
    [reviewCount + "/" + groups.length, "Reviewed", "note", "lilac"],
  ];
  const lines = g.refs
    .map(
      (r, i) =>
        `<button class="sourcepoint" data-excerpt="${i}" data-index="${vals.indexOf(r.value)}" aria-label="${esc(r.name)}, page ${r.page}, ${esc(r.value)}"><span class="initial">${sourceLetter(r.doc)}</span><span class="ell grow">${esc(r.name)}</span><span class="pnum">p. ${r.page}</span></button>`,
    )
    .join("");
  const valueNodes = vals
    .map((v, i) => {
      const supporting = g.refs.filter((r) => r.value === v);
      const letters = [...new Set(supporting.map((r) => sourceLetter(r.doc)))];
      return `<div class="valuepoint" style="--wire:${palette(i)}"><strong>${esc(v)}</strong><small>${letters.length === 1 ? "Source" : "Sources"} ${letters.join(" + ")}</small></div>`;
    })
    .join("");
  return (
    head +
    `<div class="statsbar">${statistics.map(([n, label, ic, c]) => `<div><span class="statpic ${c}">${icon(ic)}</span><div><b>${n}</b><span>${label}</span></div></div>`).join("")}</div>
 ${filters}
 <div class="mapgrid"><div class="fieldlist"><div class="subcap">Fields <small>${visible.length}</small></div><div class="fieldbuttons">
 ${visible.map((i) => { const x = groups[i]; return `<button data-field="${i}" aria-pressed="${i === fieldIndex}" class="fieldbtn ${i === fieldIndex ? "chosenfield" : ""}"><span class="grow"><b>${esc(x.label)}</b><span class="fieldflag ${x.status}">${x.description}</span></span>${x.decision?.ref ? icon("check") : icon("arrow")}</button>`; }).join("")}</div>
 <div class="maphelp">${icon("audit")}<p>Matching values can still be wrong. Check which document applies before you choose.</p></div></div>
 <div class="mapbox"><div class="mapheading spread wrap"><div><div class="row wrap"><h2>${esc(g.label)}</h2>${tag(g)}</div><p class="small">${uniqueDocs} of ${sources.length} sources · ${vals.length} distinct value${vals.length === 1 ? "" : "s"}${g.refs.some((r) => r.ocr) ? " · Check OCR" : ""}</p></div>
 <button class="secondary" data-resolution="1">${icon("note")} ${g.decision ? "Edit review" : "Review field"}</button></div>
 ${compact ? `<div class="flow" id="flow"><div class="sourcepoints">${lines}</div><svg id="wires" aria-hidden="true"></svg><div class="valuepoints">${valueNodes}</div></div>` : ""}
 <div class="whyfield ${g.status}"><b>Why this result</b><p>${esc(g.reasons.join(" "))}</p>${g.missing_sources.length ? `<p>Missing from ${g.missing_sources.map(sourceLetter).join(", ")}</p>` : ""}</div>
 ${g.decision ? `<div class="decision any"><b>${picked ? "Chosen source " + sourceLetter(picked.doc) + " · " + esc(picked.value) : "Review pending"}</b> <p>${esc(g.decision.note)}</p></div>` : ""}
 <div class="quotecap subcap">Source excerpts <small>${g.refs.length}</small></div>
 ${g.refs.map((r, i) => `<button class="quotebtn" data-excerpt="${i}"><span class="initial">${sourceLetter(r.doc)}</span><span class="grow"><span class="quotefrom any">${esc(r.name)} · p. ${r.page}${r.ocr ? " · OCR" : ""} ${picked === r ? " · Selected" : ""}</span><span class="quoted any">${esc(r.quote)}</span><span class="mobilevalue" ${!compact ? 'style="display:block"' : ""}>${esc(r.value)}</span></span>${icon("link")}</button>`).join("")}
 </div></div>` +
    coverage()
  );
}
function drawWires() {
  const svg = $("wires");
  if (!svg || !svg.clientWidth) return;
  const box = svg.getBoundingClientRect(),
    width = box.width;
  const y = (el) => {
    const r = el.getBoundingClientRect();
    return (r.top + r.bottom) / 2 - box.top;
  };
  const nodes = document.querySelectorAll(".valuepoint");
  svg.innerHTML = Array.from(document.querySelectorAll(".sourcepoint"))
    .map((e) => {
      const i = Number(e.dataset.index),
        a = y(e),
        b = y(nodes[i]),
        c = palette(i);
      return `<g stroke="${c}" fill="none"><path d="M0 ${a} C${width * 0.46} ${a}, ${width * 0.54} ${b}, ${width} ${b}" stroke-width="2.1" opacity=".74"/><circle cx="1" cy="${a}" r="3" fill="white" stroke-width="2"/><circle cx="${width - 1}" cy="${b}" r="3" fill="${c}"/></g>`;
    })
    .join("");
}
const layoutObserver = new ResizeObserver(drawWires);
layoutObserver.observe($("content"));
function reviewField() {
  const g = currentGroup(),
    d = g.decision;
  modal(
    dialogHead(g.label) +
      `<p class="small mt">Pick the source you plan to use, or leave the question open and save a note.</p>
 <div class="sourcecheck"><label><input type="radio" name="resolution" value="" ${!d?.ref ? "checked" : ""}>Keep open</label>
 ${g.refs.map((r) => `<label><input type="radio" name="resolution" value="${r.ref}" ${d?.ref === r.ref ? "checked" : ""}><span class="grow any"><b>${esc(r.value)}</b><br><small>${sourceLetter(r.doc)} · ${esc(r.name)} · p. ${r.page}${r.ocr ? " · OCR" : ""}</small></span></label>`).join("")}</div>
 <label for="reason"><b>Review note</b></label><textarea id="reason" maxlength="1000" rows="3" placeholder="What did you check?">${esc(d?.note)}</textarea>
 <div class="spread mt"><button class="flat" data-close="1">Cancel</button><button class="primary" id="saveChoice">Save review</button></div>`,
  );
  $("saveChoice").onclick = async (e) => {
    const ref = $("modal").querySelector("[name=resolution]:checked").value;
    const btn = e.target,
      run = seq;
    btn.disabled = true;
    try {
      const result = await api("resolve", {
        ...selection(),
        ref,
        signature: g.signature,
        note: $("reason").value,
      });
      if (seq !== run) return;
      trace = result;
      $("modal").close();
      render();
      toast("Review saved on this computer.");
      const focus = document.querySelector("[data-resolution]") ||
        document.querySelector('.fieldfilters [aria-pressed="true"]');
      focus?.focus({ preventScroll: true });
    } catch (err) {
      $("modal").close();
      fail(err);
    } finally {
      btn.disabled = false;
    }
  };
}
function chooseExport() {
  modal(
    dialogHead("Export evidence") +
      `<p class="small mt">Printable and signed reports include source names, quotes, notes and fingerprints. Check these before sharing.</p>
 <button class="exportopt" data-exportkind="summary">${icon("check")}<span><b>Counts only</b><br><small>Unsigned JSON without names, values, quotes, notes or fingerprints.</small></span>${icon("download")}</button>
 <button class="exportopt" data-exportkind="html">${icon("docs")}<span><b>Printable report</b><br><small>Open the HTML file and print or save as PDF.</small></span>${icon("download")}</button>
 <button class="exportopt" data-exportkind="json">${icon("audit")}<span><b>Signed evidence</b><br><small>Verify the JSON file later in File integrity.</small></span>${icon("download")}</button>`,
  );
}
async function downloadEvidence(kind, btn) {
  btn.disabled = true;
  try {
    const r = await fetch("/api/export/" + kind, {
      method: "POST",
      headers: { "X-Local-Token": "__LOCAL_TOKEN__", "Content-Type": "application/json" },
      body: JSON.stringify(selection()),
    });
    if (!r.ok) {
      const error = await r.json().catch(() => ({}));
      throw Error(error.detail || "Export failed. Check your source selection.");
    }
    const link = document.createElement("a");
    const url = URL.createObjectURL(await r.blob());
    link.href = url;
    link.download = kind === "summary" ? "ClauseTrace-Counts.json" : "ClauseTrace-Evidence." + kind;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
    $("modal").close();
    toast("Evidence exported.");
  } catch (e) {
    $("modal").close();
    fail(e);
  } finally {
    btn.disabled = false;
  }
}

function auditView() {
  const head = `<div class="tracettl spread wrap"><div><h1>File integrity</h1><p class="muted">Check original files, reports and activity on this computer.</p></div><button class="secondary" data-retry="1">Refresh checks</button></div>`;
  if (!trace) return head + loadingTrace();
  const { files, events, chain, fingerprint } = trace;
  return (
    head +
    `<div class="auditgrid"><div class="box"><div class="row"><span class="statpic ${chain.valid ? "green" : "orange"}">${icon("audit")}</span><h2>${chain.valid ? "Activity log consistent" : "Log mismatch"}</h2></div>
 <p class="small mt">${chain.count} events checked across both libraries. The local hash chain can reveal changes within the log. Someone with database access can replace or truncate it.</p>
 <details><summary>Latest event hash</summary><code>${esc(chain.head || "No activity yet")}</code></details></div>
 <div class="box"><h2>Verify a signed report</h2><p class="small mt">Check a JSON export for edits and compare its signing key with this workspace.</p>
 <button class="secondary mt" data-validator="1">${icon("check")} Verify JSON</button>
 <details><summary>Workspace key fingerprint</summary><code>${esc(fingerprint)}</code></details></div></div>
 <h2 class="top">My documents</h2>
 <p class="small mt">Compare a file with its original SHA-256 fingerprint. A match means the bytes are identical. Authorship and accuracy still need independent checks.</p>
 <div class="box mt fileproofs">${
   files
     .map(
       (f) => `<div class="proofrow"><div class="grow"><b class="any">${esc(f.name)}</b>
 <p class="small">${f.consistent ? "Indexed text matches import" : "Text changed or baseline unavailable"} · ${f.ocr_pages.length} OCR pages</p>
 <code>${esc(f.sha256 || "No original on record")}</code></div>
 <button class="secondary" data-checkfile="${f.id}" ${f.sha256 ? "" : "disabled"}>Check file</button></div>`,
     )
     .join("") ||
   '<p class="small">Add a personal file to check its fingerprint. The sample library is excluded.</p>'
 }</div>
 <h2 class="top">Recent activity</h2><p class="small mt">Last 60 events · Timestamps shown in local time · IDs remain after document removal.</p>
 <div class="box mt">${events.map((event) => `<div class="auditrow"><small>#${event.n}</small><div class="grow"><b>${esc(event.action)}</b><p class="small any">${event.ids.map((id) => esc(state.docs.find((d) => d.id === id)?.name || id.slice(0, 10))).join(" · ")}</p></div><small>${esc(new Date(event.time).toLocaleString())}</small></div>`).join("") || "Imports, decisions and evidence exports will appear here."}</div>`
  );
}
document.addEventListener("click", async (e) => {
  const btn = e.target.closest("button");
  if (!btn || btn.disabled) return;
  const a = btn.dataset;
  if (a.showfield !== undefined) {
    const alert = answer.alerts[+a.showfield];
    go("evidence", alert.ids, alert.field);
  }
  if (a.retry) openTrace();
  if (a.sources) chooseSources();
  if (a.fields) {
    fieldFilter = a.fields;
    fieldIndex = 0;
    render();
    document.querySelector('.fieldfilters [aria-pressed="true"]')?.focus({ preventScroll: true });
  }
  if (a.field !== undefined) {
    fieldIndex = +a.field;
    render();
    document.querySelector('[data-field="' + fieldIndex + '"]').focus({ preventScroll: true });
  }
  if (a.excerpt !== undefined) {
    const ref = currentGroup().refs[+a.excerpt];
    await page(ref.doc, ref.page, ref.quote);
  }
  if (a.resolution) reviewField();
  if (a.out) chooseExport();
  if (a.exportkind) await downloadEvidence(a.exportkind, btn);
  if (a.validator) $("verifyFile").click();
  if (a.checkfile) {
    inspectKey = a.checkfile;
    $("recheckFile").click();
  }
});
for (const id of ["recheckFile", "verifyFile"]) {
  $(id).onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    if (file.size > 12582912) return fail(Error("Choose a file up to 12 MB."));
    const verify = id === "verifyFile",
      key = inspectKey;
    try {
      const result = await api(verify ? "verify" : "match/" + key, file);
      if (view !== "audit") return;
      if (verify) {
        modal(
          dialogHead("Signature verified") +
            `<p class="mt">${result.local ? "This workspace signed the report." : "Another key signed the report. Confirm the fingerprint independently."} The signed data is unchanged.</p><code>${esc(result.fingerprint)}</code>`,
        );
      } else {
        modal(
          dialogHead(result.matched ? "File matches" : "Different file") +
            `<p class="mt any">${esc(file.name)} ${result.matched ? "is byte-for-byte identical to" : "differs from"} the original import of ${esc(state.docs.find((d) => d.id === key)?.name)}.</p>`,
        );
        await openTrace();
      }
    } catch (err) {
      modal(dialogHead("Check failed") + `<p class="mt">${esc(err.message)}</p>`);
    }
  };
}

function searchAlerts(answer) {
  return (answer.alerts || [])
    .map(
      (a, i) => `<section class="attention flaganswer">
 <div><b>${esc(a.label)} · ${esc(a.status)}</b>
 <p>${esc(a.values.join("  /  "))}</p><small>${a.ids.length} sources mention this field. Checked ${a.checked} of ${a.total} documents.</small></div>
 <button class="secondary" data-showfield="${i}">See evidence ${icon("arrow")}</button></section>`,
    )
    .join("");
}
