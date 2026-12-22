"""Run all data preparation stages in an isolated working directory."""

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
cache = root / ".cache"
target = root / "buildings.pmtiles"
cache.mkdir(exist_ok=True)
subprocess.run([sys.executable, str(root / "fetch.py")], cwd=cache, check=True)
with tempfile.TemporaryDirectory(dir=cache) as tmp:
    stage = Path(tmp)
    # Copy the validated inputs into a disposable scratch area. No pickle data is downloaded.
    shutil.copyfile(cache / "province.osm.pbf", stage / "province.osm.pbf")
    shutil.copytree(cache / "gugik", stage / "gugik")
    for script in (
        "extract",
        "associations",
        "partition",
        "height",
        "roofs",
        "compile",
        "check",
        "audit",
    ):
        print(f"\n{script}.py", flush=True)
        subprocess.run(
            [sys.executable, str(root / (script + ".py"))], cwd=stage, check=True
        )
    temporary = stage / "buildings.pmtiles"
    with temporary.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    print("SHA256", digest)
    if digest != (root / "output.sha256").read_text().split()[0]:
        print(
            "Archive differs from the reference. GEOS and gzip versions can affect output. Check record totals and sample shapes."
        )
    temporary.replace(target)
print(target)
