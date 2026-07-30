"""HTTP client for the aditzak.eus public JSON API."""
from __future__ import annotations

from typing import Any

import requests

from .models import Conjugation, Group, Option, Verb

BASE_URL = "https://aditzak.eus"
API_PREFIX = "/public"
USER_AGENT = "aditzak-cli/0.1 (+https://github.com/itzune/aditzak-cli)"


class AditzakClient:
    """Thin client over the aditzak.eus JSON API.

    Endpoints (all under /public):
      GET  /aditzak        → list of conjugatable verbs
      GET  /groups         → conjugation axes (groups) + their options
      POST /combination    → the finite verb form for a given combination

    Note: the server rejects the default urllib/requests User-Agent with
    HTTP 403, so a real User-Agent header is required.
    """

    def __init__(self, base_url: str = BASE_URL, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": USER_AGENT, "Accept": "application/json"}
        )

    def _get(self, path: str) -> Any:
        url = f"{self.base_url}{path}"
        r = self.session.get(url, timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        url = f"{self.base_url}{path}"
        r = self.session.post(url, json=payload, timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def get_verbs(self) -> list[Verb]:
        """Return all conjugatable verbs."""
        data = self._get(f"{API_PREFIX}/aditzak")
        return [Verb.from_dict(v) for v in data]

    def get_groups(self) -> tuple[list[Group], list[Option]]:
        """Return (groups, options). Groups are the conjugation axes;
        options are the selectable values within each group."""
        data = self._get(f"{API_PREFIX}/groups")
        groups = [Group.from_dict(g) for g in data["groups"]]
        options = [Option.from_dict(o) for o in data["options"]]
        return groups, options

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
        """Look up the finite verb form for a specific combination of
        verb + mood + tense + argument structure + persons.

        Returns a Conjugation with `forma` (standard batua) and
        `forma_hika` (informal/dialectal variant), either of which may be
        None if the combination has no form.
        """
        payload = {
            "aditz_id": aditz_id,
            "modua_id": modua_id,
            "aldia_id": aldia_id,
            "mota_id": mota_id,
            "nork_id": nork_id,
            "nori_id": nori_id,
            "nor_id": nor_id,
        }
        data = self._post(f"{API_PREFIX}/combination", payload)
        return Conjugation.from_dict(data)
