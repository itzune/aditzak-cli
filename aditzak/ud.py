"""UD feature extraction for Basque verb conjugations.

Maps the six aditzak.eus conjugation axes — **Modua** (mood), **Aldia**
(tense/aspect), **Mota** (argument structure), **Nork** (ergative),
**Nori** (dative), **Nor** (absolutive) — to **Universal Dependencies**
verbal features, validated against UD_Basque-BDT.

UD Basque verb features (per the UD Basque morphology overview,
universaldependencies.org/eu):

  * **Mood** — 5 values attested: ``Ind``, ``Imp``, ``Cnd``, ``Sub``, ``Pot``
  * **Aspect** — ``Imp``, ``Perf``, ``Prog``, ``Prosp``
  * **Tense** — *"There is no tense feature."* Basque clauses express
    **aspect**, not tense. (See soft-spot below.)
  * **Person** / **Number** — layered: ``Person[abs]``, ``Person[erg]``,
    ``Person[dat]`` + ``Number[abs]``, ``Number[erg]``, ``Number[dat]``
    (Basque finite verbs show polypersonal agreement).
  * **VerbForm** — ``Fin`` (all aditzak.eus forms are finite).

Authority: aditzak.eus axis names are Basque-native; UD is an
interoperability *projection*. EBE remains the normative grammar source
(AGENTS.md). All mappings below are mechanical projections of the
aditzak.eus axis *names* — they do not reinterpret Basque grammar.

Soft-spots (flagged for user review — see module docs / CHANGELOG):

  1. **Aldia → Aspect (no Tense).** Aldia is tense-like (Orain=present,
     Lehen=past) but UD Basque has no Tense, so we project to Aspect.
     Lehen→Perf is a *pragmatic* approximation to preserve the
     Orain/Lehen distinction — the Basque synthetic past is traditionally
     imperfective. Confirm against BDT synthetic-form tokens (rare in BDT).
  2. **Baldintza → Mood=Cnd.** Baldintza is an *Aldia* (tense-slot) value
     that is semantically a mood (conditional); it overrides the
     Modua-derived Mood.
  3. **Hipotetikoa** (hypothetical, ~160 forms, mostly with Ahalera) has
     no clean UD Mood value; left unmapped (inherits the Modua Mood).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# ── Modua (mood) → UD Mood ───────────────────────────────────────
# "Ahalera" = potential (ahal = ability) → Pot. This corrects POS-bomb's
# earlier Ahalera→Cnd: BDT attests Pot, and the conditional (Baldintza)
# is the separate Cnd (see ALDIA_TO_MOOD below).
MODUA_TO_MOOD: dict[str, str] = {
    "Indikatiboa": "Ind",
    "Ahalera": "Pot",
    "Subjuntiboa": "Sub",
    "Agintera": "Imp",
}

# ── Aldia (tense/aspect) → UD Aspect ─────────────────────────────
# Basque has no Tense feature; Aldia projects to Aspect.
# (Soft-spot: Lehen→Perf is pragmatic; see module docstring.)
ALDIA_TO_ASPECT: dict[str, str] = {
    "Orain": "Imp",             # present = imperfective
    "Lehen": "Perf",            # past (pragmatic; see soft-spot #1)
    "Ondorioa (orain)": "Perf", # present resultative
    "Ondorioa (lehen)": "Perf", # past resultative
}

# Aldia values that are semantically a MOOD and override Modua:
ALDIA_TO_MOOD: dict[str, str] = {
    "Baldintza": "Cnd",         # conditional (soft-spot #2)
    # "Hipotetikoa": no clean UD value (soft-spot #3); inherits Modua Mood.
}

# ── Mota (argument structure) → agreement layers ────────────────
# Not a UD feature itself; determines which Person/Number layers are
# present (polypersonal agreement). Recorded as provenance.
MOTA_LAYERS: dict[str, tuple[str, ...]] = {
    "Nor": ("abs",),
    "Nor-Nori": ("abs", "dat"),
    "Nor-Nork": ("abs", "erg"),
    "Nor-Nori-Nork": ("abs", "dat", "erg"),
}

# ── Pronoun → (Person, Number) ───────────────────────────────────
# The same pronoun maps to the same (Person, Number) regardless of which
# axis it appears in — Nork/Nori/Nor differ only in the layer ([erg]/[dat]
# / [abs]) they fill. BDT does not annotate Polite, so the hi/zu formal
# distinction is not projected (documented soft-spot).
PRONOUN_TO_PERSON_NUMBER: dict[str, tuple[str, str]] = {
    # 1st person
    "Ni": ("1", "Sing"), "Niri": ("1", "Sing"), "Nik": ("1", "Sing"),
    "Gu": ("1", "Plur"), "Guri": ("1", "Plur"), "Guk": ("1", "Plur"),
    # 2nd person
    "Hi": ("2", "Sing"), "Hiri": ("2", "Sing"), "Hik": ("2", "Sing"),
    "Zu": ("2", "Sing"), "Zuri": ("2", "Sing"), "Zuk": ("2", "Sing"),
    "Zuek": ("2", "Plur"), "Zuei": ("2", "Plur"),
    # 3rd person
    "Hura": ("3", "Sing"), "Hari": ("3", "Sing"), "Hark": ("3", "Sing"),
    "Haiek": ("3", "Plur"), "Haiei": ("3", "Plur"),
}

# The aditzak.eus "Aditz laguntzailea" is the izan/edun auxiliary → AUX.
AUXILIARY_VERB_NAMES = {"Aditz laguntzailea"}


# ── core extraction ──────────────────────────────────────────────

def feats_for_combination(
    *,
    modua: str | None,
    aldia: str | None,
    mota: str | None,
    nork: str | None = None,
    nori: str | None = None,
    nor: str | None = None,
    is_auxiliary: bool = False,
) -> tuple[str, dict[str, str]]:
    """Project an aditzak.eus combination to ``(upos, feats)``.

    Args are the aditzak.eus axis *name* strings (e.g. ``modua="Indikatiboa"``,
    ``aldia="Orain"``, ``mota="Nor-Nork"``, ``nork="Nik"``, ``nor="Hura"``).

    Returns ``(upos, feats)`` where ``upos`` is ``"AUX"`` for the
    auxiliary, else ``"VERB"``; ``feats`` is a UD feature dict.

    Unknown axis values are silently skipped (a feature is emitted only
    when its source axis is recognized) — this lets partial/edge
    combinations degrade gracefully.
    """
    feats: dict[str, str] = {}

    # Mood: Aldia mood-override (Baldintza→Cnd) takes precedence over Modua.
    mood = (aldia and ALDIA_TO_MOOD.get(aldia)) or (modua and MODUA_TO_MOOD.get(modua))
    if mood:
        feats["Mood"] = mood

    # Aspect: only when Aldia did not set a Mood (avoids Cnd+Aspect clash).
    if aldia and aldia not in ALDIA_TO_MOOD:
        aspect = ALDIA_TO_ASPECT.get(aldia)
        if aspect:
            feats["Aspect"] = aspect

    # Person/Number: layered by Mota (which agreement slots are present).
    layers = MOTA_LAYERS.get(mota or "", ())
    pronouns = {"erg": nork, "dat": nori, "abs": nor}
    for layer in layers:
        pn = PRONOUN_TO_PERSON_NUMBER.get(pronouns.get(layer) or "")
        if pn:
            person, number = pn
            feats[f"Person[{layer}]"] = person
            feats[f"Number[{layer}]"] = number

    # All aditzak.eus forms are finite.
    feats["VerbForm"] = "Fin"

    upos = "AUX" if is_auxiliary else "VERB"
    return upos, feats


# ── ConjugationAnalysis dataclass ────────────────────────────────

def _feats_str(feats: dict[str, str]) -> str:
    if not feats:
        return "_"
    return "|".join(f"{k}={v}" for k, v in sorted(feats.items()))


@dataclass(frozen=True)
class ConjugationAnalysis:
    """A conjugated Basque verb form with UD features.

    Combines the aditzak.eus form (``form`` / ``form_hika``) with a UD
    feature structure (``upos`` + ``feats``), retaining the aditzak.eus
    axis names as provenance.
    """

    form: str | None
    form_hika: str | None
    lemma: str               # verb name (e.g. "Egon", "Aditz laguntzailea")
    upos: str                # "VERB" | "AUX"
    feats: dict[str, str]
    # aditzak.eus provenance (Basque-native axis names)
    modua: str
    aldia: str
    mota: str
    nork: str | None = None
    nori: str | None = None
    nor: str | None = None
    source: str = "lexicon"  # aditzak.eus is a curated lexicon

    @property
    def feats_str(self) -> str:
        """CoNLL-U FEATS field (alphabetical, ``|``-joined)."""
        return _feats_str(self.feats)

    def to_conllu(self, tok_id: int = 1) -> str:
        """Serialize as a 10-column CoNLL-U token line."""
        cols = [
            str(tok_id),
            self.form or "_",
            self.lemma,
            self.upos,
            "_",                 # XPOS
            self.feats_str,
            "_", "_", "_", "_",  # HEAD, DEPREL, DEPS, MISC
        ]
        return "\t".join(cols)

    def to_dict(self) -> dict[str, Any]:
        return {
            "form": self.form,
            "form_hika": self.form_hika,
            "lemma": self.lemma,
            "upos": self.upos,
            "feats": dict(self.feats),
            "feats_str": self.feats_str,
            "modua": self.modua,
            "aldia": self.aldia,
            "mota": self.mota,
            "nork": self.nork,
            "nori": self.nori,
            "nor": self.nor,
            "source": self.source,
        }


def analyze_combination(
    *,
    verb_name: str,
    modua: str | None,
    aldia: str | None,
    mota: str | None,
    nork: str | None = None,
    nori: str | None = None,
    nor: str | None = None,
    form: str | None = None,
    form_hika: str | None = None,
) -> ConjugationAnalysis:
    """Build a :class:`ConjugationAnalysis` from an aditzak.eus combination.

    Args are the axis *name* strings plus the resulting ``form`` /
    ``form_hika`` (from a lookup). The UD features are derived via
    :func:`feats_for_combination`.
    """
    is_aux = verb_name in AUXILIARY_VERB_NAMES
    upos, feats = feats_for_combination(
        modua=modua, aldia=aldia, mota=mota,
        nork=nork, nori=nori, nor=nor, is_auxiliary=is_aux,
    )
    return ConjugationAnalysis(
        form=form,
        form_hika=form_hika,
        lemma=verb_name,
        upos=upos,
        feats=feats,
        modua=modua or "",
        aldia=aldia or "",
        mota=mota or "",
        nork=nork,
        nori=nori,
        nor=nor,
    )
