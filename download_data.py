"""Download and verify selected v1.0.0 ZIPs. Requires Python 3.11+, no packages."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import time
import urllib.request
import zipfile


BASE = "https://github.com/xiaoyangyyy/global-mapping-delay-atlas/releases/download/v1.0.0/"
MANIFEST = Path(__file__).resolve().parent / "data" / "manifest.json"


def verified(path, item):
    if not path.is_file() or path.stat().st_size != item["size"]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"]


def download(item, directory):
    name = item["name"]
    if not re.fullmatch(r"[a-z0-9-]+\.zip", name):
        raise ValueError(name)
    target = directory / name
    if target.exists():
        if verified(target, item):
            return target
        raise FileExistsError(f"Checksum mismatch, move aside before retrying: {target}")
    part = target.with_suffix(".zip.part")
    for attempt in range(6):
        try:
            offset = part.stat().st_size if part.exists() else 0
            if offset >= item["size"]:
                if verified(part, item):
                    part.replace(target)
                    return target
                offset = 0
            req = urllib.request.Request(BASE + name)
            if offset:
                req.add_header("Range", f"bytes={offset}-")
            with urllib.request.urlopen(req, timeout=120) as response:
                if response.status == 206:
                    if not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                        raise OSError("Invalid range")
                elif response.status == 200:
                    offset = 0
                else:
                    raise OSError(f"Unexpected HTTP status {response.status}")
                with part.open("ab" if offset else "wb") as output:
                    shutil.copyfileobj(response, output, 1024 * 1024)
            if not verified(part, item):
                raise OSError(f"Incomplete or invalid ZIP: {name}")
            part.replace(target)
            return target
        except OSError as error:
            if attempt == 5:
                raise
            print(f"{name}: {error}. Retrying...", flush=True)
            time.sleep(2 ** (attempt + 1))


def extract(path, root):
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            dest = (root / member.filename).resolve()
            if not dest.is_relative_to(root / "enriched") or member.is_dir():
                raise ValueError(member.filename)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                # Preserve existing files, including local query scripts.
                with archive.open(member) as src, dest.open("rb") as old:
                    if hashlib.file_digest(src, "sha256").digest() != hashlib.file_digest(old, "sha256").digest():
                        raise FileExistsError(f"Different local file: {dest}. Use a new output directory.")
                continue
            tmp = dest.with_suffix(dest.suffix + ".extracting")
            with archive.open(member) as src, tmp.open("wb") as new:
                shutil.copyfileobj(src, new, 1024 * 1024)
            tmp.replace(dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="all 280 archives")
    parser.add_argument("--grid", action="store_true", help="complete grid table")
    parser.add_argument("--year", type=int, nargs="+", metavar="YYYY", help="one or more years")
    parser.add_argument("--out", type=Path, default=Path("atlas-data"))
    parser.add_argument("--zip-only", action="store_true", help="verify without extracting")
    args = parser.parse_args()
    if not (args.all or args.grid or args.year):
        parser.error("select --all, --grid or --year YYYY")
    years = set(args.year or [])
    if not years.issubset(range(2007, 2027)):
        parser.error("years must be in 2007–2026")
    prefixes = ["metadata.zip"] + [f"panel-{year}-" for year in sorted(years)]
    if args.grid:
        prefixes.append("grid-")
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    selected = [a for a in items if args.all or a["name"].startswith(tuple(prefixes))]
    print(f"{len(selected)} ZIPs, {sum(a['size'] for a in selected)/1e9:.3f} GB", flush=True)
    root = args.out.resolve()
    archives = root / "archives"
    archives.mkdir(parents=True, exist_ok=True)
    for i, item in enumerate(selected, 1):
        print(f"{i}/{len(selected)} {item['name']}", flush=True)
        path = download(item, archives)
        if not args.zip_only:
            extract(path, root)
    print("SHA-256 verified for all selected archives.")


if __name__ == "__main__":
    main()
