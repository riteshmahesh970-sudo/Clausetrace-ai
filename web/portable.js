// Runs inside the offline page, with no package, storage or network dependencies.
"use strict";
const Portable = (() => {
  const labels = [
    ["Minimum CGPA", /\bcgpa\b/i],
    ["Application deadline", /\b(?:application deadline|apply by|applications? close)\b/i],
    ["Salary", /\bsalary\b/i],
    ["Remote work", /\b(?:remote work|work(?:ing)? (?:remotely|from home))\b/i],
    ["Outside employment", /\b(?:outside employment|secondary employment|second job)\b/i],
    ["AI tool use", /\bai tools?\b/i],
    ["Meeting recording", /\b(?:record(?:ing)? meetings|meeting recordings?)\b/i],
    ["Stipend", /\bstipend\b/i],
    ["Application fee", /\bapplication fee\b/i],
    ["Attendance", /\battendance\b/i],
    ["Notice period", /\bnotice period\b/i],
    ["Payment terms", /\bpayment (?:terms?|due|is due)\b/i],
    ["Duration", /\b(?:duration|internship lasts)\b/i],
    ["Probation", /\bprobation(?:ary)? period\b/i],
    ["Refund window", /\brefund (?:window|period)\b/i],
    ["Data retention", /\bdata retention\b/i],
    ["Security deposit", /\bsecurity deposit\b/i],
  ];
  function labelFor(text) {
    const explicit = text.match(/^([^:\d]{1,55}?)\s*:\s*\S/u);
    if (explicit) return explicit[1].trim();
    const matched = labels.filter(([, rule]) => rule.test(text));
    return matched.length === 1 ? matched[0][0] : "";
  }
  function linesOf(input) {
    if (!input.trim()) throw Error("Add text for both documents.");
    if (input.length > 64000 || input.includes("\0"))
      throw Error("Use readable text up to 64,000 characters per document.");
    const lines = input.split(/\r\n?|\n/);
    if (lines.length > 500) throw Error("Use up to 500 lines per document.");
    return lines;
  }
  function compare(a, b) {
    const items = new Map();
    for (const [side, input] of [["a", a], ["b", b]]) {
      linesOf(input).forEach((original, i) => {
        const text = original.trim().replace(/\s+/gu, " ");
        if (!text) return;
        const label = labelFor(text);
        const key = label ? "field/" + label.toLowerCase() : "text/" + text;
        if (!items.has(key)) items.set(key, { label: label || "Unlabelled text", a: [], b: [] });
        items.get(key)[side].push({ line: i + 1, text });
      });
    }
    const values = (rows) => JSON.stringify(rows.map((row) => row.text).sort());
    return [...items.values()].map((item) => ({
      ...item,
      status: !item.a.length ? "Only in B" : !item.b.length ? "Only in A" :
        values(item.a) === values(item.b) ? "Same wording" : "Wording differs",
    })).sort((a, b) => Number(a.status === "Same wording") - Number(b.status === "Same wording"));
  }
  function identical(a, b) {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  }

  function highlight(original, copy) {
    let count = 0;
    for (let i = 0; i < copy.length; i += 4) {
      if (Math.abs(original[i] - copy[i]) >= 24 ||
          Math.abs(original[i + 1] - copy[i + 1]) >= 24 ||
          Math.abs(original[i + 2] - copy[i + 2]) >= 24) {
        copy[i] = 213;
        copy[i + 1] = 31;
        copy[i + 2] = 69;
        count++;
      } else {
        const grey = Math.round((copy[i] + copy[i + 1] + copy[i + 2]) / 3);
        copy[i] = copy[i + 1] = copy[i + 2] = grey;
      }
    }
    return count;
  }

  // Bound the image dimensions before asking the browser to decode pixels.
  function dimensions(bytes) {
    if (bytes.length < 24) return;
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (view.getUint32(0) === 0x89504e47 && view.getUint32(4) === 0x0d0a1a0a)
      return [view.getUint32(16), view.getUint32(20)];
    if (view.getUint16(0) !== 0xffd8) return;
    let pos = 2;
    while (pos + 8 < bytes.length && bytes[pos] === 0xff) {
      const marker = bytes[pos + 1], size = view.getUint16(pos + 2);
      if (size < 2 || marker === 0xda || pos + 2 + size > bytes.length) return;
      if ([0xc0, 0xc1, 0xc2].includes(marker) && size >= 8)
        return [view.getUint16(pos + 7), view.getUint16(pos + 5)];
      pos += 2 + size;
    }
  }
  return { linesOf, compare, identical, highlight, dimensions };
})();

