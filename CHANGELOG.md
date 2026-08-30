# Changelog

All notable changes to aditzak-cli are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [3.0.0] — UD-native structured output

A **major addition**: a Universal-Dependencies feature projector that
maps every aditzak.eus conjugation to UD verbal features with CoNLL-U
serialization. No breaking changes to existing lookup/scraper APIs — the
UD projection is purely additive.

### Added
- **`aditzak.ud`** — the feature-extraction module. Maps the six
  aditzak.eus axes to UD features, validated against UD_Basque-BDT:
  - **Modua → Mood**: `Indikatiboa→Ind`, `Ahalera→Pot`, `Subjuntiboa→Sub`,
    `Agintera→Imp`.
  - **Aldia → Aspect** (Basque has **no Tense** feature — see soft-spots):
    `Orain→Imp`, `Lehen→Perf`, `Ondorioa→Perf`. `Baldintza→Mood=Cnd`
    (a tense-slot value that is semantically a mood — overrides Modua).
  - **Mota → agreement layers**: determines which layered features are
    present (`Nor`→`[abs]`, `Nor-Nork`→`[abs]+[erg]`, `Nor-Nori`→
    `[abs]+[dat]`, `Nor-Nori-Nork`→all three).
  - **Nork/Nori/Nor → `Person[erg]`/`[dat]`/`[abs]` + `Number[...]`**:
    polypersonal agreement via UD layered features. 7 persons × 3 axes
    (19 distinct surface forms — `Zuek`/`Haiek` are shared between Nork
    and Nor).
  - `VerbForm=Fin` on all forms (aditzak.eus returns only finite forms).
- **`ConjugationAnalysis` dataclass**: `form`, `lemma`, `upos` (`VERB`/
  `AUX` — the *Aditz laguntzailea* auxiliary is `AUX`), `feats` dict,
  `feats_str` (CoNLL-U FEATS), `to_conllu()` (10-column line),
  `to_dict()` (JSON). Retains aditzak.eus axis names as provenance.
- **`analyze_combination()`** builder + **`feats_for_combination()`** core.
- **CLI `conjugate --ud` / `--conllu` / `--json`**: emit UD features,
  CoNLL-U, or JSON for any conjugation lookup.
- **CLI `search --ud` / `--json`**: enrich reverse-lookup matches with
  UD features.

### Research findings (validated against UD_Basque-BDT)
- **BDT attests 5 Mood values**: `Ind`, `Imp`, `Cnd`, `Sub`, **`Pot`**.
- **`Ahalera → Pot`**, *not* `Cnd`. "Ahalera" = potential (*ahal* =
  ability); the conditional is the separate `Baldintza` (Aldia) → `Cnd`.
  This corrects POS-bomb's earlier `Ahalera→Cnd` mapping. *(POS-bomb
  should adopt this module's mapping.)*
- **BDT has no Tense feature** for Basque ("There is no tense feature" —
  UD Basque morphology overview). Basque clauses express **Aspect**
  (`Imp`/`Perf`/`Prog`/`Prosp`). So Aldia projects to Aspect, not Tense.

### Soft-spots (flagged for user review — see `docs/v3-design.md`)
1. **`Lehen → Aspect=Perf` is pragmatic.** The Basque synthetic past is
   traditionally *imperfective*; we use `Perf` to preserve the
   Orain/Lehen distinction that Tense would normally carry. Confirm
   against BDT synthetic-form tokens (rare in BDT, which is mostly
   periphrastic).
2. **`Baldintza` is an Aldia (tense-slot) value but maps to `Mood=Cnd`**,
   overriding Modua. Documented; defensible but unusual.
3. **`Hipotetikoa`** (hypothetical, ~160 forms, mostly with Ahalera) has
   no clean UD Mood value; left unmapped (inherits the Modua Mood).
4. **No `Polite` feature.** BDT does not annotate `Polite`, so the
   `hi`/`zu` (familiar/formal 2nd person) distinction is not projected.

### Tests
- 46 new UD tests (`tests/test_ud.py`): mapping completeness, layered
  agreement, AUX/VERB, serialization, end-to-end on real scraped forms
  (`dut` → 1sg-erg/3sg-abs AUX; `nabil` → 1sg-abs intransitive VERB).
- Total: 115 pass.

## [0.1.0] — Initial

- aditzak.eus JSON API client, offline store, full-paradigm scraper,
  interactive + direct conjugate, reverse-lookup search. 12 verbs,
  2765 conjugations.
