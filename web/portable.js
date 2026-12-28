// Runs inside the offline page, with no package, storage or network dependencies.
"use strict";
const Portable = (() => {
  const labels = [
    ["Minimum CGPA", /\bcgpa\b/i],
    ["Application deadline", /\b(?:application deadline|apply by|applications? close)\b/i],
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
  function compare(a, b) {
    const items = new Map();
    for (const [side, input] of [["a", a], ["b", b]]) {
      if (!input.trim()) throw Error("Add text for both documents.");
      if (input.length > 64000 || input.includes("\0"))
        throw Error("Use readable text up to 64,000 characters per document.");
      const lines = input.split(/\r\n?|\n/);
      if (lines.length > 500) throw Error("Use up to 500 lines per document.");
      lines.forEach((original, i) => {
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
  return { compare };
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
  function setView(personal) {
    el("own").hidden = !personal;
    el("sample").hidden = personal;
    el("try").setAttribute("aria-pressed", String(personal));
    el("case").setAttribute("aria-pressed", String(!personal));
  }
  el("try").onclick = () => setView(true);
  el("case").onclick = () => setView(false);
  setView(location.hash === "#compare");

  let report = [];
  function clearResults() {
    report = [];
    el("message").textContent = "";
    el("results").replaceChildren();
    el("findings").hidden = true;
  }
  for (const id of ["a", "b"]) {
    const input = el(id);
    const fileInput = el("file-" + id);
    const refresh = () => {
      clearResults();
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
      try {
        if (file.size > 256000 || !/\.(txt|md)$/i.test(file.name)) throw Error();
        const text = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
        if (text.length > 64000 || text.includes("\0")) throw Error();
        if (edit !== n) return;
        input.value = text;
        refresh();
      } catch {
        if (edit === n) el("message").textContent =
          "Choose a UTF-8 TXT or Markdown file up to 64,000 characters.";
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
    const visible = el("changes").checked ? changed : report;
    if (!visible.length) put(list, "p", "All groups use the same wording. This does not verify the facts.");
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
