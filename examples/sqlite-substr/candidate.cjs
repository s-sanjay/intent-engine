'use strict';

const { once } = require('node:events');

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

function processLine(line) {
  const { text, start, length } = JSON.parse(line);
  const result = JSON.stringify({ output: substr(text, start, length) });
  // Keep the output intact for readers that split on Unicode line breaks.
  return result.replace(/[\u0085\u2028\u2029]/g, c =>
    '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')) + '\n';
}

async function main() {
  // Node readline can split valid JSON strings at literal U+2028 or U+2029.
  // Delimit records only on LF. JSON.parse accepts a trailing CR.
  let partial = '';
  for await (const chunk of process.stdin.setEncoding('utf8')) {
    const lines = chunk.split('\n');
    lines[0] = partial + lines[0];
    partial = lines.pop();
    for (const line of lines) {
      if (!process.stdout.write(processLine(line))) await once(process.stdout, 'drain');
    }
  }
  if (partial) process.stdout.write(processLine(partial));
}

if (require.main === module) main();
