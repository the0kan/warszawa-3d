"""Public Geofabrik OSM dump and official GUGiK BDOT10k / ALS CityGML archives."""

import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

districts = [1465, 1418, 1421, 1434, 1408, 1432, 1417, 1412, 1414, 1405]
GUGIK = "https://opendata.geoportal.gov.pl/InneDane/Budynki3D/"
SOURCE = Path(__file__).parent.resolve()
files = {
    "province.osm.pbf": "https://download.geofabrik.de/europe/poland/mazowieckie/mazowieckie-261221.osm.pbf",
    "gugik/lod2.zip": GUGIK + "LOD2/1465_gml.zip",
    **{f"gugik/{n}.zip": GUGIK + f"LOD1/2024/14/{n}.zip" for n in districts},
}


def get(what):
    filename, url = what
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        tmp = path.with_suffix(".partial")
        subprocess.run(
            [
                "curl",
                "-fLsS",
                "--max-time",
                "1200",
                "--retry",
                "2",
                url,
                "-o",
                str(tmp),
            ],
            check=True,
        )
        tmp.replace(path)
    hashes = {
        name: digest
        for digest, name in [
            line.split() for line in (SOURCE / "inputs.sha256").read_text().splitlines()
        ]
    }
    with path.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if hashes[filename] != actual:
        raise ValueError(f"Source changed • {filename}")
    print(f"{filename}  {path.stat().st_size:,} bytes", flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(get, files.items()))