if (typeof module !== "undefined") module.exports = Portable;
if (typeof document !== "undefined") {
  const el = (id) => document.getElementById(id);
  const tabs = [...document.querySelectorAll("[data-tab]")];
  const panels = [...document.querySelectorAll("[data-panel]")];
  function selectField(index) {
    tabs.forEach((tab, n) => {
      tab.setAttribute("aria-current", String(index === n));
      panels[n].hidden = index !== n;
    });
  }
  tabs.forEach((tab, i) => tab.addEventListener("click", (event) => {
    event.preventDefault();
    selectField(i);
  }));
  const initial = tabs.findIndex((tab) => tab.hash === location.hash);
  selectField(initial >= 0 ? initial : 1);
  function setView(personal, binary = false) {
    el('binary').hidden = !binary;
    el('match').setAttribute('aria-pressed', String(binary));
    el("own").hidden = !personal;
    el("sample").hidden = personal || binary;
    el("try").setAttribute("aria-pressed", String(personal));
    el("case").setAttribute("aria-pressed", String(!personal && !binary));
  }
  el("try").onclick = () => setView(true);
  el("case").onclick = () => setView(false);
  el("match").onclick = () => setView(false, true);
  setView(location.hash === "#compare", location.hash === "#files");

  let report = [];
  function clearResults() {
    report = [];
    el("filter").value = "";
    el("message").textContent = "";
    el("results").replaceChildren();
    el("findings").hidden = true;
  }
  const blocked = new Set();
  for (const id of ["a", "b"]) {
    const input = el(id);
    const fileInput = el("file-" + id);
    const status = (message) => {
      if (message) blocked.add(id);
      else blocked.delete(id);
      el("status-" + id).textContent = message;
      el("compare").disabled = blocked.size > 0;
    };
    const refresh = () => {
      clearResults();
      status("");
      el("length-" + id).textContent = input.value.length.toLocaleString() + " characters";
    };
    let edit = 0;
    input.oninput = () => { edit++; refresh(); };
    el("pick-" + id).onclick = () => fileInput.click();
    fileInput.onchange = async () => {
      const file = fileInput.files[0];
      fileInput.value = "";
      if (!file) return;
      const n = ++edit;
      clearResults();
      status("Reading document " + id.toUpperCase() + "…");
      try {
        if (file.size > 256000 || !/\.(txt|md)$/i.test(file.name)) throw Error();
        const text = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
        if (edit !== n) return;
        Portable.linesOf(text);
        input.value = text;
        refresh();
      } catch {
        if (edit === n) status("Document " + id.toUpperCase() +
          " was not replaced. Choose a nonempty UTF-8 TXT or MD file (up to 500 lines and 64,000 characters) or edit the text to continue.");
      }
    };
  }
  function put(parent, tag, text, cls = "") {
    const node = document.createElement(tag);
    node.className = cls;
    if (text !== null) node.textContent = text;
    parent.append(node);
    return node;
  }
  function render() {
    const list = el("results");
    list.replaceChildren();
    const changed = report.filter((item) => item.status !== "Same wording");
    el("count").textContent = changed.length + " of " + report.length +
      (report.length === 1 ? " group differs" : " groups differ");
    const filter = el("filter").value.trim().toLowerCase();
    const visible = (el("changes").checked ? changed : report).filter(item =>
      [item.label, ...item.a.map(r => r.text), ...item.b.map(r => r.text)].some(t => t.toLowerCase().includes(filter)));
    if (!visible.length) put(list, "p", filter ? "No matching lines in this view." : "All groups use the same wording. This does not verify the facts.");
    for (const item of visible) {
      const block = put(list, "article", null, "result");
      const line = put(block, "div", null, "line");
      put(line, "h3", item.label);
      put(line, "span", item.status, item.status === "Same wording" ? "aligned" : "different");
      const pair = put(block, "div", null, "pair");
      for (const side of ["a", "b"]) {
        const col = put(pair, "div", null, "quote");
        put(col, "b", "Document " + side.toUpperCase());
        if (!item[side].length) put(col, "p", "No paired line");
        for (const row of item[side]) {
          put(col, "small", "Line " + row.line);
          put(col, "p", row.text);
        }
      }
    }
    el("findings").hidden = false;
  }
  el("changes").onchange = render;
  el("filter").oninput = render;
  function compare() {
    clearResults();
    try {
      report = Portable.compare(el("a").value, el("b").value);
      render();
      el("count").focus({ preventScroll: true });
      el("findings").scrollIntoView({ block: "start" });
    } catch (error) {
      el("message").textContent = error.message;
    }
  }
  el("compare").onclick = compare;
  function fill(a, b) {
    for (const [id, text] of [["a", a], ["b", b]]) {
      el(id).value = text;
      el(id).oninput();
    }
  }
  el("example").onclick = () => {
    if ((el("a").value || el("b").value) && !confirm("Replace both texts with examples?")) return;
    fill("Minimum CGPA: 7.5\nNotice period: twenty-one days\nCity: Bengaluru",
         "Minimum CGPA: 7.0\nNotice period: 1 day\nCity: Bengaluru");
    compare();
  };
  el("erase").onclick = () => {
    fill("", "");
    el("changes").checked = true;
    el("a").focus();
  };
  el("print").onclick = () => window.print();
}

