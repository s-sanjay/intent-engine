"""Check the repository's Codex skills without a login or a model request."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

from intent import __version__

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / ".agents"
TASKS = {"understand", "encode", "rewrite", "review", "challenge", "zero-intent"}


def read(path):
    return path.read_text(encoding="utf-8")


class CodexTests(unittest.TestCase):
    def test_plugin_layout(self):
        market = json.loads(read(PLUGIN / "plugins/marketplace.json"))
        self.assertEqual(market["name"], "intent-engine")
        entry, = market["plugins"]
        self.assertEqual(entry["source"], {"source": "local", "path": "./.agents"})
        manifest = json.loads(read(PLUGIN / ".codex-plugin/plugin.json"))
        self.assertEqual(manifest["version"], __version__)
        self.assertEqual(entry["name"], manifest["name"])
        self.assertEqual(manifest["name"], "intent")
        for icon in ("composerIcon", "logo"):
            ElementTree.parse(PLUGIN / manifest["interface"][icon])
        skills = PLUGIN / manifest["skills"]
        self.assertEqual({d.name for d in skills.iterdir() if d.is_dir()}, TASKS)
        for name in TASKS:
            directory = skills / name
            instructions = read(directory / "SKILL.md")
            self.assertTrue(instructions.startswith(f"---\nname: {name}\ndescription: "))
            self.assertIn("\n---\n", instructions[4:])
            for link in re.findall(r"\]\(([^)]+)\)", instructions):
                destination = (directory / link).resolve()
                self.assertTrue(destination.is_relative_to(PLUGIN) and destination.is_file(), link)
            for path in (directory / "agents/openai.yaml", ROOT / "docs/codex.md"):
                self.assertIn(f"$intent:{name}", read(path))
        readme = read(ROOT / "README.md")
        self.assertIn("$intent:zero-intent", readme)
        self.assertIn("docs/codex.md#review-a-proved-zerolang-spec", readme)
        self.assertIn("https://s-sanjay.github.io/intent-engine/the-missing-dots/", readme)
        self.assertIn("$intent:challenge", readme)
        self.assertNotIn("Standalone Intent v0.5.0", readme)
        self.assertNotIn("/tree/v0.5.0", readme)
        self.assertIn("--rule 'x >= 50' --no 49 --yes 51", readme)
        self.assertRegex(read(PLUGIN / "references/engine.md"), r"intent-engine@[a-f0-9]{40} intent")

    @unittest.skipUnless(shutil.which("codex"), "Codex CLI not installed")
    def test_local_install_in_disposable_profile(self):
        with TemporaryDirectory() as tmp:
            profile = Path(tmp) / "codex"
            profile.mkdir()
            env = dict(os.environ, HOME=tmp, CODEX_HOME=str(profile))

            def run(*args):
                return subprocess.run(["codex", "plugin", *args], cwd=tmp, env=env,
                                      text=True, capture_output=True, timeout=40)

            if run("marketplace", "add", "--help").returncode:
                self.skipTest("This Codex build does not support plugin marketplaces")
            for command in (("marketplace", "add", str(ROOT)), ("add", "intent@intent-engine")):
                result = run(*command, "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["pluginId"], "intent@intent-engine")
            cached = Path(data["installedPath"])
            self.assertTrue(cached.resolve().is_relative_to(profile.resolve()))
            self.assertEqual({p.parent.name for p in cached.glob("skills/*/SKILL.md")}, TASKS)
            self.assertTrue((cached / "references/engine.md").is_file())
            status = run("list", "--marketplace", "intent-engine", "--json")
            self.assertEqual(status.returncode, 0, status.stderr)
            installed, = json.loads(status.stdout)["installed"]
            self.assertTrue(installed["enabled"])
