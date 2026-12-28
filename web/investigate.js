// Local research and ephemeral inspection. Discard results when the workspace changes.
function researchView() {
  const example = demo ? `<div class="row wrap mt" id="researchExamples">
    <button type="button" class="light" data-prompt="What is the minimum CGPA?">Compare CGPA requirements</button>
    <button type="button" class="light" data-prompt="How long can I borrow a laptop?" data-scope="north">Check laptop loans</button>
  </div>` : "";
  return intro("Ask with sources", "Search your library and check the exact passages behind each answer.") +
    (!docs().length ? empty(1) : `<div class="workbench">
      <form id="researchForm" class="research-panel">
        <div class="spread wrap">
          <label for="researchScope" class="eyebrow accent">Search in</label>
          <select id="researchScope"><option value="">All documents (${docs().length})</option>${options("")}</select>
        </div>
        <label class="small prior" id="followRow" hidden><input id="follow" type="checkbox"> Use previous question <b id="prior"></b></label>
        <textarea id="researchQ" rows="2" maxlength="500" required aria-label="Research question"
          placeholder="What does the notice say about eligibility?" autocomplete="off" spellcheck="false"></textarea>
        <div class="spread wrap"><label class="row"><input id="draft" type="checkbox" checked> Draft answer locally</label>
          <button id="runResearch" class="primary">Ask ${icon("arrow")}</button></div>
        ${example}
      </form>
      <div class="small mt">Research history stays in this view. Only the previous question can be included in a follow-up.</div>
      <div id="researchStatus" class="mt" role="status"></div>
      <div id="conversation"></div>
      <details class="box top"><summary>Setup and limits</summary>
        <p class="mt">Optional AI setup downloads MiniLM and Qwen once. On Windows, run Setup-Local-AI.cmd and restart the app. On other systems, run <code>python setup_local_ai.py</code> in the installed environment.</p>
        <p class="mt">Without these models you can still read matching passages. A draft uses only the first excerpt. Verify terms, dates, and conditions on the original page. Research checks retrieved passages for disagreements. For a wider review use the Evidence map.</p>
      </details></div>`);
}

function answerView(data, q) {
  const titles = {
    no_match: "No clear match",
    disagreement: "Sources need review",
    withheld: "Draft withheld",
    unavailable: "Showing source quotes",
    quotes: "Source quotes",
    generated: "Local draft · " + (data.citation || ""),
  };
  const explanation = {
    no_match: "Try a more specific question or choose a different document.",
    disagreement: "The retrieved wording or numbers differ. Check which conditions apply before using an answer.",
    withheld: "The draft failed a wording or value check. Read the cited text below.",
    unavailable: "Local generation is unavailable. Check model setup or shorten your question.",
    quotes: "Local drafting is switched off.",
    generated: "A model drafted this from the first result. Verify the quote below.",
  };
  return `<article class="turn">
    <h2 class="any">${esc(q)}</h2>
    <div class="response ${data.mode === "disagreement" ? "warning" : ""}">
      <b>${esc(titles[data.mode])}</b>
      ${data.draft ? `<p class="draft any">${esc(data.draft)}</p>` : ""}
      <p>${esc(explanation[data.mode])}</p>
    </div>
    <div class="small mt">${data.retrieval === "hybrid" ?
      "Hybrid search · MiniLM checked " + data.embedded + " of " + data.total + " passages" :
      esc(data.notice || "No searchable passages")}</div>
    <div class="citations">${data.sources.map(r => `<section class="box any">
      <button class="source" data-cite="${r.id}"><b>${r.id}</b> ${esc(r.name)} · p. ${r.page} ${icon("arrow")}</button>
      <p class="mt">${esc(r.quote)}</p>
      ${r.ocr ? '<b class="small">OCR · confirm the original digits</b>' : ""}
      </section>`).join("")}</div>
    </article>`;
}

