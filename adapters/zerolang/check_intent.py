"""Show how an implementation can satisfy a spec that disagrees with SQLite."""
import json
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def sqlite_cases():
    """Ask SQLite's writer for each supported size, independently of the decoder."""
    cases = []
    for exponent in range(9, 17):
        size = 1 << exponent
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(f"PRAGMA page_size = {size}")
            db.execute("CREATE TABLE t(i)")
            actual, = db.execute("PRAGMA page_size").fetchone()
            field = db.serialize()[16:18]
        if actual != size or len(field) != 2:
            raise RuntimeError(f"SQLite could not create a {size}-byte page")
        cases.append({"name": field.hex(), "inputs": {"hi": field[0], "lo": field[1]},
                      "expected": {"size": actual}})
    return cases


def zero(*args, success=True):
    run = subprocess.run(["zero", "--experimental=prove", *args], cwd=HERE,
                         text=True, capture_output=True, timeout=60)
    if run.returncode != (0 if success else 1):
        raise RuntimeError(run.stderr or run.stdout[:500])
    result = json.loads(run.stdout)
    if result["ok"] is not success:
        raise RuntimeError(result)
    return result


def change_once(source, target, old, new):
    text = source.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError(f"Expected one {old!r} in {source.name}. Review the control.")
    target.write_text(text.replace(old, new), encoding="utf-8")


def main(folder):
    cases = folder / "cases.json"
    cases.write_text(json.dumps({"cases": sqlite_cases()}), encoding="utf-8")
    code, spec = HERE / "page_size.hex", HERE / "spec.json"
    wrong_code, wrong_spec = folder / "changed.hex", folder / "changed.json"
    # Only change the return value for the special encoding 00 01.
    change_once(code, wrong_code, "b8 00 00 01 00    ; big: mov eax, 65536",
                "b8 01 00 00 00    ; big: mov eax, 1")
    change_once(spec, wrong_spec, '"v": 65536', '"v": 1')

    for program, rule, expected in [(code, spec, "PROVED"), (wrong_code, spec, "REFUTED"),
                                    (wrong_code, wrong_spec, "PROVED")]:
        proof = zero("prove", "--hex", program, "--spec", rule, "--hints", "hints.json",
                     "--solver", "z3", "--no-cache", success=expected == "PROVED")
        if proof["verdict"] != expected:
            raise RuntimeError(proof["verdict"])
        print(f"{program.name} vs {rule.name}   {expected}")

    for rule, failures in [(spec, []), (wrong_spec, ["0001"])]:
        result = zero("spec-eval", "--spec", rule, "--cases", cases, success=not failures)
        failed = [c["name"] for c in result["cases"] if not c["ok"]]
        if result["total"] != 8 or failed != failures:
            raise RuntimeError(result)
        print(f"{rule.name} vs SQLite {sqlite3.sqlite_version}   {result['passed']}/8 matched")
        if failed:
            print("  00 01 encodes 65,536 bytes. The changed spec requires 1.")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        main(Path(directory))
