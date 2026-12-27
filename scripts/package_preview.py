"""Build a portable demo and a kit from a clean, tested Git checkout."""
import hashlib
import json
import subprocess
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
DOCS = ROOT / "docs"


def js_string(value):
    """Escape the string for an inline script, including closing script tags."""
    return json.dumps(value, ensure_ascii=True).replace("<", r"\u003c")


def standalone(version, data):
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    report = (DOCS / "report.html").read_text(encoding="utf-8")
    html = html.replace('href="report.html#', 'href="#evidence/')
    html = html.replace('href="report.html"', 'href="#evidence"')
    html = html.replace('href="results.json" download',
                        f'id="save-results" download="intent-{version}-results.json"')
    panel = """
<div id="all-results" style="position:fixed;inset:0;background:white;z-index:10;flex-direction:column;display:none" role="dialog" aria-label="Contract report">
<a href="#top" id="home" style="padding:10px 5vw;color:white;background:#162828;font-size:14px;font-weight:bold;">← Back to Intent demo</a>
<iframe id="review-frame" style="border:0;flex:1;width:100%" title="Intent report"></iframe>
</div>
<script>
const viewer = document.querySelector('#all-results');
const frame = document.querySelector('#review-frame');
const save = document.querySelector('#save-results');
save.href = URL.createObjectURL(new Blob([""" + js_string(data) + """], {type:'application/json'}));
const switchView = () => {
  const [route, contract = ''] = location.hash.split('/');
  const open = route === '#evidence';
  if (open && (!frame.hasAttribute('srcdoc') || frame.dataset.contract !== contract)) {
    frame.dataset.contract = contract;
    frame.srcdoc = """ + js_string(report) + """;
  }
  viewer.style.display = open ? 'flex' : 'none';
  document.body.style.overflow = open ? 'hidden' : '';
  for (const item of document.querySelectorAll('body > header, body > main, body > footer')) item.inert = open;
  if (open) document.querySelector('#home').focus();
};
window.addEventListener('hashchange',switchView);
switchView();
</script>
</body>"""
    if 'id="save-results"' not in html or 'href="#evidence"' not in html or '</body>' not in html:
        raise ValueError("Expected demo links and closing body in docs/index.html")
    return html.replace("</body>", panel)


def main():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    data = (DOCS / "results.json").read_text(encoding="utf-8")
    evidence = json.loads(data)
    if evidence["version"] != version or not evidence["ok"] or not evidence["contracts"]:
        raise SystemExit("Refresh docs/results.json before packaging")
    app = DIST / "intent.pyz"
    wheel = DIST / f"rewrite_intent-{version}-py3-none-any.whl"
    for asset in app, wheel:
        if not asset.exists():
            raise SystemExit(f"Build {asset.name} before packaging")
    demo = DIST / f"intent-demo-{version}.html"
    demo.write_text(standalone(version, data), encoding="utf-8")
    kit = DIST / f"intent-engine-{version}.zip"
    subprocess.run(["git", "archive", "--prefix=intent-engine/", "-o", str(kit), "HEAD"],
                   cwd=ROOT, check=True)
    with ZipFile(kit, "a", compression=ZIP_DEFLATED) as archive:
        for asset in app, wheel:
            archive.write(asset, "intent-engine/dist/" + asset.name)
    with (DIST / "SHA256SUMS.txt").open("w", encoding="ascii", newline="\n") as checksums:
        for asset in demo, kit, app, wheel:
            digest = hashlib.sha256(asset.read_bytes()).hexdigest()
            print(f"{digest}  {asset.name}", file=checksums)


if __name__ == "__main__":
    main()