function bindResearch() {
  const form = $("researchForm");
  if (!form) return;
  const field = $("researchQ"), list = $("conversation"), status = $("researchStatus");
  const filter = $("researchScope");
  let previous = "";
  filter.onchange = () => {
    seq++;
    list.replaceChildren();
    previous = status.textContent = "";
    if ($("researchExamples")) $("researchExamples").hidden = false;
    $("followRow").hidden = true;
    $("follow").checked = false;
    $("runResearch").disabled = false;
  };
  form.querySelectorAll("[data-prompt]").forEach(button => button.onclick = () => {
    if ($("runResearch").disabled) return;
    filter.value = button.dataset.scope || "";
    filter.onchange();
    field.value = button.dataset.prompt;
    form.requestSubmit();
  });
  form.onsubmit = async (event) => {
    event.preventDefault();
    const q = field.value.trim();
    if (!q || $("runResearch").disabled) return;
    const run = ++seq;
    $("runResearch").disabled = true;
    status.textContent = "Checking local passages… The first model load can take a moment.";
    try {
      const data = await api("research", {sample: demo, doc: filter.value, q,
        draft: $("draft").checked, previous: $("follow").checked ? previous : ""});
      if (run !== seq) return;
      list.insertAdjacentHTML("afterbegin", answerView(data, q));
      const turn = list.firstElementChild;
      for (const button of turn.querySelectorAll("[data-cite]")) {
        const source = data.sources.find(s => s.id === button.dataset.cite);
        button.onclick = () => page(source.doc, source.page, source.quote);
      }
      if (list.children.length > 8) list.lastElementChild.remove();
      previous = q;
      $("prior").textContent = "“" + q + "”";
      $("followRow").hidden = false;
      $("follow").checked = false;
      if (field.value.trim() === q) field.value = "";
      field.placeholder = "Ask another question…";
      if ($("researchExamples")) $("researchExamples").hidden = true;
      status.textContent = data.sources.length === 1 ? "One source passage" : data.sources.length + " source passages";
    } catch (error) {
      if (run === seq) status.textContent = error.message;
    } finally {
      if (run === seq) $("runResearch").disabled = false;
    }
  };
}

function inspectionView() {
  return intro("Inspect files", "Check one file for clues or compare two versions page by page. Nothing is added to the library.") +
    `<div class="workbench">
      <form id="inspectForm" class="box">
        <div class="inspect-grid">${["Original", "Revision (optional)"].map((name, i) =>
          `<label class="droparea"><b>${name}</b>
           <input type="file" id="inspect${i}" ${i ? "" : "required"} accept=".pdf,.jpg,.jpeg,.png"></label>`).join("")}</div>
        <div class="spread wrap mt"><small>PDF, PNG or JPEG · 12 MiB each</small>
          <div class="row wrap"><button type="reset" class="flat">Clear</button>
          <button id="inspectSample" type="button" class="secondary">Try sample PDFs</button>
          <button id="inspectRun" class="primary">Inspect files</button></div>
        </div>
      </form>
      <div id="inspectStatus" class="mt" role="status"></div>
      <div id="inspectOutput"></div>
      <details class="box top"><summary>What these checks can miss</summary>
        <p class="mt">Object checks cover up to 40 PDF pages, 20,000 objects and six levels. Hidden text may be a normal OCR layer. Metadata can be changed or absent. No observation proves authenticity or forgery.</p>
        <p class="mt">Visual checks compare the first 12 paired pages in order. Rendering scales to 1,440 pixels per edge at most. A red pixel indicates a difference of at least 24 in one RGB channel. Compression, page shifts and font changes can trigger differences. Very small edits may disappear. Up to four previews are shown.</p>
      </details>
    </div>`;
}

