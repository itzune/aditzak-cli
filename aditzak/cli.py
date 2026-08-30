"""Command-line interface for aditzak-cli.

Works **offline by default** using the bundled ``data/paradigm.json``
dataset. Use ``--online`` to query the live aditzak.eus API instead.

Examples:
  # Interactive mode (offline, mimics the website's filtered dropdowns):
  aditzak conjugate -i
  aditzak conjugate            # no flags ⇒ interactive

  # Direct lookup (offline):
  aditzak conjugate -v egon --mood indikatiboa --tense orain --type nor --nor ni
  aditzak conjugate -v izan --mood indikatiboa --tense orain --type nor-nork \
                       --nork nik --nor hura

  # Online mode (query the live API):
  aditzak conjugate --online -v egon --mood indikatiboa --tense orain --type nor --nor ni

  # List valid values (offline):
  aditzak list verbs
  aditzak list moods

  # Scrape the full paradigm (regenerates the local dataset):
  aditzak scrape

  # Reverse lookup (offline, needs a scraped dataset):
  aditzak search dut
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .client import AditzakClient
from .models import Conjugation, Group, Option, Verb
from .scraper import PARADIGM_PATH, scrape_all
from .store import OfflineStore
from .ud import ConjugationAnalysis, analyze_combination

# Verbs the API lists under different names. "Aditz laguntzailea" is the
# izan/edun auxiliary; users will naturally type "izan" or "edun".
VERB_ALIASES: dict[str, str] = {
    "izan": "Aditz laguntzailea",
    "edun": "Aditz laguntzailea",
    "ukzan": "Aditz laguntzailea",
    "aux": "Aditz laguntzailea",
    "laguntzailea": "Aditz laguntzailea",
    "esan": "Esan / Erran",
    "erran": "Esan / Erran",
}

# Selection order for interactive mode (matches the website).
INTERACTIVE_ORDER = ["modua", "aldia", "mota", "nork", "nori", "nor"]


# ── helpers ──────────────────────────────────────────────────────

def _err(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def get_source(args: argparse.Namespace):
    """Return an offline data store (default) or a live API client."""
    if getattr(args, "online", False):
        return AditzakClient()
    data_path = getattr(args, "data", None)
    try:
        return OfflineStore(path=data_path)
    except FileNotFoundError as e:
        _err(str(e))
    raise RuntimeError  # unreachable


def resolve_verb(verbs: list[Verb], query: str) -> Verb:
    q = query.strip().lower()
    if q in VERB_ALIASES:
        q = VERB_ALIASES[q].lower()
    for v in verbs:
        if v.name.lower() == q or v.slug.lower() == q:
            return v
    matches = [v for v in verbs if q in v.name.lower() or q in v.slug.lower()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        _err(f"ambiguous verb '{query}': {', '.join(v.name for v in matches)}")
    _err(
        f"unknown verb '{query}'. Available: {', '.join(v.name for v in verbs)}"
    )
    raise RuntimeError  # unreachable


def _group_by_slug(groups: list[Group], slug: str) -> Group | None:
    return next((g for g in groups if g.slug == slug), None)


def resolve_option(
    groups: list[Group], options: list[Option], group_slug: str,
    query: str | None,
) -> Option | None:
    if query is None:
        return None
    group = _group_by_slug(groups, group_slug)
    if group is None:
        return None
    group_opts = [o for o in options if o.group_id == group.id]
    q = query.strip().lower()
    for o in group_opts:
        if o.name.lower() == q or o.slug.lower() == q:
            return o
    matches = [
        o for o in group_opts if q in o.name.lower() or q in o.slug.lower()
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        _err(
            f"ambiguous {group.name} '{query}': "
            f"{', '.join(o.name for o in matches)}"
        )
    _err(
        f"unknown {group.name} '{query}'. Available: "
        f"{', '.join(o.name for o in group_opts)}"
    )
    raise RuntimeError  # unreachable


def print_conjugation(
    verb: Verb, conj: Conjugation, context: str = "",
    analysis: ConjugationAnalysis | None = None,
    fmt: str = "text",
) -> None:
    """Print a conjugation result.

    fmt: "text" (default), "ud" (add UD feats), "conllu" (CoNLL-U line),
    "json" (JSON with UD feats).
    """
    if fmt == "json" and analysis is not None:
        import json as _json
        print(_json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2))
        return
    if fmt == "conllu" and analysis is not None:
        print(f"# text = {analysis.form or '_'}")
        print(f"# lemma = {analysis.lemma}  ({analysis.modua} · {analysis.aldia} · {analysis.mota})")
        print(analysis.to_conllu())
        return
    print()
    if context:
        print(f"  {context}")
    print(f"  Aditza : {verb.name}")
    print(f"  Forma  : {conj.forma or '—'}")
    if conj.forma_hika:
        print(f"  Hika   : {conj.forma_hika}")
    if fmt == "ud" and analysis is not None:
        print(f"  UPOS   : {analysis.upos}")
        print(f"  Feats  : {analysis.feats_str}")
    print()


# ── interactive mode (mimics the website's dependent dropdowns) ──

def _active_options(
    verb: Verb, groups: list[Group], options: list[Option],
    chain: dict[str, int], group_slug: str,
) -> list[Option]:
    """Return options for `group_slug` that are reachable given the current
    selection `chain` (slug → option_id), using the verb's
    combinations_index exactly like the website."""
    group = _group_by_slug(groups, group_slug)
    if group is None:
        return []
    group_opts = [o for o in options if o.group_id == group.id]
    result: list[Option] = []
    for o in group_opts:
        for combo in verb.combinations_index:
            ok = all(combo.get(f"{s}_id") == oid for s, oid in chain.items())
            if ok and combo.get(f"{group_slug}_id") == o.id:
                result.append(o)
                break
    return result


def pick_verb_interactive(verbs: list[Verb]) -> Verb:
    print("\nAditzak (verbs):")
    for i, v in enumerate(verbs, 1):
        flag = " (lehenetsia)" if v.is_default else ""
        print(f"  {i:>2}. {v.name}{flag}  [{len(v.combinations_index)} forma]")
    while True:
        choice = input(f"\nAukeratu aditza [1-{len(verbs)}]: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(verbs):
            return verbs[int(choice) - 1]
        m = next(
            (v for v in verbs
             if v.name.lower() == choice.lower()
             or v.slug.lower() == choice.lower()
             or VERB_ALIASES.get(choice.lower(), "").lower() == v.name.lower()),
            None,
        )
        if m:
            return m
        print(f"  Baliogabea. Sartu 1-{len(verbs)} edo aditzaren izena.")


def run_interactive(
    verb: Verb, groups: list[Group], options: list[Option], source: Any,
    fmt: str = "text",
) -> None:
    chain: dict[str, int] = {}
    for slug in INTERACTIVE_ORDER:
        group = _group_by_slug(groups, slug)
        if group is None:
            continue
        opts = _active_options(verb, groups, options, chain, slug)
        if not opts:
            continue
        if len(opts) == 1:
            chain[slug] = opts[0].id
            print(f"{group.name}: {opts[0].name}  (automatikoa)")
            continue
        print(f"\n{group.name}:")
        for i, o in enumerate(opts, 1):
            print(f"  {i:>2}. {o.name}")
        while True:
            choice = input(f"Aukeratu {group.name} [1-{len(opts)}]: ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(opts):
                chain[slug] = opts[int(choice) - 1].id
                break
            m = next(
                (o for o in opts
                 if o.name.lower() == choice.lower()
                 or o.slug.lower() == choice.lower()),
                None,
            )
            if m:
                chain[slug] = m.id
                break
            print(f"  Baliogabea. Sartu 1-{len(opts)}.")

    payload = {"aditz_id": verb.id}
    for slug, oid in chain.items():
        payload[f"{slug}_id"] = oid
    conj = source.get_combination(**payload)

    persons = []
    picked: dict[str, Option | None] = {}
    for slug in ("nork", "nori", "nor"):
        oid = chain.get(slug)
        o = next((o for o in options if o.id == oid), None) if oid else None
        picked[slug] = o
        if o:
            persons.append(o.name)
    parts = []
    for slug in ("modua", "aldia", "mota"):
        oid = chain.get(slug)
        o = next((o for o in options if o.id == oid), None) if oid else None
        picked[slug] = o
        if o:
            parts.append(o.name)
    if persons:
        parts.append(" + ".join(persons))

    analysis = analyze_combination(
        verb_name=verb.name,
        modua=picked["modua"].name if picked.get("modua") else None,
        aldia=picked["aldia"].name if picked.get("aldia") else None,
        mota=picked["mota"].name if picked.get("mota") else None,
        nork=picked["nork"].name if picked.get("nork") else None,
        nori=picked["nori"].name if picked.get("nori") else None,
        nor=picked["nor"].name if picked.get("nor") else None,
        form=conj.forma, form_hika=conj.forma_hika,
    )
    print_conjugation(verb, conj, context="  |  ".join(parts),
                      analysis=analysis, fmt=fmt)


# ── commands ─────────────────────────────────────────────────────

def cmd_conjugate(args: argparse.Namespace) -> None:
    source = get_source(args)
    verbs = source.get_verbs()
    groups, options = source.get_groups()

    direct = all([args.verb, args.mood, args.tense, args.type])
    fmt = ("json" if args.json else "conllu" if args.conllu
           else "ud" if args.ud else "text")
    if args.interactive or not direct:
        verb = (
            resolve_verb(verbs, args.verb)
            if args.verb
            else pick_verb_interactive(verbs)
        )
        run_interactive(verb, groups, options, source, fmt=fmt)
        return

    verb = resolve_verb(verbs, args.verb)
    modua = resolve_option(groups, options, "modua", args.mood)
    aldia = resolve_option(groups, options, "aldia", args.tense)
    mota = resolve_option(groups, options, "mota", args.type)
    nork = resolve_option(groups, options, "nork", args.nork)
    nori = resolve_option(groups, options, "nori", args.nori)
    nor = resolve_option(groups, options, "nor", args.nor)

    if modua is None:
        _err("mood (--mood) is required")
    if aldia is None:
        _err("tense (--tense) is required")
    if mota is None:
        _err("type (--type) is required")

    mota_name = mota.name.lower()
    if "nork" in mota_name and nork is None:
        _err(f"type '{mota.name}' requires --nork (ergative agent)")
    if "nori" in mota_name and nori is None:
        _err(f"type '{mota.name}' requires --nori (dative)")
    if nor is None:
        _err(f"type '{mota.name}' requires --nor (absolutive)")

    conj = source.get_combination(
        aditz_id=verb.id,
        modua_id=modua.id,
        aldia_id=aldia.id,
        mota_id=mota.id,
        nork_id=nork.id if nork else None,
        nori_id=nori.id if nori else None,
        nor_id=nor.id if nor else None,
    )

    parts = [modua.name, aldia.name, mota.name]
    persons = []
    if nork:
        persons.append(nork.name)
    if nori:
        persons.append(nori.name)
    if nor:
        persons.append(nor.name)
    if persons:
        parts.append(" + ".join(persons))

    analysis = analyze_combination(
        verb_name=verb.name,
        modua=modua.name, aldia=aldia.name, mota=mota.name,
        nork=nork.name if nork else None,
        nori=nori.name if nori else None,
        nor=nor.name if nor else None,
        form=conj.forma, form_hika=conj.forma_hika,
    )
    fmt = ("json" if args.json else "conllu" if args.conllu
           else "ud" if args.ud else "text")
    print_conjugation(verb, conj, context="  |  ".join(parts),
                      analysis=analysis, fmt=fmt)


def cmd_list(args: argparse.Namespace) -> None:
    source = get_source(args)
    if args.what == "verbs":
        verbs = source.get_verbs()
        print(f"\n{len(verbs)} aditzak (verbs):\n")
        for v in verbs:
            flag = " (lehenetsia)" if v.is_default else ""
            print(f"  {v.name}{flag}  [{len(v.combinations_index)} combinations]")
        print()
        return

    groups, options = source.get_groups()
    slug_map = {
        "moods": "modua",
        "tenses": "aldia",
        "types": "mota",
    }
    if args.what == "persons":
        for slug in ("nork", "nori", "nor"):
            g = _group_by_slug(groups, slug)
            if g is None:
                continue
            opts = [o for o in options if o.group_id == g.id]
            print(f"\n{g.name} ({slug}):")
            for o in opts:
                print(f"  {o.name}")
        print()
        return

    slug = slug_map[args.what]
    g = _group_by_slug(groups, slug)
    if g is None:
        _err(f"unknown group '{slug}'")
    opts = [o for o in options if o.group_id == g.id]
    print(f"\n{g.name} ({slug}):")
    for o in opts:
        print(f"  {o.name}")
    print()


def cmd_scrape(args: argparse.Namespace) -> None:
    scrape_all(output_path=args.output, max_workers=args.workers)


def cmd_search(args: argparse.Namespace) -> None:
    if not PARADIGM_PATH.exists():
        _err(
            f"no dataset at {PARADIGM_PATH}. Run `aditzak scrape` first."
        )
    paradigm = json.loads(PARADIGM_PATH.read_text(encoding="utf-8"))
    q = args.form.strip().lower()
    matches = [
        c for c in paradigm["conjugations"]
        if c["forma"] and c["forma"].lower() == q
    ]
    searched_hika = False
    if not matches:
        searched_hika = True
        matches = [
            c for c in paradigm["conjugations"]
            if c.get("forma_hika") and q in c["forma_hika"].lower()
        ]
    if not matches:
        print(f"\nNo match for '{args.form}'.")
        return
    where = "forma_hika" if searched_hika else "forma"
    print(f"\n{len(matches)} match(es) for '{args.form}' (in {where}):\n")
    analyses = []
    for c in matches:
        parts = [p for p in (c["modua"], c["aldia"], c["mota"]) if p]
        persons = [p for p in (c["nork"], c["nori"], c["nor"]) if p]
        if persons:
            parts.append(" + ".join(persons))
        ctx = "  |  ".join(parts)
        analysis = analyze_combination(
            verb_name=c["aditz_name"],
            modua=c.get("modua"), aldia=c.get("aldia"), mota=c.get("mota"),
            nork=c.get("nork"), nori=c.get("nori"), nor=c.get("nor"),
            form=c.get("forma"), form_hika=c.get("forma_hika"),
        )
        analyses.append(analysis)
        print(f"  {c['aditz_name']:<22} {ctx}")
        print(f"  {'':22} → {c['forma']}"
              + (f"   (hika: {c['forma_hika']})" if c.get("forma_hika") else ""))
        if args.ud:
            print(f"  {'':22}   upos={analysis.upos}  feats={analysis.feats_str}")
    print()
    if args.json:
        import json as _json
        print(_json.dumps([a.to_dict() for a in analyses],
                          ensure_ascii=False, indent=2))


# ── entry point ──────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aditzak",
        description=(
            "Basque verb conjugation lookup & full-paradigm scraper "
            "(aditzak.eus). Offline by default."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Shared --online / --data flags for commands that can use either source.
    source_parent = argparse.ArgumentParser(add_help=False)
    source_parent.add_argument(
        "--online", action="store_true",
        help="Query the live aditzak.eus API instead of the local dataset",
    )
    source_parent.add_argument(
        "--data", default=None, metavar="PATH",
        help="Path to paradigm.json (default: data/paradigm.json)",
    )

    p = sub.add_parser(
        "conjugate", parents=[source_parent],
        help="Look up a conjugated verb form",
        description="Look up the finite verb form for a given combination.",
    )
    p.add_argument("-v", "--verb", help="Verb name (e.g. 'egon', 'izan' for the auxiliary)")
    p.add_argument("--mood", help="Mood / modua: Indikatiboa, Ahalera, Subjuntiboa, Agintera")
    p.add_argument("--tense", help="Tense / aldia: Orain, Lehen, Baldintza, Ondorioa, Hipotetikoa")
    p.add_argument("--type", help="Argument structure / mota: Nor, Nor-Nori, Nor-Nork, Nor-Nori-Nork")
    p.add_argument("--nork", help="Ergative agent (Nik, Hik, Hark, Guk, Zuk, Zuek, Haiek)")
    p.add_argument("--nori", help="Dative (Niri, Hiri, Hari, Guri, Zuri, Zuei, Haiei)")
    p.add_argument("--nor", help="Absolutive (Ni, Hi, Hura, Gu, Zu, Zuek, Haiek)")
    p.add_argument(
        "-i", "--interactive", action="store_true",
        help="Interactive mode with dependent dropdowns (like the website)",
    )
    p.add_argument("--ud", action="store_true",
                   help="Add Universal Dependencies UPOS + feats to the output")
    p.add_argument("--conllu", action="store_true",
                   help="Output as a CoNLL-U token line (with UD feats)")
    p.add_argument("--json", action="store_true",
                   help="Output as JSON (with UD feats)")
    p.set_defaults(func=cmd_conjugate)

    p = sub.add_parser(
        "list", parents=[source_parent],
        help="List valid values for verbs, moods, etc.",
    )
    p.add_argument(
        "what", choices=["verbs", "moods", "tenses", "types", "persons"],
        help="What to list",
    )
    p.set_defaults(func=cmd_list)

    p = sub.add_parser(
        "scrape", help="Scrape the full paradigm to data/paradigm.json",
        description="Scrape every verb × combination into data/paradigm.json.",
    )
    p.add_argument("-o", "--output", default=None, help="Output path (default: data/paradigm.json)")
    p.add_argument("-w", "--workers", type=int, default=6, help="Concurrent workers (default: 6)")
    p.set_defaults(func=cmd_scrape)

    p = sub.add_parser(
        "search", help="Reverse lookup: find combinations producing a form",
        description="Find all combinations that produce a given verb form (offline).",
    )
    p.add_argument("form", help="Conjugated form to search (e.g. 'dut')")
    p.add_argument("--ud", action="store_true",
                   help="Show UD UPOS + feats for each match")
    p.add_argument("--json", action="store_true",
                   help="Output matches as JSON (with UD feats)")
    p.set_defaults(func=cmd_search)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
