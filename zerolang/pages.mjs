// Run the reviewed, pinned 12-byte pure leaf in its one-function Wasm module.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";

const dir = process.argv[2];
const read = file => readFileSync(join(dir, file));
const report = JSON.parse(read("audit/report.json"));
const first = report.cases[0].inputs.delta;
const { instance } = await WebAssembly.instantiate(read("module.wasm"));
const pages = instance.exports.leaf_pages_for_bytes;
const reference = n => Math.ceil(n / 65536);
assert.equal(first, 2 ** 32 - 65536 + 1);
assert.equal(pages(first - 1), reference(first - 1));
let mismatches = 0;
for (let n = first; n < 2 ** 32; ++n) {
  if (pages(n) === 0 && reference(n) === 65536) ++mismatches;
}
assert.equal(mismatches, 65535);
const result = { first, previous: pages(first - 1), actual: pages(first),
                 expected: reference(first), through: 2 ** 32 - 1, mismatches };
console.log("Wasm replay", JSON.stringify(result));
writeFileSync(join(dir, "execution.json"), JSON.stringify(result, null, 2) + "\n");
