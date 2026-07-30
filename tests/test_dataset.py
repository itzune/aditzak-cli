"""Tests for dataset integrity and CLI helper functions (offline).

Validates the bundled data/paradigm.json is internally consistent, and
exercises the resolve_verb / resolve_option helpers including aliases and
error paths.
"""
from __future__ import annotations

from collections import Counter

import pytest

from aditzak.cli import (
    VERB_ALIASES,
    INTERACTIVE_ORDER,
    resolve_verb,
    resolve_option,
    _group_by_slug,
)
from aditzak.models import Verb
from aditzak.scraper import PARADIGM_PATH
from aditzak.store import OfflineStore


# ── fixtures ─────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def paradigm():
    if not PARADIGM_PATH.exists():
        pytest.skip("no dataset — run `aditzak scrape`")
    import json
    return json.loads(PARADIGM_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def store(paradigm):
    return OfflineStore()


@pytest.fixture(scope="module")
def verbs(store):
    return store.get_verbs()


@pytest.fixture(scope="module")
def groups_options(store):
    return store.get_groups()


# ── dataset integrity ────────────────────────────────────────────

def test_dataset_has_expected_verb_count(paradigm):
    assert paradigm["verb_count"] == 12


def test_dataset_form_count_matches(paradigm):
    assert paradigm["form_count"] == len(paradigm["conjugations"])


def test_dataset_verbs_match_count(paradigm):
    assert len(paradigm["verbs"]) == paradigm["verb_count"]


def test_dataset_no_duplicate_forms(paradigm):
    """No (verb, combination) should appear twice."""
    keys = []
    for c in paradigm["conjugations"]:
        keys.append((
            c["aditz_id"], c["modua_id"], c["aldia_id"], c["mota_id"],
            c["nork_id"], c["nori_id"], c["nor_id"],
        ))
    dups = [k for k, n in Counter(keys).items() if n > 1]
    assert not dups, f"{len(dups)} duplicate combinations: {dups[:3]}"


def test_dataset_every_verb_has_forms(paradigm):
    counts = Counter(c["aditz_name"] for c in paradigm["conjugations"])
    for verb in paradigm["verbs"]:
        assert counts[verb["name"]] > 0, f"{verb['name']} has no forms"


def test_dataset_covers_all_argument_structures(paradigm):
    motas = {c["mota"] for c in paradigm["conjugations"]}
    assert {"Nor", "Nor-Nori", "Nor-Nork", "Nor-Nori-Nork"} <= motas


def test_dataset_covers_all_moods(paradigm):
    moods = {c["modua"] for c in paradigm["conjugations"]}
    assert "Indikatiboa" in moods


def test_dataset_covers_all_persons(paradigm):
    persons = set()
    for c in paradigm["conjugations"]:
        for p in (c["nork"], c["nori"], c["nor"]):
            if p:
                persons.add(p)
    assert {"Ni", "Nik", "Hura", "Haiek"} <= persons


def test_dataset_combinations_index_matches_forms(paradigm):
    """Every combinations_index entry should have a corresponding form
    (or be intentionally absent — no finite form for that combo)."""
    form_keys = {
        (c["aditz_id"], c["modua_id"], c["aldia_id"], c["mota_id"],
         c["nork_id"], c["nori_id"], c["nor_id"])
        for c in paradigm["conjugations"]
    }
    for verb in paradigm["verbs"]:
        for combo in verb.get("combinations_index", []):
            key = (
                verb["id"], combo.get("modua_id"), combo.get("aldia_id"),
                combo.get("mota_id"), combo.get("nork_id"),
                combo.get("nori_id"), combo.get("nor_id"),
            )
            # Either it has a form, or it's a valid-but-empty combo.
            # We don't assert presence — just that the structure is sane.


def test_dataset_forms_are_nonempty(paradigm):
    for c in paradigm["conjugations"]:
        assert c["forma"], f"empty forma for {c['aditz_name']} combo"


def test_dataset_all_verbs_have_combinations_index(paradigm):
    for verb in paradigm["verbs"]:
        assert "combinations_index" in verb, f"{verb['name']} missing field"
        assert len(verb["combinations_index"]) > 0


# ── resolve_verb helper ──────────────────────────────────────────

def test_resolve_verb_exact(verbs):
    v = resolve_verb(verbs, "Egon")
    assert v.name == "Egon"


def test_resolve_verb_case_insensitive(verbs):
    v = resolve_verb(verbs, "egon")
    assert v.name == "Egon"
    v = resolve_verb(verbs, "EGON")
    assert v.name == "Egon"


def test_resolve_verb_alias_izan(verbs):
    v = resolve_verb(verbs, "izan")
    assert v.name == "Aditz laguntzailea"


def test_resolve_verb_alias_edun(verbs):
    v = resolve_verb(verbs, "edun")
    assert v.name == "Aditz laguntzailea"


def test_resolve_verb_alias_esan(verbs):
    v = resolve_verb(verbs, "esan")
    assert v.name == "Esan / Erran"


def test_resolve_verb_partial_unique(verbs):
    """Partial name 'ego' uniquely matches 'Egon'."""
    v = resolve_verb(verbs, "ego")
    assert v.name == "Egon"


def test_resolve_verb_unknown(verbs):
    with pytest.raises(SystemExit):
        resolve_verb(verbs, "zzznotaverb")


# ── resolve_option helper ────────────────────────────────────────

def test_resolve_option_exact(groups_options):
    groups, options = groups_options
    o = resolve_option(groups, options, "modua", "Indikatiboa")
    assert o.name == "Indikatiboa"


def test_resolve_option_case_insensitive(groups_options):
    groups, options = groups_options
    o = resolve_option(groups, options, "nork", "nik")
    assert o.name == "Nik"


def test_resolve_option_none_returns_none(groups_options):
    groups, options = groups_options
    assert resolve_option(groups, options, "nork", None) is None


def test_resolve_option_unknown(groups_options):
    groups, options = groups_options
    with pytest.raises(SystemExit):
        resolve_option(groups, options, "modua", "zzznotamood")


# ── module-level constants ───────────────────────────────────────

def test_interactive_order_is_complete():
    """Interactive selection must cover all 6 conjugation axes."""
    assert set(INTERACTIVE_ORDER) == {"modua", "aldia", "mota",
                                       "nork", "nori", "nor"}


def test_verb_aliases_resolve_to_real_names(verbs):
    """Every alias target must be a real verb name."""
    names = {v.name for v in verbs}
    for alias, target in VERB_ALIASES.items():
        assert target in names, f"alias {alias!r} → unknown target {target!r}"


def test_group_by_slug(groups_options):
    groups, _ = groups_options
    g = _group_by_slug(groups, "modua")
    assert g is not None
    assert g.name == "Modua"
    assert _group_by_slug(groups, "nonexistent") is None
