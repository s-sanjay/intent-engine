// Run a copy beside @electric-sql/pglite@0.3.14. Its in-memory engine is
// PostgreSQL 17.5 (Wasm), independently checking the contract based on 17.0.
import { createInterface } from 'node:readline';
import { PGlite } from '@electric-sql/pglite';

const db = new PGlite();
try {
  const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
  for await (const line of lines) {
    const { dividend, divisor } = JSON.parse(line);
    const { rows } = await db.query(
      'SELECT $1::int4 % $2::int4 AS output', [dividend, divisor]
    );
    console.log(JSON.stringify(rows[0]));
  }
} finally {
  await db.close();
}
