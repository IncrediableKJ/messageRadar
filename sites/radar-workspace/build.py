import base64,json,mimetypes
from pathlib import Path
import shutil
import zipfile
root=Path(__file__).parent
dist=root/'dist'
(dist/'server').mkdir(parents=True,exist_ok=True)
(dist/'.openai').mkdir(exist_ok=True)
# Package only application sources and known static files for the optional client.
backend = root.resolve().parents[1] / "radar"
with zipfile.ZipFile(root / "assets/radar-connector.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for name in ("connect.py", "config.toml", "start.sh", "README.md", "pyproject.toml"):
        archive.write(root / "connector" / name, name)
    for source in sorted(backend.glob("*.py")):
        archive.write(source, "radar/" + source.name)
    for asset in sorted((backend / "web_static").iterdir()):
        if asset.suffix in {".js", ".css", ".html", ".woff2", ".svg", ".txt"}:
            archive.write(asset, "radar/web_static/" + asset.name)
assets={}
for p in (root/'assets').iterdir():
    if p.suffix in {'.js','.css','.html','.woff2','.svg','.zip'}:
        typ=mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
        if p.suffix=='.js':typ='text/javascript'
        if p.suffix in {'.js','.css','.html','.svg'}:typ+='; charset=utf-8'
        assets[p.name]=[typ,base64.b64encode(p.read_bytes()).decode()]
(dist/'server'/'index.js').write_text('const ASSETS='+json.dumps(assets,separators=(',',':'))+';\n'+'\n'.join((root/'worker'/f).read_text() for f in ['auth.js','relay.js','central.js','index.js']))
manifest = root / ".openai/hosting.json"
if not manifest.exists():
    manifest = root / ".openai/hosting.example.json"
shutil.copy2(manifest, dist / ".openai/hosting.json")
shutil.copytree(root/'drizzle',dist/'drizzle',dirs_exist_ok=True)
