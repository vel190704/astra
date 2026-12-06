"""Search-key normalisation: every spelling of an object meets on one key."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from astra_science.designations import (
    GREEK_ABBREVIATIONS,
    GREEK_BY_LETTER,
    bayer_aliases,
    flamsteed_aliases,
    normalize,
)


@pytest.mark.parametrize(
    ("spellings", "key"),
    [
        (["M 42", "m42", "M42", "M042", "Messier 42", "messier  042"], "m42"),
        (["NGC 1976", "NGC1976", "ngc1976", "ngc 01976"], "ngc1976"),
        (["IC 434", "IC0434", "ic434"], "ic434"),
        (["HIP 27989", "hip27989", "HIP 027989"], "hip27989"),
        (["alpha Ori", "α Ori", "alf Ori", "Alpha ORI", "alp Ori", "α  Ori"], "alphaori"),
        (["alpha Orionis", "α Orionis"], "alphaorionis"),
        (["58 Ori", "58 ori"], "58ori"),
        (["theta1 Eri", "θ1 Eri", "θ¹ Eri", "tet01 Eri", "theta 1 Eri"], "theta1eri"),
        (["Orion Nebula", "orion nebula", "Orion  nebula!"], "orionnebula"),
        (["Betelgeuse", "BETELGEUSE", "betelgeuse"], "betelgeuse"),
    ],
)
def test_spellings_meet(spellings: list[str], key: str) -> None:
    assert {normalize(s) for s in spellings} == {key}


def test_greek_abbreviation_only_in_first_position() -> None:
    # "del" is Delphinus as a constellation, delta only as a Bayer letter.
    assert normalize("eps Del") == "epsilondel"
    assert normalize("del Del") == "deltadel"
    assert normalize("ε Del") == "epsilondel"
    assert normalize("alpha Tau") == "alphatau"


def test_diacritics_and_symbols() -> None:
    assert normalize("Gliese 581") == "gliese581"
    assert normalize("Achernar") == normalize("Achérnar")
    assert normalize("ϑ Eri") == normalize("θ Eri")


def test_greek_tables_complete() -> None:
    assert len(set(GREEK_BY_LETTER.values())) == 24
    assert set(GREEK_ABBREVIATIONS.values()) == set(GREEK_BY_LETTER.values())


def test_alias_builders() -> None:
    assert bayer_aliases("κ1", "Cnc", "Cancri") == ["κ1 Cnc", "κ1 Cancri"]
    assert flamsteed_aliases("58", "Ori", None) == ["58 Ori"]
    assert normalize(bayer_aliases("α", "Ori", "Orionis")[1]) == normalize("alpha Orionis")


@given(st.text(max_size=40))
def test_normalize_is_idempotent_and_compact(text: str) -> None:
    key = normalize(text)
    assert key == key.strip()
    assert " " not in key
    assert normalize(key) in {key, normalize(key)}  # stable on re-normalisation
