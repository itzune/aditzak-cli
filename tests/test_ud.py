"""Tests for aditzak-cli v3 UD feature projection.

Covers:
  * Modua → Mood (Ind/Pot/Sub/Imp), incl. Ahalera→Pot (not Cnd)
  * Aldia → Aspect (Orain→Imp, Lehen→Perf, Ondorioa→Perf) + Baldintza→Cnd
  * Pronoun → (Person, Number), layered by Mota ([abs]/[erg]/[dat])
  * AUX vs VERB (Aditz laguntzailea → AUX)
  * ConjugationAnalysis serialization (feats_str, to_conllu, to_dict)
  * End-to-end: a real scraped form analyzes to the expected feats
"""
from __future__ import annotations

import json

import pytest

from aditzak.ud import (
    AUXILIARY_VERB_NAMES,
    ALDIA_TO_ASPECT,
    ALDIA_TO_MOOD,
    MODUA_TO_MOOD,
    MOTA_LAYERS,
    PRONOUN_TO_PERSON_NUMBER,
    ConjugationAnalysis,
    analyze_combination,
    feats_for_combination,
)


# ── Modua → Mood ────────────────────────────────────────────────

class TestModuaToMood:
    def test_all_four_moods_mapped(self):
        assert set(MODUA_TO_MOOD) == {"Indikatiboa", "Ahalera", "Subjuntiboa", "Agintera"}

    def test_values_are_ud_mood(self):
        assert MODUA_TO_MOOD == {
            "Indikatiboa": "Ind",
            "Ahalera": "Pot",     # potential, NOT conditional
            "Subjuntiboa": "Sub",
            "Agintera": "Imp",
        }

    def test_ahalera_is_pot_not_cnd(self):
        # BDT attests Pot; the conditional is Baldintza (an Aldia), not Ahalera.
        assert MODUA_TO_MOOD["Ahalera"] == "Pot"


# ── Aldia → Aspect / Mood ───────────────────────────────────────

class TestAldiaMapping:
    def test_orain_is_imperfective(self):
        assert ALDIA_TO_ASPECT["Orain"] == "Imp"

    def test_lehen_is_perfective(self):
        # Soft-spot: pragmatic (synthetic past is trad. imperfective).
        assert ALDIA_TO_ASPECT["Lehen"] == "Perf"

    def test_ondorioa_is_perfective(self):
        assert ALDIA_TO_ASPECT["Ondorioa (orain)"] == "Perf"
        assert ALDIA_TO_ASPECT["Ondorioa (lehen)"] == "Perf"

    def test_baldintza_sets_conditional_mood(self):
        assert ALDIA_TO_MOOD["Baldintza"] == "Cnd"

    def test_baldintza_overrides_modua_mood(self):
        # (Indikatiboa, Baldintza) → Mood=Cnd, no Aspect.
        upos, feats = feats_for_combination(
            modua="Indikatiboa", aldia="Baldintza", mota="Nor", nor="Ni")
        assert feats["Mood"] == "Cnd"
        assert "Aspect" not in feats


# ── Pronoun → (Person, Number) ──────────────────────────────────

