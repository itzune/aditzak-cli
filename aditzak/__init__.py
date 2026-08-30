"""aditzak-cli: Basque verb conjugation lookup + UD-native structured output.

A client and CLI for the aditzak.eus public JSON API, plus a scraper that
collects every conjugated verb form across the full Basque agreement
paradigm (Mood × Tense × Argument-structure × Person), and a **Universal
Dependencies** feature projector that maps each conjugation to UD verbal
features (``Mood``, ``Aspect``, ``Person[abs/erg/dat]``, ``Number[...]``,
``VerbForm``) with CoNLL-U serialization.

Works **offline by default** using a bundled dataset
(``data/paradigm.json``); use ``--online`` or the :class:`AditzakClient`
directly for live API access.

Data source: https://aditzak.eus — a project by Garikoitz Knörren.

Programmatic API
----------------
::

    from aditzak import OfflineStore, analyze_combination

    store = OfflineStore()
    conj = store.get_combination(aditz_id=35, modua_id=1, aldia_id=5,
                                 mota_id=11, nork_id=14, nor_id=30)
    # → Conjugation(forma="dut")

    a = analyze_combination(verb_name="Aditz laguntzailea",
                            modua="Indikatiboa", aldia="Orain",
                            mota="Nor-Nork", nork="Nik", nor="Hura",
                            form=conj.forma)
    a.upos        # → "AUX"
    a.feats       # → {"Mood":"Ind","Aspect":"Imp","Person[abs]":"3", ...}
    a.to_conllu() # → "1\\tdut\\tAditz laguntzailea\\tAUX\\t_\\t...\\t_\\t..."

CLI
---
::

    aditzak conjugate -v egon --mood indikatiboa --tense orain \\
        --type nor-nork --nork nik --nor hura --ud
    aditzak conjugate -v izan --mood indikatiboa --tense orain \\
        --type nor-nork --nork nik --nor hura --conllu
    aditzak search dut --ud
"""

from .client import AditzakClient
from .models import Conjugation, Group, Option, Verb
from .store import OfflineStore
from .ud import (
    ConjugationAnalysis,
    analyze_combination,
    feats_for_combination,
)

__version__ = "3.0.0"

__all__ = [
    "AditzakClient",
    "OfflineStore",
    "Conjugation",
    "Group",
    "Option",
    "Verb",
    # v3 UD projection
    "ConjugationAnalysis",
    "analyze_combination",
    "feats_for_combination",
]
