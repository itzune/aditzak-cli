"""aditzak-cli: Basque verb conjugation lookup and full-paradigm scraper.

A client and CLI for the aditzak.eus public JSON API, plus a scraper that
collects every conjugated verb form across the full Basque agreement paradigm
(Mood × Tense × Argument-structure × Person).

Works **offline by default** using a bundled dataset (``data/paradigm.json``);
use ``--online`` or the :class:`AditzakClient` directly for live API access.

Data source: https://aditzak.eus — a project by Garikoitz Knörren.
"""

from .client import AditzakClient
from .models import Conjugation, Group, Option, Verb
from .store import OfflineStore

__version__ = "0.1.0"

__all__ = [
    "AditzakClient",
    "OfflineStore",
    "Conjugation",
    "Group",
    "Option",
    "Verb",
]