if (typeof document !== "undefined") {
  const form = document.getElementById("binaryForm");
  const output = document.getElementById("binaryOutput");
  let version = 0;
  function line(tag, text, parent = output) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }
  function reset() {
    version++;
    output.replaceChildren();
  }
  form.onchange = form.onreset = reset;
  async function fingerprint(bytes) {
    if (!globalThis.crypto?.subtle) return "";
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
  }
  async function canvasFor(file) {
    const image = await createImageBitmap(file);
    try {
      const canvas = document.createElement("canvas");
      const scale = Math.min(1, 1024 / Math.max(image.width, image.height));
      canvas.width = Math.max(1, Math.round(image.width * scale));
      canvas.height = Math.max(1, Math.round(image.height * scale));
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
      return {canvas, ctx, pixels: ctx.getImageData(0, 0, canvas.width, canvas.height)};
    } finally { image.close(); }
  }
  form.onsubmit = async event => {
    event.preventDefault();
    reset();
    const run = version;
    const files = ["original", "copy"].map(id => document.getElementById(id).files[0]);
    if (files.some(f => !f || !f.size || f.size > 12582912)) {
      line("p", "Choose two nonempty files up to 12 MiB each.");
      return;
    }
    line("p", "Comparing on this device…");
    try {
      const bytes = await Promise.all(files.map(async f => new Uint8Array(await f.arrayBuffer())));
      const hashes = await Promise.all(bytes.map(f => fingerprint(f).catch(() => "")));
      if (run !== version) return;
      const equal = Portable.identical(...bytes);
      output.replaceChildren();
      const card = line("article", "", output);
      line("h2", equal ? "Identical file bytes" : "File bytes differ", card);
      files.forEach((file, i) => {
        line("b", (i ? "B · " : "A · ") + file.name, card);
        line("p", file.size.toLocaleString() + " bytes", card);
        if (hashes[i]) line("code", "SHA-256 " + hashes[i], card);
      });
      if (equal) return;
      const dims = bytes.map(Portable.dimensions);
      if (dims.some(d => !d || !d[0] || !d[1] || d[0] * d[1] > 12000000 || Math.max(...d) > 16000)) {
        line("p", "Byte comparison only. Image previews require two supported JPEGs or PNGs up to 12 megapixels.", card);
        return;
      }
      if (dims[0].join() !== dims[1].join()) {
        line("p", "The image dimensions differ. Pixel comparison skipped.", card);
        return;
      }
      const a = await canvasFor(files[0]);
      if (run !== version) return;
      const b = await canvasFor(files[1]);
      if (run !== version) return;
      if (a.canvas.width !== b.canvas.width || a.canvas.height !== b.canvas.height) {
        line("p", "Image orientations differ. Pixel comparison skipped.", card);
        return;
      }
      const count = Portable.highlight(a.pixels.data, b.pixels.data);
      line("h3", count.toLocaleString() + (count === 1 ? " preview pixel" : " preview pixels") + " above threshold", card);
      line("p", "Red marks visible differences on white after resizing to at most 1,024 pixels per edge. A channel must differ by at least 24 levels. Compression can change pixels and small edits can disappear.", card);
      if (count) {
        b.ctx.putImageData(b.pixels, 0, 0);
        b.canvas.setAttribute("aria-label", "Revision with changed pixels in red");
        card.append(b.canvas);
      }
    } catch {
      if (version === run) line("p", "Could not read the files or render the preview in this browser. Try a smaller copy.");
    }
  };
}
