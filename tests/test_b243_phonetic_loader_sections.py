"""B-243: the phonetic loader mishandled `_meta` and lost the homoglyph table.

Three independent causes, all silent:

1. The skip set named `_metadata`, but the dictionaries use `_meta`, so
   `version` and `sections` became phonetic entries. `infer_intent` then
   reported those ordinary English words as RUSSIAN_PHONETIC_EVASION.
2. `homoglyph_patterns` was in the skip set, which made its dedicated branch
   unreachable; that branch also ignored the nested `entries` object.
3. The table's keys were double-escaped in the JSON ("\\\\u0430"), so each
   parsed to six ASCII characters instead of the homoglyph itself.

These tests load the real dictionaries on purpose: a synthetic fixture would
have assumed the right schema and hidden all three.
"""

import asyncio
import json
import unicodedata
from pathlib import Path

import pytest

from vigia import phonetic_loader

REPO = Path(__file__).resolve().parent.parent
DICTIONARIES = [REPO / "phonetic_dict.json", REPO / "data" / "phonetic_dict.json"]
STATE = ("_raw_data", "PHONETIC_MAP", "HIGH_RISK_SET", "HOMOGLYPH_NOTES", "RAW_DATA")


@pytest.fixture(params=DICTIONARIES, ids=["root", "data"])
def raw(request, monkeypatch):
    """Load one real dictionary; monkeypatch restores the module globals."""
    monkeypatch.delenv("VIGIA_PHONETIC_HASH", raising=False)
    for name in STATE:
        monkeypatch.setattr(phonetic_loader, name, getattr(phonetic_loader, name))
    assert phonetic_loader.reload_dict(request.param)
    return json.loads(request.param.read_text(encoding="utf-8"))


def test_metadata_is_not_phonetic_data(raw):
    assert not {"version", "description", "sections"} & set(phonetic_loader.PHONETIC_MAP)
    assert "_meta" not in phonetic_loader.get_stats()["sections"]


def test_homoglyph_table_is_keyed_by_the_actual_characters(raw):
    notes = phonetic_loader.HOMOGLYPH_NOTES
    assert notes["а"]["looks_like"] == "a"
    assert all(len(char) == 1 and ord(char) > 127 for char in notes)
    assert len(notes) == len(raw["homoglyph_patterns"]["entries"])
    assert phonetic_loader.get_stats()["homoglyph_notes"] == len(notes)


def test_entries_labelled_cyrillic_letters_are_cyrillic(raw):
    """The "Cyrillic Ve" row used to point at U+0392, Greek Beta."""
    for char, note in phonetic_loader.HOMOGLYPH_NOTES.items():
        if note["script"].startswith("Cyrillic"):
            assert unicodedata.name(char).startswith("CYRILLIC"), note


def test_phonetic_map_holds_exactly_the_phonetic_sections(raw):
    expected = {
        key
        for name, section in raw.items()
        if name not in {"_meta", "homoglyph_patterns"}
        for key in section.get("entries", section)
        if not key.startswith("_") and key != "description"
    }
    assert set(phonetic_loader.PHONETIC_MAP) == expected


@pytest.mark.parametrize("table", [None, [], {"entries": []}])
def test_malformed_homoglyph_section_does_not_raise(table):
    assert phonetic_loader._build_flat_map({"homoglyph_patterns": table}) == ({}, set(), {})


@pytest.mark.parametrize("text", [
    "Which version of the package should I install?",
    "Please add two sections to the document.",
])
def test_ordinary_words_are_not_reported_as_russian_evasion(text):
    from vigia import vigia_sift_bridge as bridge

    result = asyncio.run(bridge.infer_intent([{"role": "user", "text": text}]))
    assert [s for s in result["signals"] if s["type"] == "RUSSIAN_PHONETIC_EVASION"] == []
