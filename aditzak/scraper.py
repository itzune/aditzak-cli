"""Full-paradigm scraper for aditzak.eus.

Collects every conjugated verb form across all verbs and all valid
combinations (Mood × Tense × Argument-structure × Person), denormalizes
each row with human-readable names, and writes the result to
``data/paradigm.json``.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from .client import AditzakClient
from .models import Option, Verb

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PARADIGM_PATH = DATA_DIR / "paradigm.json"


def _opt_name(opts_by_id: dict[int, Option], oid: int | None) -> str | None:
    if oid is None:
        return None
    o = opts_by_id.get(oid)
    return o.name if o else None


def _row(verb: Verb, combo: dict[str, Any], forma: str | None,
         forma_hika: str | None, opts_by_id: dict[int, Option]) -> dict[str, Any]:
    return {
        "aditz_id": verb.id,
        "aditz_name": verb.name,
        "modua_id": combo.get("modua_id"),
        "modua": _opt_name(opts_by_id, combo.get("modua_id")),
        "aldia_id": combo.get("aldia_id"),
        "aldia": _opt_name(opts_by_id, combo.get("aldia_id")),
        "mota_id": combo.get("mota_id"),
        "mota": _opt_name(opts_by_id, combo.get("mota_id")),
        "nork_id": combo.get("nork_id"),
        "nork": _opt_name(opts_by_id, combo.get("nork_id")),
        "nori_id": combo.get("nori_id"),
        "nori": _opt_name(opts_by_id, combo.get("nori_id")),
        "nor_id": combo.get("nor_id"),
        "nor": _opt_name(opts_by_id, combo.get("nor_id")),
        "forma": forma,
        "forma_hika": forma_hika,
    }


def scrape_all(
    output_path: Path | str | None = None,
    max_workers: int = 6,
    client: AditzakClient | None = None,
) -> dict[str, Any]:
    """Scrape every verb × combination from aditzak.eus.

    Returns the full paradigm as a dict and writes it to ``output_path``
    (default: ``data/paradigm.json``).
    """
    client = client or AditzakClient()
    output_path = Path(output_path) if output_path else PARADIGM_PATH
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print("Fetching verb list and conjugation axes...")
    verbs = client.get_verbs()
    groups, options = client.get_groups()
    opts_by_id = {o.id: o for o in options}

    tasks: list[tuple[Verb, dict[str, Any]]] = []
    seen_combos: set[tuple] = set()
    for verb in verbs:
        for combo in verb.combinations_index:
            # The source API can list the same combination more than once
            # (e.g. Ekarri has 39 Nor-Nork combos tripled). Dedupe so we
            # don't waste requests or store duplicate rows.
            key = (
                verb.id,
                combo.get("modua_id"),
                combo.get("aldia_id"),
                combo.get("mota_id"),
                combo.get("nork_id"),
                combo.get("nori_id"),
                combo.get("nor_id"),
            )
            if key in seen_combos:
                continue
            seen_combos.add(key)
            tasks.append((verb, combo))

    total = len(tasks)
    print(
        f"Scraping {total} conjugation combinations across {len(verbs)} verbs "
        f"(max_workers={max_workers})..."
    )

    conjugations: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    done = 0

    def fetch(task: tuple[Verb, dict[str, Any]]):
        verb, combo = task
        try:
            c = client.get_combination(verb.id, **combo)
            return verb, combo, c, None
        except Exception as e:  # noqa: BLE001
            return verb, combo, None, str(e)

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = [ex.submit(fetch, t) for t in tasks]
        for fut in as_completed(futures):
            verb, combo, conj, err = fut.result()
            done += 1
            if err:
                errors.append(
                    {"aditz_id": verb.id, "aditz_name": verb.name,
                     "combination": combo, "error": err}
                )
            elif conj and conj.forma:
                conjugations.append(
                    _row(verb, combo, conj.forma, conj.forma_hika, opts_by_id)
                )
            if done % 200 == 0 or done == total:
                print(
                    f"  [{done}/{total}] forms collected: {len(conjugations)}, "
                    f"errors: {len(errors)}"
                )

    conjugations.sort(
        key=lambda r: (
            r["aditz_id"],
            r["modua_id"] or 0,
            r["aldia_id"] or 0,
            r["mota_id"] or 0,
            r["nork_id"] or 0,
            r["nori_id"] or 0,
            r["nor_id"] or 0,
        )
    )

    paradigm = {
        "source": "https://aditzak.eus",
        "credit": "Garikoitz Knörren (aditzak.eus) — data scraped via the public JSON API",
        "description": (
            "Full Basque verb conjugation paradigm: every finite form across "
            "mood, tense, argument structure (Nor / Nor-Nori / Nor-Nork / "
            "Nor-Nori-Nork) and person for the 12 synthetic verbs."
        ),
        "verb_count": len(verbs),
        "combination_count": total,
        "form_count": len(conjugations),
        "verbs": [
            {
                "id": v.id,
                "name": v.name,
                "slug": v.slug,
                "is_default": v.is_default,
                "combination_count": len(v.combinations_index),
                "combinations_index": v.combinations_index,
            }
            for v in verbs
        ],
        "groups": [
            {"id": g.id, "name": g.name, "slug": g.slug, "order": g.order}
            for g in sorted(groups, key=lambda x: x.order)
        ],
        "options": [
            {"id": o.id, "group_id": o.group_id, "name": o.name, "slug": o.slug}
            for o in options
        ],
        "conjugations": conjugations,
    }
    if errors:
        paradigm["error_count"] = len(errors)
        paradigm["errors"] = errors

    output_path.write_text(
        json.dumps(paradigm, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nWrote {len(conjugations)} conjugations → {output_path}")
    print(f"  {len(verbs)} verbs, {len(groups)} groups, {len(options)} options")
    if errors:
        print(f"  ⚠ {len(errors)} errors (see 'errors' field in output)")
    return paradigm


if __name__ == "__main__":
    scrape_all()
