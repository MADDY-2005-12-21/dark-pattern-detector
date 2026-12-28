// Run: node --test extension/tests/util.test.js   (Node 18+; no dependencies)
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

// util.js expects a browser; give it the minimum it touches at load time.
global.window = global;
global.document = { addEventListener() {} };
global.CSS = { escape: (s) => s };
eval(fs.readFileSync(path.join(__dirname, "../modules/util.js"), "utf8"));
const { parseTimerText: P, parseMoney, moneyIn } = window.DPD;

test("HH:MM:SS and MM:SS timers", () => {
  assert.strictEqual(P("Offer ends in 02:15:30", false), 2 * 3600 + 15 * 60 + 30);
  assert.strictEqual(P("00:40", true), 40);
  assert.strictEqual(P("01 : 00", true), 60);
});
test("two-part times need timer context (avoids clock times)", () => {
  assert.strictEqual(P("Open until 10:30", false), null);
  assert.strictEqual(P("Delivery by 10:30 AM", true), null);
});
test("d/h/m/s formats", () => {
  assert.strictEqual(P("1d 02h 03m", false), 86400 + 7200 + 180);
  assert.strictEqual(P("5m 20s left", true), 320);
});
test("non-timers return null", () => {
  assert.strictEqual(P("Price 499", true), null);
  assert.strictEqual(P("", true), null);
});
test("money parsing", () => {
  assert.strictEqual(parseMoney("₹1,299.50"), 1299.5);
  assert.deepStrictEqual(moneyIn("Was ₹999 now ₹499"), [999, 499]);
  assert.deepStrictEqual(moneyIn("no price here"), []);
});
