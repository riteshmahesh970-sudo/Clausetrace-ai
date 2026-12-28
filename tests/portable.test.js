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