class TestPronounMapping:
    @pytest.mark.parametrize("pronoun, person, number", [
        ("Ni", "1", "Sing"), ("Nik", "1", "Sing"), ("Niri", "1", "Sing"),
        ("Hi", "2", "Sing"), ("Hik", "2", "Sing"), ("Hiri", "2", "Sing"),
        ("Hura", "3", "Sing"), ("Hark", "3", "Sing"), ("Hari", "3", "Sing"),
        ("Gu", "1", "Plur"), ("Guk", "1", "Plur"), ("Guri", "1", "Plur"),
        ("Zu", "2", "Sing"), ("Zuk", "2", "Sing"), ("Zuri", "2", "Sing"),
        ("Zuek", "2", "Plur"), ("Zuei", "2", "Plur"),
        ("Haiek", "3", "Plur"), ("Haiei", "3", "Plur"),
    ])
    def test_pronoun_values(self, pronoun, person, number):
        assert PRONOUN_TO_PERSON_NUMBER[pronoun] == (person, number)

    def test_all_pronouns_present(self):
        # 7 persons × 3 axes = 21 slots, but 'Zuek' and 'Haiek' are shared
        # between Nork (erg) and Nor (abs) — same surface form — so the
        # dict deduplicates to 19 distinct surface forms.
        assert len(PRONOUN_TO_PERSON_NUMBER) == 19
        # spot-check the shared forms resolve correctly:
        assert PRONOUN_TO_PERSON_NUMBER["Zuek"] == ("2", "Plur")
        assert PRONOUN_TO_PERSON_NUMBER["Haiek"] == ("3", "Plur")


# ── Mota → agreement layers ─────────────────────────────────────

class TestMotaLayers:
    def test_nor_is_absolutive_only(self):
        assert MOTA_LAYERS["Nor"] == ("abs",)

    def test_nor_nork_adds_ergative(self):
        assert set(MOTA_LAYERS["Nor-Nork"]) == {"abs", "erg"}

    def test_nor_nori_adds_dative(self):
        assert set(MOTA_LAYERS["Nor-Nori"]) == {"abs", "dat"}

    def test_ditransitive_has_all_three(self):
        assert set(MOTA_LAYERS["Nor-Nori-Nork"]) == {"abs", "dat", "erg"}

    def test_layered_features_present_per_mota(self):
        upos, feats = feats_for_combination(
            modua="Indikatiboa", aldia="Orain", mota="Nor-Nork",
            nork="Nik", nor="Hura")
        assert "Person[erg]" in feats and "Person[abs]" in feats
        assert "Person[dat]" not in feats


# ── feats_for_combination ───────────────────────────────────────

class TestFeatsForCombination:
    def test_basic_indicative_present(self):
        upos, feats = feats_for_combination(
            modua="Indikatiboa", aldia="Orain", mota="Nor", nor="Ni")
        assert upos == "VERB"
        assert feats["Mood"] == "Ind"
        assert feats["Aspect"] == "Imp"
        assert feats["Person[abs]"] == "1"
        assert feats["Number[abs]"] == "Sing"
        assert feats["VerbForm"] == "Fin"

    def test_polypersonal_agreement(self):
        upos, feats = feats_for_combination(
            modua="Indikatiboa", aldia="Orain", mota="Nor-Nori-Nork",
            nork="Guk", nori="Haiei", nor="Hura")
        assert feats["Person[erg]"] == "1"
        assert feats["Number[erg]"] == "Plur"
        assert feats["Person[dat]"] == "3"
        assert feats["Number[dat]"] == "Plur"
        assert feats["Person[abs]"] == "3"
        assert feats["Number[abs]"] == "Sing"

    def test_auxiliary_is_aux(self):
        upos, _ = feats_for_combination(
            modua="Indikatiboa", aldia="Orain", mota="Nor-Nork",
            nork="Nik", nor="Hura", is_auxiliary=True)
        assert upos == "AUX"

    def test_non_auxiliary_is_verb(self):
        upos, _ = feats_for_combination(
            modua="Indikatiboa", aldia="Orain", mota="Nor", nor="Ni",
            is_auxiliary=False)
        assert upos == "VERB"

    def test_unknown_axis_degrades_gracefully(self):
        upos, feats = feats_for_combination(
            modua="???", aldia="???", mota="???")
        assert upos == "VERB"
        assert feats == {"VerbForm": "Fin"}

    def test_always_emits_verbform_fin(self):
        _, feats = feats_for_combination(
            modua="Indikatiboa", aldia="Orain", mota="Nor", nor="Ni")
        assert feats["VerbForm"] == "Fin"


