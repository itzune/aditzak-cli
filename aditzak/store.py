"""Offline data store — reads the scraped paradigm.json dataset.

Mirrors the :class:`~aditzak.client.AditzakClient` interface
(``get_verbs``, ``get_groups``, ``get_combination``) so the CLI can use
either the live API or the local dataset interchangeably. This is what
makes ``aditzak`` work fully offline after a single ``aditzak scrape``.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from .models import Conjugation, Group, Option, Verb
from .scraper import PARADIGM_PATH


class OfflineStore:
    """Local data source backed by ``data/paradigm.json``.

    Loads verbs (with their ``combinations_index``), conjugation axes
    (groups + options), and builds an index for O(1) form lookup. If the
    dataset predates the ``combinations_index`` field, it is reconstructed
    from the conjugation rows so old scrapes keep working.
    """

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path else PARADIGM_PATH
        if not self.path.exists():
            raise FileNotFoundError(
                f"No dataset at {self.path}. Run `aditzak scrape` first, "
                "or use --online to query the live aditzak.eus API."
            )
        self._data: dict[str, Any] | None = None
        self._verbs: list[Verb] | None = None
        self._groups: tuple[list[Group], list[Option]] | None = None
        self._combo_index: dict[tuple, Conjugation] | None = None

    @property
    def data(self) -> dict[str, Any]:
        if self._data is None:
            self._data = json.loads(self.path.read_text(encoding="utf-8"))
        return self._data

    def get_verbs(self) -> list[Verb]:
        if self._verbs is None:
            raw_verbs = self.data["verbs"]
            needs_recon = any("combinations_index" not in v for v in raw_verbs)
            if needs_recon:
                self._verbs = self._verbs_with_reconstructed_index(raw_verbs)
            else:
                self._verbs = [Verb.from_dict(v) for v in raw_verbs]
        return self._verbs

    def _verbs_with_reconstructed_index(
        self, raw_verbs: list[dict[str, Any]]
    ) -> list[Verb]:
        """Reconstruct combinations_index from conjugation rows (for
        datasets scraped before the field was saved)."""
        combos_by_verb: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for c in self.data["conjugations"]:
            combos_by_verb[c["aditz_id"]].append(
                {
                    "modua_id": c.get("modua_id"),
                    "aldia_id": c.get("aldia_id"),
                    "mota_id": c.get("mota_id"),
                    "nork_id": c.get("nork_id"),
                    "nori_id": c.get("nori_id"),
                    "nor_id": c.get("nor_id"),
                }
            )
        verbs = []
        for v in raw_verbs:
            v = dict(v)
            v["combinations_index"] = combos_by_verb.get(v["id"], [])
            verbs.append(Verb.from_dict(v))
        return verbs

    def get_groups(self) -> tuple[list[Group], list[Option]]:
        if self._groups is None:
            groups = [Group.from_dict(g) for g in self.data["groups"]]
            options = [Option.from_dict(o) for o in self.data["options"]]
            self._groups = (groups, options)
        return self._groups

    def _build_index(self) -> dict[tuple, Conjugation]:
        if self._combo_index is None:
            idx: dict[tuple, Conjugation] = {}
            for c in self.data["conjugations"]:
                key = (
                    c["aditz_id"],
                    c.get("modua_id"),
                    c.get("aldia_id"),
                    c.get("mota_id"),
                    c.get("nork_id"),
                    c.get("nori_id"),
                    c.get("nor_id"),
                )
                idx[key] = Conjugation(
                    id=c.get("id"),
                    forma=c.get("forma"),
                    forma_hika=c.get("forma_hika"),
                )
            self._combo_index = idx
        return self._combo_index

    def get_combination(
        self,
        aditz_id: int,
        modua_id: int,
        aldia_id: int,
        mota_id: int,
        nork_id: int | None = None,
        nori_id: int | None = None,
        nor_id: int | None = None,
    ) -> Conjugation:
        """Look up a conjugated form from the local dataset.

        Returns a :class:`~aditzak.models.Conjugation` with
        ``forma=None`` if the combination is not in the dataset (e.g. an
        invalid combination, or one that produces no finite form).
        """
        idx = self._build_index()
        key = (aditz_id, modua_id, aldia_id, mota_id, nork_id, nori_id, nor_id)
        if key in idx:
            return idx[key]
        return Conjugation(id=None, forma=None, forma_hika=None)
