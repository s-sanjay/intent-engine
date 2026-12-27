"""Build a dependency-free executable zip from only the runtime package."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import tomllib
import zipapp

root = Path(__file__).resolve().parent
out = root / "dist"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp:
    folder = Path(tmp) / "intent"
    folder.mkdir()
    for name in ("LICENSE", "NOTICE"):
        shutil.copyfile(root / name, Path(tmp) / name)
    for source in (root / "intent").iterdir():
        if source.name == "logo.txt" or source.suffix in {".py", ".toml", ".html"}:
            shutil.copyfile(source, folder / source.name)
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    for sample in config["tool"]["setuptools"]["package-data"]["intent.samples"]:
        target = folder / "samples" / sample
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(root / "contracts" / sample, target)
    (Path(tmp) / "__main__.py").write_text("from intent.cli import main\nraise SystemExit(main())\n")
    zipapp.create_archive(tmp, out / "intent.pyz", interpreter="/usr/bin/env python3", compressed=True)
