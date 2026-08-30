# aditzak-cli v3 — Design: UD-native verb feature projection

**Status**: implemented (v3.0.0), purely additive (no breaking changes).  
**Authority**: aditzak.eus provides the conjugation *data* (forms + axis
labels). UD_Basque-BDT (universaldependencies.org/eu) is the reference
for how Basque verb morphology projects to UD features. EBE remains the
normative grammar source (AGENTS.md).

---

## 1. Motivation

v0.1 looked up conjugated forms but emitted **no morphological features**
— a form like `dut` was just a string. NLP tools (spaCy, Stanza, UD
treebanks) need **Universal Dependencies** features: `Mood`,
`Aspect`, `Person[abs/erg/dat]`, `Number[...]`, `VerbForm`, serialized as
**CoNLL-U**. v3 adds a feature projector that derives these from the six
aditzak.eus axes.

aditzak-cli is a **conjugation-table lookup** (form ← axes), not a
morphological generator. So v3 projects *forward* (axes → feats) rather
than reverse-analyzing surface forms (unlike deklina-cli v3's
`analyze()`).

---

## 2. The six axes → UD features

### 2.1 Modua (mood) → `Mood`

| aditzak.eus | UD `Mood` | Note |
|---|---|---|
| Indikatiboa | `Ind` | indicative |
| Ahalera | **`Pot`** | potential (*ahal* = ability) — **not** `Cnd` |
| Subjuntiboa | `Sub` | subjunctive |
| Agintera | `Imp` | imperative |

**Research finding**: BDT attests all 5 Mood values (`Ind`, `Imp`, `Cnd`,
`Sub`, `Pot`). `Ahalera` = potential → `Pot`. The conditional (`Cnd`) is
the separate **Baldintza** Aldia value (§2.2). This corrects POS-bomb's
earlier `Ahalera→Cnd`.

### 2.2 Aldia (tense/aspect) → `Aspect` (+ conditional `Mood`)

**Basque has no Tense feature** ("There is no tense feature" — UD Basque
morphology overview). Aldia is tense-like but projects to **Aspect**.

