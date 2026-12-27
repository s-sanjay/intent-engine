"""Run named SQL probes against the SQLite library linked to Python.

Usage: python3 adapters/more_sqlite.py not-in
Each JSON line supplies query parameters. No contract expressions are imported.
"""

import argparse
import json
import sqlite3
import sys

QUERIES = {
    "integer-division": "SELECT :dividend / :divisor",
    "integer-overflow": "SELECT typeof(:base + :delta)",
    "not-in": """
        WITH rhs(x) AS (
            SELECT 2 WHERE :include_two
            UNION ALL SELECT NULL WHERE :include_null
        )
        SELECT CASE (nullif(:value, -1) NOT IN (SELECT x FROM rhs))
                 WHEN 1 THEN 'true' WHEN 0 THEN 'false' ELSE 'unknown' END
    """,
    "cast-exponent": "SELECT CAST(:mantissa || 'e' || :exponent AS INTEGER)",
    "text-length": """
        SELECT length(:prefix || CASE WHEN :cut THEN char(0) ELSE '' END || '🌍!')
    """,
    "like-fold": "SELECT :text LIKE :pattern",
    "substring": "SELECT length(substr('Aé😀B', :start, :span))",
    "round-halves": "SELECT CAST(round(:halves / 2.0) AS INTEGER)",
    "limit-offset": """
        WITH rows(x) AS (VALUES (1), (2), (3), (4), (5))
        SELECT count(*) FROM (SELECT x FROM rows ORDER BY x LIMIT :cap OFFSET :skip)
    """,
    "count-distinct": """
        WITH rows(x) AS (VALUES (nullif(:a, -1)), (nullif(:b, -1)), (nullif(:c, -1)))
        SELECT count(DISTINCT x) FROM rows
    """,
    "weekday": """
        SELECT CAST(strftime('%d', '2024-01-01', :days || ' days',
                             'weekday ' || :target) AS INTEGER)
    """,
    "window-rank": """
        WITH scores(x) AS (VALUES (:a), (:b), (:probe)),
        ranks AS (SELECT x, rank() OVER (ORDER BY x) AS pos FROM scores)
        SELECT pos FROM ranks WHERE x = :probe LIMIT 1
    """,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", choices=QUERIES)
    args = parser.parse_args()
    sql = QUERIES[args.probe]
    db = sqlite3.connect(":memory:")
    try:
        for line in sys.stdin.buffer:
            try:
                row = json.loads(line)
                if type(row) is not dict:
                    raise ValueError
                value = db.execute(sql, row).fetchone()[0]
                if type(value) not in (int, str):
                    raise ValueError
                response = {"output": value}
            except (sqlite3.Error, ValueError, OverflowError, RecursionError):
                response = {"error": "invalid SQLite probe input or result"}
            print(json.dumps(response, separators=(",", ":")))
    finally:
        db.close()


if __name__ == "__main__":
    main()
