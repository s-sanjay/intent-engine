"""SQLite reference for the JSON Lines adapter protocol."""
import json
import sqlite3
import sys

db = sqlite3.connect(":memory:")
for line in sys.stdin.buffer:
    case = json.loads(line)
    params = (case["text"], case["start"], case["length"])
    (value,) = db.execute("SELECT substr(?, ?, ?)", params).fetchone()
    print(json.dumps({"output": value}))
