// Copy beside @electric-sql/pglite@0.3.14 (PostgreSQL 17.5 in memory).
// With a slug argument, read inputs directly. Otherwise read {slug,input} rows.
import { createInterface } from 'node:readline';
import { PGlite } from '@electric-sql/pglite';

const queries = {
  'int4-remainder': ['dividend divisor', '$1::int4 % $2::int4'],
  'numeric-round': ['tenths', 'round($1::numeric / 10)::int'],
  'width-bucket': ['value bins', 'width_bucket($1::numeric, 0, 12, $2::int)'],
  'greatest-null': ['score floor_score', 'greatest(nullif($1::int, -99), $2::int)'],
  'null-distinct': ['a b', 'nullif($1::int, -99) IS DISTINCT FROM nullif($2::int, -99)'],
  'substring-length': ['start width', `length(substring(repeat('é', 16) FROM $1::int FOR $2::int))`],
  'array-position': ['needle start',
    'coalesce(array_position(ARRAY[7,NULL,7,8,NULL], nullif($1::int, 0), $2::int), 0)'],
  'jsonb-index': ['idx', `coalesce(('[5,null,9]'::jsonb -> $1::int)::text, 'missing')`],
  'date-bin': ['minute stride', `(extract(epoch FROM (
    date_bin(make_interval(mins => $2::int),
             timestamp '2000-01-01' + make_interval(mins => $1::int),
             timestamp '2000-01-01') - timestamp '2000-01-01'
  )) / 60)::int`],
  'series-count': ['start stop step',
    '(SELECT count(*)::int FROM generate_series($1::int, $2::int, $3::int))'],
  'range-contains': ['value bounds', 'int4range(2, 5, $2::text) @> $1::int'],
  'bpchar-equality': ['candidate fixed padding', `CASE WHEN $2::boolean
    THEN ($1::text || repeat(' ', $3::int))::char(4) = 'a'::char(4)
    ELSE ($1::text || repeat(' ', $3::int)) = 'a'::text END`],
  'split-part': ['first last field', `split_part($1::text || '::' || $2::text, ':', $3::int)`],
};

const db = new PGlite();
const selected = process.argv[2];
try {
  const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
  for await (const line of lines) {
    const row = JSON.parse(line);
    const { slug, input } = selected ? { slug: selected, input: row } : row;
    if (!Object.hasOwn(queries, slug)) throw new Error('Unknown PostgreSQL contract');
    const [names, expression] = queries[slug];
    const params = names.split(' ').map(k => input[k]);
    const { rows } = await db.query(`SELECT (${expression}) AS output`, params);
    console.log(JSON.stringify(rows[0]));
  }
} finally {
  await db.close();
}
