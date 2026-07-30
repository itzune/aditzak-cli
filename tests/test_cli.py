"""Tests for the CLI commands (offline — no network needed).

Exercises `aditzak.cli.main()` directly with argv lists and captures
stdout/stderr, so these run without spawning a subprocess.
"""
from __future__ import annotations

import json

import pytest

from aditzak.cli import main
from aditzak.scraper import PARADIGM_PATH


# ── fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def run():
    """Run the CLI with a given argv list, return (stdout, stderr)."""
    import contextlib
    import io

    def _run(argv: list[str]) -> tuple[str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            main(argv)
        return out.getvalue(), err.getvalue()

    return _run


@pytest.fixture(scope="module")
def paradigm():
    if not PARADIGM_PATH.exists():
        pytest.skip("no dataset — run `aditzak scrape`")
    return json.loads(PARADIGM_PATH.read_text(encoding="utf-8"))


# ── conjugate (direct lookup, offline) ───────────────────────────

def test_conjugate_naiz(run):
    out, _ = run(["conjugate", "-v", "izan", "--mood", "indikatiboa",
                  "--tense", "orain", "--type", "nor", "--nor", "ni"])
    assert "naiz" in out
    assert "Aditz laguntzailea" in out


def test_conjugate_dut(run):
    out, _ = run(["conjugate", "-v", "izan", "--mood", "indikatiboa",
                  "--tense", "orain", "--type", "nor-nork",
                  "--nork", "nik", "--nor", "hura"])
    assert "dut" in out


def test_conjugate_egon_nago(run):
    """Egon is defective — 'ni' present → nago (not naiz)."""
    out, _ = run(["conjugate", "-v", "egon", "--mood", "indikatiboa",
                  "--tense", "orain", "--type", "nor", "--nor", "ni"])
    assert "nago" in out


def test_conjugate_past_tense(run):
    """Indikatiboa / Lehen / Nor-Nork / Nik+Hura → nuen."""
    out, _ = run(["conjugate", "-v", "izan", "--mood", "indikatiboa",
                  "--tense", "lehen", "--type", "nor-nork",
                  "--nork", "nik", "--nor", "hura"])
    assert "nuen" in out


def test_conjugate_shows_hika(run):
    out, _ = run(["conjugate", "-v", "izan", "--mood", "indikatiboa",
                  "--tense", "orain", "--type", "nor", "--nor", "ni"])
    assert "Hika" in out  # naiz has a hika form


def test_conjugate_alias_edun(run):
    """'edun' alias resolves to the auxiliary."""
    out, _ = run(["conjugate", "-v", "edun", "--mood", "indikatiboa",
                  "--tense", "orain", "--type", "nor-nork",
                  "--nork", "nik", "--nor", "hura"])
    assert "dut" in out


def test_conjugate_case_insensitive(run):
    out, _ = run(["conjugate", "-v", "IZAN", "--mood", "INDIKATIBOA",
                  "--tense", "ORAIN", "--type", "NOR", "--nor", "NI"])
    assert "naiz" in out


def test_conjugate_partial_match(run):
    """Partial verb name 'ego' resolves to 'Egon'."""
    out, _ = run(["conjugate", "-v", "ego", "--mood", "indikatiboa",
                  "--tense", "orain", "--type", "nor", "--nor", "ni"])
    assert "nago" in out
    assert "Egon" in out


# ── conjugate errors ─────────────────────────────────────────────

def test_conjugate_unknown_verb(run):
    with pytest.raises(SystemExit) as exc:
        run(["conjugate", "-v", "xyz", "--mood", "indikatiboa",
             "--tense", "orain", "--type", "nor", "--nor", "ni"])
    assert exc.value.code == 2
    # _err prints to stderr, but our redirect captures it in the second slot
    # only if main() flushes before exit; the exit code is the key assertion.


def test_conjugate_missing_nork(run):
    """Nor-Nork requires --nork."""
    with pytest.raises(SystemExit):
        run(["conjugate", "-v", "izan", "--mood", "indikatiboa",
             "--tense", "orain", "--type", "nor-nork", "--nor", "hura"])


def test_conjugate_missing_nori(run):
    """Nor-Nori requires --nori."""
    with pytest.raises(SystemExit):
        run(["conjugate", "-v", "izan", "--mood", "indikatiboa",
             "--tense", "orain", "--type", "nor-nori", "--nor", "hura"])


# ── list ─────────────────────────────────────────────────────────

def test_list_verbs(run, paradigm):
    out, _ = run(["list", "verbs"])
    assert "Aditz laguntzailea" in out
    assert "Egon" in out
    assert str(paradigm["verb_count"]) in out


def test_list_moods(run):
    out, _ = run(["list", "moods"])
    assert "Indikatiboa" in out
    assert "Agintera" in out


def test_list_invalid_choice(run):
    """argparse rejects invalid choices with exit code 2."""
    with pytest.raises(SystemExit):
        run(["list", "toods"])


def test_list_tenses(run):
    out, _ = run(["list", "tenses"])
    assert "Orain" in out
    assert "Lehen" in out


def test_list_types(run):
    out, _ = run(["list", "types"])
    assert "Nor" in out
    assert "Nor-Nork" in out
    assert "Nor-Nori-Nork" in out


def test_list_persons(run):
    out, _ = run(["list", "persons"])
    assert "Nik" in out
    assert "Ni" in out
    assert "Hura" in out


# ── search ───────────────────────────────────────────────────────

def test_search_dut(run):
    out, _ = run(["search", "dut"])
    assert "dut" in out
    assert "Nik" in out
    assert "Hura" in out


def test_search_naiz(run):
    out, _ = run(["search", "naiz"])
    assert "naiz" in out
    assert "Ni" in out


def test_search_case_insensitive(run):
    out, _ = run(["search", "DUT"])
    assert "dut" in out


def test_search_no_match(run):
    out, _ = run(["search", "zzzznotaverb"])
    assert "No match" in out


# ── invalid input ────────────────────────────────────────────────

def test_no_command(run):
    with pytest.raises(SystemExit):
        run([])


def test_unknown_command(run):
    with pytest.raises(SystemExit):
        run(["frobnicate"])
