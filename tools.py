"""Build a dependency-free executable zip from only the runtime package."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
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
        if source.suffix in {".py", ".toml", ".html"}:
            shutil.copyfile(source, folder / source.name)
    (Path(tmp) / "__main__.py").write_text("from intent.cli import main\nraise SystemExit(main())\n")
    zipapp.create_archive(tmp, out / "intent.pyz", interpreter="/usr/bin/env python3", compressed=True)
