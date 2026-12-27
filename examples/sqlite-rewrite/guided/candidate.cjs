'use strict';

// Keep fractions distinct even if conversion to a JS number rounds to an integer.
function parseNumber(key, value, context) {
  if (typeof value === 'number' && /[.eE]/.test(context.source)) return NaN;
  return value;
}

function query(row) {
  if (row === null || typeof row !== 'object' || Array.isArray(row) ||
      !['text', 'start', 'length'].every(k => Object.hasOwn(row, k))) {
    return {error: 'shape'};
  }
  const {text, start, length} = row;
  if (typeof text !== 'string' || !text.isWellFormed()) return {error: 'text'};
  if (!Number.isInteger(start) || !Number.isInteger(length)) return {error: 'integer'};
  if (Math.max(Math.abs(start), Math.abs(length)) > 10000) return {error: 'range'};

  const chars = Array.from(text.split('\0', 1)[0]);
  // Compute both endpoints before clipping. Start zero is one slot before index 0.
  const anchor = start < 0 ? chars.length + start : start - 1;
  const end = anchor + length;
  const left = Math.max(0, Math.min(anchor, end));
  const right = Math.max(0, Math.max(anchor, end));
  return {output: chars.slice(left, right).join('')};
}

function respond(line) {
  const result = query(JSON.parse(line, parseNumber));
  // Mirror Python's ASCII escaping, including UTF-16 pairs for non-BMP characters.
  const json = JSON.stringify(result).replace('":', '": ')
    .replace(/[\x7f-\uffff]/g, ch => '\\u' + ch.charCodeAt(0).toString(16).padStart(4, '0'));
  process.stdout.write(json + '\n');
}

async function main() {
  let tail = '';
  for await (const chunk of process.stdin.setEncoding('utf8')) {
    const lines = (tail + chunk).split('\n');
    tail = lines.pop();
    for (const line of lines) respond(line);
  }
  if (tail) respond(tail);
}
main();
