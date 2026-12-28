// Optional offline regression suite: node --test tests/portable.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const {compare} = require("../web/portable.js");

test("keep both source lines and distinguish missing labels", () => {
  const result = compare("City: Mysuru\nFee: 10", "Fee: 20\nDate: May");
  assert.deepEqual(result.map((r) => r.status), ["Only in A", "Wording differs", "Only in B"]);
  assert.equal(result[1].a[0].line, 2);
  assert.equal(result[1].b[0].line, 1);
});
test("do not collapse numbers, currencies, or duplicate lines", () => {
  assert.equal(compare("Fee: ₹10", "Fee: $10")[0].status, "Wording differs");
  assert.equal(compare("Notice period is twenty-one days.", "Notice period is 1 day.")[0].status,
    "Wording differs");
  assert.equal(compare("one\none", "one")[0].status, "Wording differs");
});
test("ignore extra whitespace and moves", () => {
  const rows = compare("Hello    world\r\nCity: Pune", "City: Pune\nHello world");
  assert.ok(rows.every((r) => r.status === "Same wording"));
});
test("reject empty inputs, binary content and oversized documents", () => {
  for (const x of ["   ", "x\0a", "x".repeat(64001), "hello\n".repeat(500)])
    assert.throws(() => compare("document", x));
});

const {identical, dimensions, highlight} = require("../web/portable.js");
test("file check compares all bytes and does not assume equal lengths", () => {
  const a = new Uint8Array([1,2]);
  assert.equal(identical(a, new Uint8Array([1,2])), true);
  assert.equal(identical(a, new Uint8Array([1,2,3])), false);
  assert.equal(identical(a, new Uint8Array([1,3])), false);
});
test("mark the exact channel threshold and retain alpha", () => {
  const pixels = new Uint8Array([23,0,0,255,0,24,0,255]);
  assert.equal(highlight(new Uint8Array(8), pixels), 1);
  assert.deepEqual([...pixels], [8,8,8,255,213,31,69,255]);
});
test("skip unknown and incomplete image headers", () => {
  assert.equal(dimensions(new Uint8Array([255,216])), undefined);
  assert.equal(dimensions(new Uint8Array(40)), undefined);
});
test("pair work arrangements with different words and preserve lines", () => {
  const items = compare("Remote work is allowed.", "Staff may not work from home.");
  assert.equal(items[0].label, "Remote work");
  assert.equal(items[0].status, "Wording differs");
});
