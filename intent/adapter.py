"""Run a trusted local implementation via a batch of UTF-8 JSON lines."""

import json
import math
import subprocess


class AdapterError(ValueError):
    """The adapter could not run or did not return a valid result."""


def _unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def _read_output(line: bytes) -> object:
    obj = json.loads(line.decode("utf-8"), object_pairs_hook=_unique_keys)
    if isinstance(obj, dict):
        if obj.keys() == {"error"} and isinstance(obj["error"], str):
            raise ValueError(f"adapter reported {obj['error']!r}")
        if obj.keys() == {"output"} and isinstance(obj["output"], (int, bool, str)):
            return obj["output"]
    raise ValueError('expected only "output" (integer, boolean or string) or "error" (string)')


def _diagnostic(stderr: bytes | None) -> str:
    detail = (stderr or b"").decode("utf-8", errors="replace").strip()
    return f"\nstderr: {detail[:2000]}" if detail else ""


def run_adapter(command: list[str], inputs: list[dict], *, timeout: float = 15.0) -> list[object]:
    """Send one flat input per line to a single process, preserving input order."""
    return _run(command, inputs, timeout, batch=False)


def run_batch(command: list[str], inputs: list[dict], *, timeout: float = 120) -> list[object]:
    """Multiplex private demo probes with a contract slug around each input."""
    return _run(command, inputs, timeout, batch=True)


def _run(command, inputs, timeout, batch):
    if not isinstance(command, list) or not command or not all(isinstance(s, str) for s in command):
        raise AdapterError("expected a nonempty command argument list")
    if not math.isfinite(timeout) or timeout <= 0:
        raise AdapterError("adapter timeout must be finite and positive")
    records = []
    for number, row in enumerate(inputs, 1):
        payload = row
        if batch:
            if (not isinstance(row, dict) or row.keys() != {"slug", "input"}
                    or not isinstance(row["slug"], str)):
                raise AdapterError(f"invalid batch item {number}")
            payload = row["input"]
        if not isinstance(payload, dict) or not all(
            isinstance(k, str) and isinstance(v, (int, bool, str)) for k, v in payload.items()
        ):
            raise AdapterError(f"input {number} must be a flat object of named scalar fields")
        records.append(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    try:
        proc = subprocess.run(command, input="".join(records).encode("utf-8"),
                              capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise AdapterError(f"adapter timed out after {timeout:g}s{_diagnostic(exc.stderr)}") from exc
    except (OSError, ValueError) as exc:
        raise AdapterError(f"cannot run adapter {command[0]!r}: {exc}") from exc

    extra = _diagnostic(proc.stderr)
    if proc.returncode:
        raise AdapterError(f"adapter exited with status {proc.returncode}{extra}")
    # Split only on LF. A Unicode line separator can be part of a JSON string.
    lines = proc.stdout.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    results = []
    for number, row in enumerate(inputs, 1):
        if number > len(lines):
            raise AdapterError(f"missing response on line {number} for input {row!r}{extra}")
        try:
            results.append(_read_output(lines[number - 1]))
        except (ValueError, RecursionError) as exc:
            raise AdapterError(f"adapter line {number} for input {row!r}: {exc}{extra}") from exc
    if len(lines) > len(inputs):
        raise AdapterError(f"extra response on line {len(inputs) + 1}{extra}")
    return results
