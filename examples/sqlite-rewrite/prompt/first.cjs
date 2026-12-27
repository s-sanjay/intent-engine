'use strict';
const readline = require('node:readline');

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

const input = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
input.on('line', line => {
  const result = JSON.stringify(query(parse(line))).replace(':', ': ')
    .replace(/[\x7f-\uffff]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
  process.stdout.write(result + '\n');
});
