'use strict';

function query(row) {
  if (!row || typeof row !== 'object' ||
      !['text', 'start', 'length'].every(k => Object.hasOwn(row, k))) {
    return {error: 'shape'};
  }
  const {text, start, length} = row;
  if (typeof text !== 'string' || /[\uD800-\uDFFF]/u.test(text)) return {error: 'text'};
  if (!Number.isInteger(start) || !Number.isInteger(length)) return {error: 'integer'};
  if (Math.max(Math.abs(start), Math.abs(length)) > 10000) return {error: 'range'};

  // SQLite counts Unicode code points up to the first NUL. Position zero
  // is one step before the first character. Clip after taking the interval.
  const chars = Array.from(text.split('\0', 1)[0]);
  const anchor = start < 0 ? chars.length + start : start - 1;
  const left = Math.max(0, anchor + Math.min(0, length));
  const right = Math.max(0, anchor + Math.max(0, length));
  return {output: chars.slice(left, right).join('')};
}

function parse(line) {
  // A fractional token can round to an integer in binary64. Keep the
  // distinction made by Python's JSON decoder using the original token.
  return JSON.parse(line, (_, value, context) =>
    typeof value === 'number' && /[.eE]/.test(context.source) ? NaN : value);
}

function respond(line) {
  const result = JSON.stringify(query(parse(line))).replace(':', ': ')
    .replace(/[\x7f-\uffff]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
  process.stdout.write(result + '\n');
}

// Only LF delimits records. U+2028 and U+2029 are valid inside JSON strings.
process.stdin.setEncoding('utf8');
let pending = '';
process.stdin.on('data', chunk => {
  const lines = (pending + chunk).split('\n');
  pending = lines.pop();
  for (const line of lines) respond(line);
});
process.stdin.on('end', () => { if (pending) respond(pending); });
