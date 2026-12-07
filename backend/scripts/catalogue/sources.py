"""Pinned catalogue sources: URL, SHA-256, licence and attribution for each file.

Licences were read from each source's own files on 2026-12-06 (see docs/science/sources.md).
URLs point at immutable content where the host allows it (git commit SHAs). The IAU-CSN
file and the Hipparcos mirror are not versioned URLs: if their content changes, the
checksum fails and the build stops; re-pin only after reviewing the change.

Files are downloaded into ``<data_dir>/catalogue/`` (git-ignored) and never overwritten.
"""

import hashlib
import os
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

OPENNGC_COMMIT = "be3cd6c5498806a2fbb2f7e0452ef802dbb02be0"
D3_COMMIT = "7e720a3de062059d4c5400a379146a601d9010e0"
_OPENNGC = f"https://raw.githubusercontent.com/mattiaverga/OpenNGC/{OPENNGC_COMMIT}"
_D3 = f"https://raw.githubusercontent.com/ofrohn/d3-celestial/{D3_COMMIT}"

HIPPARCOS_ATTRIBUTION = (
    "ESA (1997), The Hipparcos and Tycho Catalogues, ESA SP-1200; "
    "CDS VizieR catalogue I/239 (mirror vizier.cfa.harvard.edu)"
)
IAU_ATTRIBUTION = (
    "IAU Working Group on Star Names (WGSN), IAU Catalog of Star Names (IAU-CSN); "
    "official version: https://www.iau.org/public/themes/naming_stars/"
)
OPENNGC_ATTRIBUTION = "OpenNGC, Mattia Verga, https://github.com/mattiaverga/OpenNGC"
D3_ATTRIBUTION = (
    "d3-celestial, Copyright (c) 2015 Olaf Frohn, https://github.com/ofrohn/d3-celestial"
)


@dataclass(frozen=True)
class Source:
    key: str
    title: str
    url: str
    sha256: str
    filename: str
    licence: str
    licence_url: str
    attribution: str
    version: str
    notes: str = ""


_HIP = dict(
    licence="CC-BY-NC-3.0-IGO",
    licence_url="https://creativecommons.org/licenses/by-nc/3.0/igo/",
    attribution=HIPPARCOS_ATTRIBUTION,
)
_OPENNGC_META = dict(
    licence="CC-BY-SA-4.0",
    licence_url="https://creativecommons.org/licenses/by-sa/4.0/",
    attribution=OPENNGC_ATTRIBUTION,
    version=f"git {OPENNGC_COMMIT[:12]}",
)
_D3_META = dict(
    licence="BSD-3-Clause",
    licence_url=f"https://github.com/ofrohn/d3-celestial/blob/{D3_COMMIT}/LICENSE",
    attribution=D3_ATTRIBUTION,
    version=f"git {D3_COMMIT[:12]}",
    notes=(
        "Compiled by d3-celestial from upstream catalogues listed in its readme "
        "(XHIP; Kostjuk 2002 IV/27A; Smith 1996 IV/22; GCVS; Gliese; Davenhall & Leggett "
        "1989 VI/49; Vieira Milky Way outline); upstream terms not separately verified."
    ),
)


def _d3(key: str, filename: str, sha256: str) -> Source:
    return Source(
        key=key,
        title=f"d3-celestial {filename}",
        url=f"{_D3}/data/{filename}",
        sha256=sha256,
        filename=filename,
        **_D3_META,
    )


SOURCES: tuple[Source, ...] = (
    Source(
        key="hipparcos",
        title="Hipparcos main catalogue (hip_main.dat)",
        url="https://vizier.cfa.harvard.edu/ftp/cats/I/239/hip_main.dat",
        sha256="58ceabb104d647160d9437ce6e513a02a036bb4ad9f8879a5a22fd52943616e0",
        filename="hip_main.dat",
        version="ESA 1997 (I/239)",
        notes="Licence stated in the catalogue ReadMe: 'License: CC-BY-NC-3.0 IGO'.",
        **_HIP,
    ),
    Source(
        key="iau_csn",
        title="IAU Catalog of Star Names (IAU-CSN.txt)",
        url="https://www.pas.rochester.edu/~emamajek/WGSN/IAU-CSN.txt",
        sha256="84fac0c90f1b19abc491c2793469e0caa7b003ad1bc93a790ca41147010d0eb0",
        filename="IAU-CSN.txt",
        licence="CC-BY (version not stated)",
        licence_url="https://www.iau.org/public/themes/naming_stars/",
        attribution=IAU_ATTRIBUTION,
        version="last updated 2022-04-04",
        notes="File header: IAU products are released under Creative Commons Attribution.",
    ),
    Source(
        key="openngc",
        title="OpenNGC NGC/IC database (NGC.csv)",
        url=f"{_OPENNGC}/database_files/NGC.csv",
        sha256="54abea0b57b0a103831bfc7a8e3a99a23acfbf4bb581fcf3d8af539cbb826c84",
        filename="NGC.csv",
        **_OPENNGC_META,
    ),
    Source(
        key="openngc_addendum",
        title="OpenNGC addendum (addendum.csv)",
        url=f"{_OPENNGC}/database_files/addendum.csv",
        sha256="c93f983dda6780b76b7b2e9271a856a892627710148a982ee98101a54c642fdd",
        filename="addendum.csv",
        **_OPENNGC_META,
    ),
    _d3(
        "d3_starnames",
        "starnames.json",
        "19c84bc885f8a97c3b8e1f6a380084c575a9758dedfe35256e911a823ec3a695",
    ),
    _d3(
        "d3_constellations",
        "constellations.json",
        "ab4ae692027cbc042c0d6791a84456a65eb7c55656107fd00c58ff6e55d4d8b2",
    ),
    _d3(
        "d3_lines",
        "constellations.lines.json",
        "294f66bef5d5cf50b1e17f16d2efa1d97a15131612c68dd935adef6e7373e13c",
    ),
    _d3(
        "d3_borders",
        "constellations.borders.json",
        "d118ffadfe6cc4a76435c969d09f8e6889c54b72c215dd416fb55e4507a39d30",
    ),
    _d3(
        "d3_bounds",
        "constellations.bounds.json",
        "f2e2687af6b20b24567879f838c21874d412efcc93ecc1966be07e78431cc196",
    ),
    _d3(
        "d3_milkyway",
        "mw.json",
        "aee221a7a0e879418e685de00c3e68fbdfac5667c0a8aab74929ef9cf4aab4fb",
    ),
)
BY_KEY = {s.key: s for s in SOURCES}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def fetch(source: Source, dest_dir: Path) -> Path:
    """Download ``source`` into ``dest_dir`` unless a verified copy exists; never overwrite.

    Raises SystemExit on a checksum mismatch (for an existing file or a fresh download).
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / source.filename
    if path.exists():
        if sha256_of(path) != source.sha256:
            raise SystemExit(f"{path} exists but fails its checksum; inspect or remove it.")
        return path
    fd, tmp_name = tempfile.mkstemp(prefix=f".{source.filename}-", suffix=".part", dir=dest_dir)
    tmp = Path(tmp_name)
    request = urllib.request.Request(source.url, headers={"User-Agent": "astra-catalogue-build"})
    print(f"Downloading {source.url}")
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(request, timeout=120) as resp:
            while block := resp.read(1 << 20):
                out.write(block)
        got = sha256_of(tmp)
        if got != source.sha256:
            raise SystemExit(f"{source.url}: sha256 {got} != pinned {source.sha256}")
        tmp.rename(path)
        path.chmod(0o444)
    finally:
        tmp.unlink(missing_ok=True)
    return path
