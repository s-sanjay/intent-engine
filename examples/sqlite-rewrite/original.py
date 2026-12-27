"""The reference for the port. SQLite supplies the substring behavior."""
import json
import sqlite3
import sys

db = sqlite3.connect(":memory:")


def query(row):
    if not isinstance(row, dict) or not {"text", "start", "length"} <= row.keys():
        return {"error": "shape"}
    text, start, length = (row[key] for key in ("text", "start", "length"))
    if not isinstance(text, str) or any(0xD800 <= ord(ch) <= 0xDFFF for ch in text):
        return {"error": "text"}
    if type(start) is not int or type(length) is not int:
        return {"error": "integer"}
    if max(abs(start), abs(length)) > 10000:
        return {"error": "range"}
    value, = db.execute("SELECT substr(?, ?, ?)", (text, start, length)).fetchone()
    return {"output": value}


if __name__ == "__main__":
    for line in sys.stdin.buffer:
        print(json.dumps(query(json.loads(line))))
