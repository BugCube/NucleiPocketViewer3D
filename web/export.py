"""Reproduce the static viewer data with python -m web.export [--check]."""

import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "web" / "site"
DATA = SITE / "data"
SETTINGS = Path(__file__).with_name("viewer.json")
# SHA-256 over sorted (workbook filename, raw SHA-256) pairs from the immutable v1.0 tag.
PUBLISHED_SHA256 = "340bf9501c99340950ca8615ac160a3eaf174699aea45fe9e77926b860e6288e"


def encode(value):
    # Python's JSON encoder emits round-trippable float64 values, including near midpoints.
    text = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def published_workbooks():
    """Return only the original 21 workbooks, in the published display order."""
    # Never include unrelated personal workbooks that happen to be in data/.
    published = [
        path for path in sorted((ROOT / "data").iterdir())
        if path.is_file() and re.fullmatch(r"Kraemer2026A-DS[0-9]{4}TP[0-9]{4}-NucleiCoordinates\.xlsx", path.name)
    ]
    sources = {p: sha256(p.read_bytes()).digest() for p in published}
    fingerprint = sha256()
    for path, digest in sources.items():
        fingerprint.update(path.name.encode("utf-8"))
        fingerprint.update(digest)
    if fingerprint.hexdigest() != PUBLISHED_SHA256:
        raise ValueError("The published workbook names or bytes differ from v1.0. Check data/.")

    return sources


def read_coordinates(path):
    """Read the first four columns in worksheet order, skipping the header."""
    book = load_workbook(path, read_only=True, data_only=True)
    columns = {"names": [], "x": [], "y": [], "z": []}
    try:
        rows = book.worksheets[0].iter_rows(min_row=2, max_col=4, values_only=True)
        for row, (name, x, y, z) in enumerate(rows, start=2):
            columns["names"].append("(unnamed)" if name is None else str(name))
            for axis, value in zip("xyz", (x, y, z)):
                if not isinstance(value, (int, float)) or not isfinite(value):
                    raise ValueError(f"{path.name}, row {row}: invalid {axis} coordinate")
                columns[axis].append(float(value))
    finally:
        book.close()
    if not columns["names"]:
        raise ValueError(f"No data rows in {path.name}")
    return columns


def generate():
    sources = published_workbooks()
    manifest = json.loads(SETTINGS.read_bytes())
    manifest["datasets"] = []
    files = {}
    for workbook, digest in sources.items():
        data = read_coordinates(workbook)
        raw = encode(data)
        filename = workbook.with_suffix(".json").name
        files[filename] = raw
        manifest["datasets"].append({
            "name": workbook.name, "file": filename, "rows": len(data["names"]),
            "sourceSha256": digest.hex(),
            "sha256": sha256(raw).hexdigest(),
        })
    files["manifest.json"] = encode(manifest)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify without writing files")
    args = parser.parse_args()
    files = generate()
    extra = {path.name for path in DATA.glob("*.json")} - files.keys()
    if extra:
        raise SystemExit(f"Review unexpected files in {DATA}: {sorted(extra)}")
    if args.check:
        outdated = [
            name for name, raw in files.items()
            if not (DATA / name).is_file() or (DATA / name).read_bytes() != raw
        ]
        if outdated:
            raise SystemExit(f"Missing or outdated exports: {outdated}")
    else:
        DATA.mkdir(parents=True, exist_ok=True)
        for name, raw in files.items():
            (DATA / name).write_bytes(raw)
    print(f"{'Verified' if args.check else 'Wrote'} {len(files) - 1} datasets and manifest.")


if __name__ == "__main__":
    main()
