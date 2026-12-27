"""Eight actual SQLite header encodings plus the local policy for invalid pairs."""
import json
import sqlite3
import sys

table = {}
for exponent in range(9, 17):
    size = 1 << exponent
    db = sqlite3.connect(":memory:")
    try:
        db.execute(f"PRAGMA page_size = {size}")
        db.execute("CREATE TABLE t(id INTEGER PRIMARY KEY)")
        if db.execute("PRAGMA page_size").fetchone() != (size,):
            raise RuntimeError(f"SQLite cannot create a {size}-byte page")
        table[tuple(db.serialize()[16:18])] = size
    finally:
        db.close()
if len(table) != 8:
    raise RuntimeError("expected eight distinct SQLite header encodings")
for line in sys.stdin:
    row = json.loads(line)
    print(json.dumps({"output": table.get((row["hi"], row["lo"]), 0)}))
