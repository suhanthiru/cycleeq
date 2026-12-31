const assert = require("node:assert/strict");
const fs = require("node:fs");
const createReplay = require("./runtime.js");
const { wasm, variants, cases } = JSON.parse(fs.readFileSync(0, "utf8"));
const replay = createReplay(Buffer.from(wasm, "base64"), variants);
let samples = 0;
for (const { trace, variant, window } of cases) {
  const frames = trace.map((row) => row.input);
  assert.deepEqual(replay(frames, window, variant), trace);
  samples += frames.length;
}
for (const size of [-1, 0, 2.1, 101, 2 ** 32 + 5])
  assert.throws(() => replay([], size, "register"));
assert.throws(() => replay([], 5, "fake"));
for (const bad of [
  { stamp: 5 },
  { stamp: 0 },
  { seq: -1 },
  { seq: 2 ** 32 },
  { missing: 1 },
]) {
  assert.throws(() =>
    replay([{ seq: 0, stamp: 4, missing: false, ...bad }], 5, "register"),
  );
}
console.log(
  "WebAssembly matched Python on",
  cases.length,
  "traces and",
  samples,
  "ticks.",
);