# ── ConjugationAnalysis serialization ───────────────────────────

class TestConjugationAnalysis:
    def _sample(self):
        return analyze_combination(
            verb_name="Aditz laguntzailea",
            modua="Indikatiboa", aldia="Orain", mota="Nor-Nork",
            nork="Nik", nor="Hura", form="dut")

    def test_feats_str_alphabetical(self):
        a = self._sample()
        # CoNLL-U convention: alphabetical by feature name.
        assert a.feats_str == ("Aspect=Imp|Mood=Ind|Number[abs]=Sing|"
                               "Number[erg]=Sing|Person[abs]=3|"
                               "Person[erg]=1|VerbForm=Fin")

    def test_to_conllu_columns(self):
        line = self._sample().to_conllu()
        cols = line.split("\t")
        assert len(cols) == 10
        assert cols[0] == "1"
        assert cols[1] == "dut"
        assert cols[2] == "Aditz laguntzailea"
        assert cols[3] == "AUX"
        assert cols[4] == "_"
        assert "Mood=Ind" in cols[5]
        assert cols[6:] == ["_", "_", "_", "_"]

    def test_to_dict_jsonable(self):
        d = self._sample().to_dict()
        json.dumps(d)
        assert d["form"] == "dut"
        assert d["upos"] == "AUX"
        assert d["feats"]["Mood"] == "Ind"
        assert d["source"] == "lexicon"

    def test_provenance_retained(self):
        a = self._sample()
        assert a.modua == "Indikatiboa"
        assert a.aldia == "Orain"
        assert a.mota == "Nor-Nork"
        assert a.nork == "Nik"
        assert a.nor == "Hura"
        assert a.nori is None

    def test_empty_form_serializes(self):
        a = analyze_combination(verb_name="Egon", modua="Indikatiboa",
                                aldia="Orain", mota="Nor", nor="Ni", form=None)
        assert a.to_conllu().split("\t")[1] == "_"


# ── end-to-end: real scraped form ───────────────────────────────

class TestEndToEnd:
    def test_dut_analyzes_to_1sg_erg_3sg_abs(self):
        """'dut' = auxiliary (I have it): 1sg erg, 3sg abs, indicative present."""
        from aditzak.store import OfflineStore
        store = OfflineStore()
        conj = store.get_combination(
            aditz_id=35, modua_id=1, aldia_id=5, mota_id=11,
            nork_id=14, nor_id=30)  # Aditz laguntzailea, Ind, Orain, Nor-Nork, Nik, Hura
        assert conj.forma == "dut"
        a = analyze_combination(
            verb_name="Aditz laguntzailea", modua="Indikatiboa",
            aldia="Orain", mota="Nor-Nork", nork="Nik", nor="Hura",
            form=conj.forma)
        assert a.upos == "AUX"
        assert a.feats["Person[erg]"] == "1"
        assert a.feats["Number[erg]"] == "Sing"
        assert a.feats["Person[abs]"] == "3"
        assert a.feats["Number[abs]"] == "Sing"
        assert a.feats["Mood"] == "Ind"
        assert a.feats["Aspect"] == "Imp"

    def test_nabil_analyzes_to_1sg_abs_intransitive(self):
        """'nabil' = Ibili (I go about): 1sg abs, intransitive."""
        from aditzak.store import OfflineStore
        store = OfflineStore()
        conj = store.get_combination(
            aditz_id=1, modua_id=1, aldia_id=5, mota_id=10, nor_id=28)
        assert conj.forma == "nabil"
        a = analyze_combination(
            verb_name="Ibili", modua="Indikatiboa", aldia="Orain",
            mota="Nor", nor="Ni", form=conj.forma)
        assert a.upos == "VERB"
        assert a.feats["Person[abs]"] == "1"
        assert a.feats["Number[abs]"] == "Sing"
        assert "Person[erg]" not in a.feats
        assert "Person[dat]" not in a.feats
