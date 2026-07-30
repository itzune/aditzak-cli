"""Tests for the aditzak client (online) and offline store."""
from __future__ import annotations

import pytest

from aditzak.client import AditzakClient
from aditzak.scraper import PARADIGM_PATH
from aditzak.store import OfflineStore


# ── online tests (require network) ───────────────────────────────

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


# ── offline tests (no network, use bundled dataset) ──────────────

@pytest.fixture(scope="module")
def store() -> OfflineStore:
    if not PARADIGM_PATH.exists():
        pytest.skip(f"no dataset at {PARADIGM_PATH} — run `aditzak scrape`")
    return OfflineStore()


def test_offline_verbs(store: OfflineStore):
    verbs = store.get_verbs()
    assert len(verbs) == 12
    names = [v.name for v in verbs]
    assert "Aditz laguntzailea" in names
    assert "Egon" in names


def test_offline_verbs_have_combinations_index(store: OfflineStore):
    verbs = store.get_verbs()
    for v in verbs:
        assert len(v.combinations_index) > 0, f"{v.name} has empty combinations_index"


def test_offline_groups(store: OfflineStore):
    groups, options = store.get_groups()
    slugs = {g.slug for g in groups}
    assert {"modua", "aldia", "mota", "nork", "nori", "nor"} <= slugs
    names = {o.name for o in options}
    assert {"Nik", "Ni", "Hura", "Haiek"} <= names


def test_offline_naiz(store: OfflineStore):
    """Indikatiboa / Orain / Nor / Ni → 'naiz' (offline lookup)."""
    groups, options = store.get_groups()
    by_name = {o.name: o for o in options}
    verb = next(v for v in store.get_verbs() if v.name == "Aditz laguntzailea")

    conj = store.get_combination(
        aditz_id=verb.id,
        modua_id=by_name["Indikatiboa"].id,
        aldia_id=by_name["Orain"].id,
        mota_id=by_name["Nor"].id,
        nor_id=by_name["Ni"].id,
    )
    assert conj.forma == "naiz"


def test_offline_dut(store: OfflineStore):
    """Indikatiboa / Orain / Nor-Nork / Nik+Hura → 'dut' (offline lookup)."""
    groups, options = store.get_groups()
    by_name = {o.name: o for o in options}
    verb = next(v for v in store.get_verbs() if v.name == "Aditz laguntzailea")

    conj = store.get_combination(
        aditz_id=verb.id,
        modua_id=by_name["Indikatiboa"].id,
        aldia_id=by_name["Orain"].id,
        mota_id=by_name["Nor-Nork"].id,
        nork_id=by_name["Nik"].id,
        nor_id=by_name["Hura"].id,
    )
    assert conj.forma == "dut"


def test_offline_matches_online(client: AditzakClient, store: OfflineStore,
                                 groups_options):
    """Every form in the online API should match the offline dataset."""
    online_verbs = client.get_verbs()
    _groups, online_options = groups_options
    online_opts_by_id = {o.id: o for o in online_options}

    mismatches = []
    checked = 0
    for verb in online_verbs:
        for combo in verb.combinations_index:
            online_conj = client.get_combination(verb.id, **combo)
            if not online_conj.forma:
                continue
            offline_conj = store.get_combination(verb.id, **combo)
            checked += 1
            if offline_conj.forma != online_conj.forma:
                mismatches.append(
                    f"{verb.name} {combo}: online={online_conj.forma!r} "
                    f"offline={offline_conj.forma!r}"
                )
            if checked >= 50:  # spot-check 50 forms
                break
        if checked >= 50:
            break
    assert not mismatches, "; ".join(mismatches[:5])
