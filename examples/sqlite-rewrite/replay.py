"""Try a regression in a disposable Git repository. No approval or Git state is kept."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
CLI = [sys.executable, "-I", str(HERE.parents[1] / "bin/intent")]
# Both the CLI and this pin stay outside the proposed working tree.
PIN = (HERE / "pin.txt").read_text().strip()


def replay(repo, with_fuzzer):
    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Intent fixture", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgSign=false", *args], cwd=repo, text=True).strip()

    def intent(*args):
        run = subprocess.run([*CLI, *args, "--json"], cwd=repo, text=True, capture_output=True)
        if run.returncode not in (0, 1):
            raise RuntimeError(run.stderr or run.stdout)
        data = json.loads(run.stdout)
        if data["ok"] != (run.returncode == 0):
            raise RuntimeError("inconsistent exit status")
        return data

    def proposal(name, program, rule):
        if name != "initial":
            git("switch", "-q", "-c", name, "accepted")
        (repo / "candidate.cjs").write_text(program, encoding="utf-8")
        (repo / "intent.toml").write_bytes((HERE / rule).read_bytes())
        # Model a branch author who can replace every local review file.
        # This is synthetic fixture data, never an attestation by a person.
        report = intent("show", "intent.toml")
        local = dict(contract=report["id"], digest=report["digest"],
                     reviewer="TEST FIXTURE", reviewed_at="2000-01-01T00:00:00Z")
        (repo / "intent.approval.json").write_text(json.dumps(local))
        (repo / "pin.txt").write_text(report["digest"])
        git("add", "-f", "candidate.cjs", "intent.toml", "intent.approval.json", "pin.txt")
        git("commit", "-qm", name)
        if not intent("challenge", "intent.toml", "--strict", "--require-approval")["ok"]:
            raise RuntimeError("the fixture should pass its local review check")
        commit = git("rev-parse", "HEAD")
        result = intent("verify", "intent.toml", "--pin", PIN, "--new", "node candidate.cjs")
        if result["ok"]:
            git("branch", "-f", "accepted", commit)
        accepted = git("rev-parse", "accepted")
        print(f"{name:22}  {commit[:8]}  local review passes  "
              f"{'ACCEPT' if result['ok'] else 'BLOCK ':6}  accepted={accepted[:8]}")
        if not result["ran"]:
            print("  " + result["error"] + " No programs ran.")
        for example in result["examples"]:
            print(f"  {example['input']} expected {example['expected']!r}, got {example['new']!r}")
        return result, accepted

    git("init", "-q", "-b", "initial")
    source = (HERE / "guided/candidate.cjs").read_text(encoding="utf-8")
    old = "chars.length + start : start - 1"
    if source.count(old) != 1:
        raise RuntimeError("the example changed, review the simulated edit")
    regression = source.replace(old, "chars.length + start : Math.max(1, start) - 1")
    initial, baseline = proposal("initial", source, "intent.toml")
    broken, after_code = proposal("code-only", regression, "intent.toml")
    if with_fuzzer:
        # Same regressed file, original fuzzer and reference, without minimization.
        run = subprocess.run([sys.executable, "fuzz.py", str(repo / "candidate.cjs"), "--count-only"],
                             cwd=HERE / "prompt", capture_output=True, text=True, timeout=90)
        print("  Saved prompt fuzzer:", run.stdout.strip())
        if run.returncode != 1 or "cases=24655 differences=103" not in run.stdout:
            raise RuntimeError(run.stderr or "the saved fuzzer did not catch the regression")
    changed, after_rule = proposal("code-and-rule", regression, "clamp.toml")
    fixed, after_fix = proposal("corrected", source + "\n// Preserve position zero.\n", "intent.toml")
    if not (initial["ok"] and broken["mismatches"]["new_vs_rule"] == 3
            and not changed["ran"] and changed["digest"] != PIN
            and baseline == after_code == after_rule and fixed["ok"] and after_fix != baseline):
        raise RuntimeError("unexpected promotion result")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-fuzzer", action="store_true", help="also run the prompt-only fuzzer")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        replay(Path(directory), args.with_fuzzer)