| aditzak.eus | UD projection | Note |
|---|---|---|
| Orain (present) | `Aspect=Imp` | imperfective |
| Lehen (past) | `Aspect=Perf` | ⚠️ pragmatic (soft-spot #1) |
| Ondorioa (orain) | `Aspect=Perf` | resultative |
| Ondorioa (lehen) | `Aspect=Perf` | resultative |
| Baldintza | `Mood=Cnd` | conditional — overrides Modua (soft-spot #2) |
| Hipotetikoa | *(unmapped)* | inherits Modua Mood (soft-spot #3) |

When `Aldia=Baldintza` sets `Mood=Cnd`, no `Aspect` is emitted (avoids a
`Cnd+Aspect` clash that BDT does not attest for conditionals).

### 2.3 Mota (argument structure) → agreement layers

Not a UD feature itself — it determines **which** layered `Person`/`Number`
features are present (Basque polypersonal agreement):

| Mota | Layers | Example |
|---|---|---|
| Nor | `[abs]` | intransitive: *nabil* (I go) |
| Nor-Nori | `[abs]` `[dat]` | dative-intransitive |
| Nor-Nork | `[abs]` `[erg]` | transitive: *dut* (I have it) |
| Nor-Nori-Nork | `[abs]` `[dat]` `[erg]` | ditransitive |

### 2.4 Nork / Nori / Nor (persons) → `Person[…]` + `Number[…]`

The same pronoun maps to the same `(Person, Number)` regardless of axis —
Nork/Nori/Nor differ only in the layer (`[erg]`/`[dat]`/`[abs]`):

| Pronoun | Person | Number |
|---|---|---|
| Ni / Niri / Nik | 1 | Sing |
| Hi / Hiri / Hik | 2 | Sing |
| Hura / Hari / Hark | 3 | Sing |
| Gu / Guri / Guk | 1 | Plur |
| Zu / Zuri / Zuk | 2 | Sing |
| Zuek / Zuei | 2 | Plur |
| Haiek / Haiei | 3 | Plur |

19 distinct surface forms (7×3 minus 2: `Zuek` and `Haiek` are shared
between Nork and Nor). `VerbForm=Fin` is always emitted (aditzak.eus
returns only finite forms).

**No `Polite`**: BDT does not annotate `Polite`, so the *hi* (familiar)
vs *zu* (formal) 2nd-person distinction is not projected (soft-spot #4).

---

## 3. `ConjugationAnalysis` dataclass

```python
@dataclass(frozen=True)
class ConjugationAnalysis:
    form: str | None            # "dut"
    form_hika: str | None       # dialectal variant
    lemma: str                  # "Aditz laguntzailea"
    upos: str                   # "VERB" | "AUX" (auxiliary → AUX)
    feats: dict[str, str]       # {"Mood":"Ind","Person[erg]":"1",...}
    # aditzak.eus provenance:
    modua: str; aldia: str; mota: str
    nork: str | None; nori: str | None; nor: str | None
    source: str = "lexicon"
```

| Method | Output |
|---|---|
| `.feats_str` | `Aspect=Imp\|Mood=Ind\|Number[abs]=Sing\|...` (alphabetical) |
| `.to_conllu(id=1)` | `1⇥dut⇥Aditz laguntzailea⇥AUX⇥_⇥Aspect=Imp\|...⇥_⇥_⇥_⇥_` |
| `.to_dict()` | JSON-serializable |

The *Aditz laguntzailea* (izan/edun auxiliary) is `UPOS=AUX`; all other
verbs are `VERB`.

---

## 4. Soft-spots (flagged for user review)

These are meaning-based projections. The clean parts (Mood from Modua;
Person/Number from Nork/Nori/Nor; AUX detection) are well-grounded. The
Aldia→Aspect mapping is approximate and should be confirmed against real
BDT synthetic-form tokens (which are rare — BDT is mostly periphrastic).

1. **`Lehen → Aspect=Perf` is pragmatic.** The Basque synthetic past is
   traditionally *imperfective* (ongoing past); UD Basque lacks Tense, so
   we use `Perf` to preserve the Orain/Lehen distinction. **Action item**:
   find synthetic-form tokens in UD_Basque-BDT and check their attested
   `Aspect`; revise if BDT uses `Imp` for both (in which case the
   Orain/Lehen distinction is genuinely unrecoverable in UD).
2. **`Baldintza` (an Aldia) → `Mood=Cnd`**, overriding Modua. Defensible
   (Basque conditional is a morphological category) but unusual — a
   tense-slot value producing a Mood.
3. **`Hipotetikoa`** (~160 forms, mostly `Ahalera × Hipotetikoa`) has no
   clean UD Mood value; left unmapped (inherits the Modua Mood, i.e. `Pot`).
4. **No `Polite`**: *hi*/*zu* formality not projected (BDT doesn't annotate
   it). A consumer needing it must infer from the pronoun.

---

## 5. Validation

- **Mapping completeness**: 46 UD tests (`tests/test_ud.py`) — all 4 moods,
  all Aldia values, all 19 pronouns, layered agreement per Mota, AUX/VERB,
  serialization, and **end-to-end** on real scraped forms:
  - `dut` → AUX, `Person[erg]=1/Number[erg]=Sing`, `Person[abs]=3`,
    `Mood=Ind`, `Aspect=Imp`. ✓
  - `nabil` → VERB, `Person[abs]=1`, no `[erg]`/`[dat]` (intransitive). ✓
- **No regressions**: 69 existing tests pass unchanged (UD is additive).

---

## 6. What did NOT change

- The scraper, client, store, models — untouched. UD features are derived
  at query time from axis names; `paradigm.json` is not regenerated.
- The `conjugate` / `search` / `list` / `scrape` commands and their
  existing output — `--ud`/`--conllu`/`--json` are additive flags.

---

## 7. POS-bomb cross-reference

POS-bomb's `mapper.py` previously mapped `Ahalera→Cnd`. v3's research
shows `Ahalera→Pot` (BDT attests `Pot`; the conditional is `Baldintza`).
**POS-bomb should adopt `aditzak.ud`'s Mood mapping** (and deklina-cli
v3's `ud.py` for nominal features) as the single source of truth for
itzune's EBE↔UD projections.
