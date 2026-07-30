"""Smoke tests for the aditzak client and scraper (network-dependent)."""
from __future__ import annotations

import pytest

from aditzak.client import AditzakClient


@pytest.fixture(scope="module")
def client() -> AditzakClient:
    return AditzakClient()


@pytest.fixture(scope="module")
def verbs(client: AditzakClient):
    return client.get_verbs()


@pytest.fixture(scope="module")
def groups_options(client: AditzakClient):
    return client.get_groups()


def test_verbs_loaded(verbs):
    assert len(verbs) == 12
    names = [v.name for v in verbs]
    assert "Aditz laguntzailea" in names
    assert "Egon" in names


def test_auxiliary_has_full_paradigm(verbs):
    aux = next(v for v in verbs if v.name == "Aditz laguntzailea")
    # The auxiliary covers the full agreement paradigm (1,000+ combinations).
    assert len(aux.combinations_index) > 1000


def test_groups_loaded(groups_options):
    groups, options = groups_options
    slugs = {g.slug for g in groups}
    assert {"modua", "aldia", "mota", "nork", "nori", "nor"} <= slugs


def test_persons_present(groups_options):
    _groups, options = groups_options
    names = {o.name for o in options}
    assert {"Nik", "Ni", "Hura", "Haiek"} <= names


def test_combination_ni_naiz(client: AditzakClient, groups_options):
    """Indikatiboa / Orain / Nor / Ni → 'naiz' (auxiliary)."""
    _groups, options = groups_options
    by_name = {o.name: o for o in options}

    aux = client.get_verbs()
    verb = next(v for v in aux if v.name == "Aditz laguntzailea")

    conj = client.get_combination(
        aditz_id=verb.id,
        modua_id=by_name["Indikatiboa"].id,
        aldia_id=by_name["Orain"].id,
        mota_id=by_name["Nor"].id,
        nor_id=by_name["Ni"].id,
    )
    assert conj.forma == "naiz"


def test_combination_nik_dut(client: AditzakClient, groups_options):
    """Indikatiboa / Orain / Nor-Nork / Nik+Hura → 'dut' (auxiliary)."""
    _groups, options = groups_options
    by_name = {o.name: o for o in options}

    verb = next(v for v in client.get_verbs() if v.name == "Aditz laguntzailea")

    conj = client.get_combination(
        aditz_id=verb.id,
        modua_id=by_name["Indikatiboa"].id,
        aldia_id=by_name["Orain"].id,
        mota_id=by_name["Nor-Nork"].id,
        nork_id=by_name["Nik"].id,
        nor_id=by_name["Hura"].id,
    )
    assert conj.forma == "dut"
