'use strict';

const { createInterface } = require('node:readline');

function substr(text, start, length) {
  // SQLite TEXT ends at the first NUL. String iteration counts Unicode scalars.
  const nul = text.indexOf('\0');
  const chars = Array.from(nul === -1 ? text : text.slice(0, nul));

  // The zero start lies just before the first scalar. Resolve both endpoints
  // before clipping so that out-of-range positions consume length as well.
  const anchor = start < 0 ? chars.length + start : start - 1;
  const other = anchor + length;
  const left = Math.max(0, Math.min(anchor, other));
  const right = Math.max(0, Math.max(anchor, other));
  return chars.slice(left, right).join('');
}

module.exports = substr;

if (require.main === module) {
  const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
  lines.on('line', line => {
    const { text, start, length } = JSON.parse(line);
    const result = JSON.stringify({ output: substr(text, start, length) });
    // Keep the output line intact for readers that split on Unicode line breaks.
    console.log(result.replace(/[\u0085\u2028\u2029]/g, c =>
      '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')));
  });
}
