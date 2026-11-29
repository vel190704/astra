"""Download JPL DE440s into ASTRA_DATA_DIR/ephemeris and verify its SHA-256.

Usage:  uv run python scripts/fetch_ephemeris.py

- The expected hash is pinned in scripts/ephemeris.sha256 (committed).
- If no pin exists yet (first run), the hash of the downloaded file is printed and written
  there. Check it independently before committing it.
- An existing file is never overwritten. If it fails verification the script stops and
  tells you to inspect/remove it by hand.
"""

import hashlib
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

from astra_api.core.config import get_settings
from astra_science.ephemeris import EPHEMERIS_FILENAME

URL = f"https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/{EPHEMERIS_FILENAME}"
PIN_FILE = Path(__file__).with_name("ephemeris.sha256")
CHUNK = 1 << 20


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def read_pin() -> str | None:
    if not PIN_FILE.is_file():
        return None
    return PIN_FILE.read_text().split()[0].strip().lower()


def write_pin(sha: str) -> None:
    PIN_FILE.write_text(f"{sha}  {EPHEMERIS_FILENAME}\n")
    print(f"PINNED (first run): {sha}  -> {PIN_FILE}")
    print("Verify this hash independently before committing it.")


def download(dest_dir: Path) -> Path:
    fd, tmp_name = tempfile.mkstemp(prefix=".de440s-", suffix=".part", dir=dest_dir)
    tmp = Path(tmp_name)
    print(f"Downloading {URL}")
    with os.fdopen(fd, "wb") as out, urllib.request.urlopen(URL, timeout=60) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while block := resp.read(CHUNK):
            out.write(block)
            done += len(block)
            if total:
                print(f"\r  {done / 1e6:6.1f} / {total / 1e6:.1f} MB", end="", flush=True)
    print()
    return tmp


def main() -> int:
    dest_dir = get_settings().ephemeris_dir
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / EPHEMERIS_FILENAME
    pin = read_pin()

    if target.exists():
        sha = sha256_of(target)
        if pin is None:
            write_pin(sha)
            return 0
        if sha == pin:
            print(f"OK  {target}  sha256={sha}")
            return 0
        print(f"MISMATCH  {target}\n  found    {sha}\n  expected {pin}", file=sys.stderr)
        print("Not overwriting. Inspect or delete the file by hand, then re-run.", file=sys.stderr)
        return 1

    tmp = download(dest_dir)
    sha = sha256_of(tmp)
    if pin is not None and sha != pin:
        tmp.unlink()
        print(f"MISMATCH  downloaded {sha}\n  expected {pin}", file=sys.stderr)
        return 1
    tmp.chmod(0o444)
    tmp.rename(target)
    print(f"Saved {target}  sha256={sha}")
    if pin is None:
        write_pin(sha)
    return 0


if __name__ == "__main__":
    sys.exit(main())
