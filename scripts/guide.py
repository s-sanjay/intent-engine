"""Connect the examples in the Markdown guide to the same contracts in the offline report."""
from pathlib import Path
import re


def read_guide(path: Path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ["):
            continue
        cells = [cell.strip().replace("`", "") for cell in line.strip("|").split("|")]
        if len(cells) != 3:
            raise ValueError(f"expected three columns in {path}: {line}")
        heading, example, impact = cells
        match = re.fullmatch(r"\[(.+?)\]\(\.\./(contracts/[^()]+/intent\.toml)\)", heading)
        if not match or match[2] in rows or not example or not impact:
            raise ValueError(f"missing or duplicate guide entry: {line}")
        rows[match[2]] = {"example": example, "impact": impact}
    return rows
