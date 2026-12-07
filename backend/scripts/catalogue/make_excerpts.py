"""Write the small committed test excerpts from the downloaded catalogue files.

Usage:  uv run python scripts/catalogue/make_excerpts.py   (after build_catalogue fetched)

Each excerpt keeps whole, unmodified rows (or JSON entries) of its source and adds a
header stating source, attribution, licence and that it is an excerpt. Text files use
'#' comment lines (the ingest code skips them); JSON files get an "_attribution" member
(a GeoJSON foreign member for FeatureCollections; an extra key for starnames.json).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from catalogue.sources import BY_KEY, Source

BACKEND = Path(__file__).resolve().parents[2]
DATA = BACKEND.parent / "data" / "catalogue"
OUT = BACKEND / "tests" / "fixtures" / "catalogue"

# Stars used by the tests: bright named stars, Bayer/Flamsteed/HIP search cases, the
# proper-motion cross-check (Barnard's Star, Sirius) and an entry with no astrometry.
HIP_IDS = [1, 27989, 32349, 30438, 11767, 87937, 24436, 26727, 13847, 21421, 101421]
NO_ASTROMETRY_HIP = 421  # first entry without a position in hip_main.dat
NGC_NAMES = ["NGC1976", "NGC1982", "NGC0224", "NGC0221", "NGC1952", "IC0434", "NGC0185",
             "IC0011", "NGC0281", "NGC5457", "IC0067"]  # fmt: skip
ADDENDUM_NAMES = ["M040", "M102", "Mel022"]
CONSTELLATIONS = ["Ori", "CMa", "Car", "UMi", "Oph", "Eri", "Tau", "Del", "And", "Cas", "Per"]


def header_lines(src: Source, comment: str, what: str) -> list[str]:
    return [
        f"{comment} ASTRA test excerpt of: {src.title}",
        f"{comment} Source: {src.url}",
        f"{comment} sha256 of the full file: {src.sha256}",
        f"{comment} Attribution: {src.attribution}",
        f"{comment} Licence: {src.licence} ({src.licence_url})",
        f"{comment} Changes: {what}; rows themselves unmodified; this header added.",
        f"{comment} This excerpt remains under the licence above.",
    ]


def text_excerpt(key: str, keep: list[str], out_name: str, what: str, keep_header: int = 0) -> None:
    src = BY_KEY[key]
    lines = (DATA / src.filename).read_text(encoding="utf-8").splitlines()
    head = lines[:keep_header]
    body = [ln for ln in lines[keep_header:] if any(ln.startswith(k) for k in keep)]
    missing = [k for k in keep if not any(ln.startswith(k) for ln in body)]
    if missing:
        raise SystemExit(f"{key}: rows not found: {missing}")
    (OUT / out_name).write_text("\n".join(header_lines(src, "#", what) + head + body) + "\n")
    print(f"{out_name}: {len(body)} rows")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    hip_prefix = [f"H|{h:>12}|" for h in [*HIP_IDS, NO_ASTROMETRY_HIP]]
    text_excerpt("hipparcos", hip_prefix, "hip_main.excerpt.dat", "selected HIP entries")
    csn_lines = (DATA / "IAU-CSN.txt").read_text(encoding="utf-8").splitlines()
    names = ["Betelgeuse", "Sirius", "Canopus", "Polaris", "Rigel", "Alnitak", "Acamar",
             "Aldebaran", "Aldulfin"]  # fmt: skip
    first_col_line = next(i for i, ln in enumerate(csn_lines) if ln.startswith("#Name/ASCII"))
    header = csn_lines[: first_col_line + 1]  # the file's own header, up to the column names
    text_excerpt("iau_csn", [f"{n} " for n in names], "IAU-CSN.excerpt.txt",
                 "selected names; original header lines kept", keep_header=0)  # fmt: skip
    path = OUT / "IAU-CSN.excerpt.txt"
    content = path.read_text().splitlines()
    path.write_text("\n".join(content[:7] + header + content[7:]) + "\n")
    text_excerpt("openngc", [f"{n};" for n in NGC_NAMES], "NGC.excerpt.csv",
                 "selected rows; CSV header kept", keep_header=1)  # fmt: skip
    text_excerpt("openngc_addendum", [f"{n};" for n in ADDENDUM_NAMES], "addendum.excerpt.csv",
                 "selected rows; CSV header kept", keep_header=1)  # fmt: skip

    starnames = json.loads((DATA / "starnames.json").read_text(encoding="utf-8"))
    sub = {str(h): starnames[str(h)] for h in HIP_IDS if str(h) in starnames}
    src = BY_KEY["d3_starnames"]
    doc = {"_attribution": header_lines(src, "", "selected entries"), **sub}
    (OUT / "starnames.excerpt.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    )
    print(f"starnames.excerpt.json: {len(sub)} entries")

    cons = json.loads((DATA / "constellations.json").read_text(encoding="utf-8"))
    feats = [f for f in cons["features"] if f["id"] in CONSTELLATIONS]
    src = BY_KEY["d3_constellations"]
    doc = {"type": "FeatureCollection", "_attribution": header_lines(src, "", "selected features"),
           "features": feats}  # fmt: skip
    (OUT / "constellations.excerpt.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    )
    print(f"constellations.excerpt.json: {len(feats)} features")

    # Sky-map geometry (M3b): whole, unmodified features.
    geo = [
        ("d3_lines", "constellations.lines.json", lambda f: f.get("id") in ("Ori", "CMa", "UMi")),
        ("d3_borders", "constellations.borders.json", lambda f: True),
        ("d3_milkyway", "mw.json", lambda f: f.get("id") == "ol5"),
    ]
    for key, filename, pick in geo:
        src = BY_KEY[key]
        data = json.loads((DATA / filename).read_text(encoding="utf-8"))
        feats = [f for f in data["features"] if pick(f)]
        if key == "d3_borders":
            feats = feats[:12]
        doc = {
            "type": "FeatureCollection",
            "_attribution": header_lines(src, "", "selected features"),
            "features": feats,
        }
        out_name = filename.replace(".json", ".excerpt.json")
        (OUT / out_name).write_text(json.dumps(doc, ensure_ascii=False) + "\n")
        print(f"{out_name}: {len(feats)} features")
    return 0


if __name__ == "__main__":
    sys.exit(main())
