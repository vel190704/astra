"""Normalisation of object names and catalogue designations for search.

Every alias is stored with ``normalize()`` applied, and every query is normalised the same
way, so these all meet on one key:

- Messier/NGC/IC/HIP/HD numbers: "M 42", "m42", "M042", "Messier 42" -> ``m42``;
  "NGC 1976", "NGC1976", "ngc 01976" -> ``ngc1976``; "HIP 27989" -> ``hip27989``.
- Bayer: "alpha Ori", "α Ori", "alf Ori", "Alpha Orionis" -> ``alphaori`` /
  ``alphaorionis`` (both stored). Superscript or zero-padded indices are kept as a plain
  number: "θ¹ Eri", "tet01 Eri", "theta1 Eri" -> ``theta1eri``.
- Flamsteed: "58 Ori" -> ``58ori``.
- Names: "Orion Nebula" -> ``orionnebula``; diacritics are removed ("Algorab").

Greek three-letter abbreviations follow SIMBAD / the IAU Catalog of Star Names
("alf", "bet", ..., "ksi", "omi", "ome"). They are expanded only in first position,
where a Bayer letter stands, because several collide with constellation abbreviations
("del" = Delphinus, "tau" is also Taurus' abbreviation).

References: IAU Catalog of Star Names (WGSN), column "ID"; SIMBAD dictionary of
nomenclature (Greek letter abbreviations).
"""

import re
import unicodedata

GREEK_NAMES = (
    "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta",
    "iota", "kappa", "lambda", "mu", "nu", "xi", "omicron", "pi",
    "rho", "sigma", "tau", "upsilon", "phi", "chi", "psi", "omega",
)  # fmt: skip
_GREEK_LETTERS = "αβγδεζηθικλμνξοπρστυφχψω"
GREEK_BY_LETTER: dict[str, str] = dict(zip(_GREEK_LETTERS, GREEK_NAMES, strict=True))
GREEK_BY_LETTER.update({"ϑ": "theta", "ϕ": "phi", "ς": "sigma", "ϖ": "pi"})
GREEK_ABBREVIATIONS: dict[str, str] = {
    "alf": "alpha", "alp": "alpha", "bet": "beta", "gam": "gamma", "del": "delta",
    "eps": "epsilon", "zet": "zeta", "eta": "eta", "tet": "theta", "the": "theta",
    "iot": "iota", "kap": "kappa", "lam": "lambda", "mu": "mu", "nu": "nu",
    "ksi": "xi", "xi": "xi", "omi": "omicron", "pi": "pi", "rho": "rho", "sig": "sigma",
    "tau": "tau", "ups": "upsilon", "phi": "phi", "chi": "chi", "psi": "psi",
    "ome": "omega",
}  # fmt: skip
_FIRST_TOKEN = {**GREEK_ABBREVIATIONS, "messier": "m"}
_TOKEN = re.compile(r"[a-z]+|[0-9]+")


def _ascii_fold(text: str) -> str:
    """NFKC (superscript ¹ -> 1), Greek letters -> names, strip diacritics, casefold."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(f" {GREEK_BY_LETTER[c]} " if c in GREEK_BY_LETTER else c for c in text)
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def tokens(text: str) -> list[str]:
    """Normalised tokens: letters and digit runs, leading zeros dropped from numbers."""
    out = []
    for i, tok in enumerate(_TOKEN.findall(_ascii_fold(text))):
        if tok.isdigit():
            tok = tok.lstrip("0") or "0"
        elif i == 0:
            tok = _FIRST_TOKEN.get(tok, tok)
        out.append(tok)
    return out


def normalize(text: str) -> str:
    """The search key for a name or designation (see module docstring)."""
    return "".join(tokens(text))


def bayer_aliases(letter: str, con_abbr: str, con_genitive: str | None) -> list[str]:
    """Display aliases for a Bayer designation, e.g. ("κ1", "Cnc", "Cancri") ->
    ["κ1 Cnc", "κ1 Cancri"]. ``letter`` is a Greek letter with an optional index."""
    out = [f"{letter} {con_abbr}"]
    if con_genitive:
        out.append(f"{letter} {con_genitive}")
    return out


def flamsteed_aliases(number: str, con_abbr: str, con_genitive: str | None) -> list[str]:
    """Display aliases for a Flamsteed number, e.g. ("58", "Ori", "Orionis")."""
    out = [f"{number} {con_abbr}"]
    if con_genitive:
        out.append(f"{number} {con_genitive}")
    return out