function inspectionResult(data, names) {
  const pair = data.sources.length === 2;
  const message = data.same_bytes ? "Identical file bytes" : "File bytes differ";
  const notes = data.sources.map((r, i) => `<article class="box any">
    <div class="eyebrow accent">${i ? "B" : "A"} · ${r.kind} · ${r.bytes.toLocaleString()} bytes</div>
    <h3 class="mt">${esc(names[i])}</h3>
    <small>${r.checked} of ${r.pages} pages inspected${r.dimensions ? " · " + r.dimensions.join(" × ") : ""}</small>
    ${r.observations.map(n => `<div class="response ${n.review ? "warning" : ""}">
    <b>${n.page ? "p. " + n.page + " · " : ""}${esc(n.title)}</b><p>${esc(n.detail)}</p></div>`).join("") ||
      '<p class="mt">No indicators found by these checks.</p>'}
    <details class="mt"><summary>Metadata and SHA-256</summary>
      ${Object.entries(r.metadata).map(([k,v]) => `<p class="small mt"><b>${esc(k)}</b> ${esc(v)}</p>`).join("")}
      <code>${esc(r.sha256)}</code>
    </details></article>`).join("");
  let visual = "";
  if (pair) {
    const changed = data.comparisons.filter(d => d.state === "changed");
    visual = `<div class="response"><b>${message}</b>
      <p>${changed.length} of the paired pages above the visual threshold. ${data.comparisons.length} page pairs checked.</p>
      ${data.unpaired_or_unchecked.some(Boolean) ? `<p>Unpaired or beyond the limit · A ${data.unpaired_or_unchecked[0]} · B ${data.unpaired_or_unchecked[1]}</p>` : ""}</div>
      <h2 class="top">Visual comparison</h2>
      <p class="small">Red marks changed pixels over the revision. Reflow or compression can also produce these marks.</p>
      <div class="citations">${data.comparisons.map(d => `<div class="box"><b>Page ${d.page}</b><p class="small">
        ${d.state === "changed" ? d.pixels.toLocaleString() + " changed pixels" : d.state === "size_changed" ?
          "Different sizes. Pixel comparison skipped." : "No changes above the threshold."}</p>
        ${d.preview ? `<img class="redline" alt="Highlighted changes on page ${d.page}" src="data:image/png;base64,${d.preview}">` : ""}
        </div>`).join("")}</div>`;
  }
  return `<p class="small">Review clues only. Check the originals before making a decision.</p>
    <div class="citations">${notes}</div>${visual}`;
}

function bindInspection() {
  const form = $("inspectForm"), output = $("inspectOutput"), status = $("inspectStatus");
  const clear = () => {
    seq++;
    status.textContent = "";
    output.replaceChildren();
    $("inspectRun").disabled = $("inspectSample").disabled = false;
  };
  form.onreset = clear;
  form.onchange = clear;
  async function inspect(sample) {
    const files = [$("inspect0").files[0], $("inspect1").files[0]].filter(Boolean);
    if (!sample && files.some(f => !f.size || f.size > 12582912)) {
      status.textContent = "Choose nonempty files up to 12 MiB each.";
      return;
    }
    const run = ++seq;
    $("inspectRun").disabled = $("inspectSample").disabled = true;
    status.textContent = "Inspecting on this computer…";
    output.replaceChildren();
    try {
      const data = sample ? await api("inspect/sample") :
        await api("inspect?split=" + (files.length === 2 ? files[0].size : 0), new File(files, "comparison"));
      if (run !== seq) return;
      const names = sample ? ["Original notice", "Revised notice"] : files.map(f => f.name);
      output.innerHTML = inspectionResult(data, names);
      status.textContent = sample ? "Sample PDF results" : "Inspection finished";
    } catch (error) {
      if (run === seq) status.textContent = error.message;
    } finally {
      if (run === seq) $("inspectRun").disabled = $("inspectSample").disabled = false;
    }
  }
  form.onsubmit = e => { e.preventDefault(); inspect(false); };
  $("inspectSample").onclick = () => { form.reset(); inspect(true); };
}
