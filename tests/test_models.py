"""Tests for the data models (pure, no network, no disk)."""
from __future__ import annotations

from aditzak.models import Conjugation, Group, Option, Verb


def test_group_from_dict():
    g = Group.from_dict({"id": 1, "name": "Modua", "slug": "modua", "order": 1})
    assert g.id == 1
    assert g.name == "Modua"
    assert g.slug == "modua"
    assert g.order == 1


def test_group_from_dict_missing_order_defaults_zero():
    g = Group.from_dict({"id": 2, "name": "Aldia", "slug": "aldia"})
    assert g.order == 0


def test_option_from_dict():
    o = Option.from_dict(
        {"id": 14, "group_id": 4, "name": "Nik", "slug": "nik", "parent_id": 1}
    )
    assert o.id == 14
    assert o.group_id == 4
    assert o.name == "Nik"
    assert o.parent_id == 1


def test_option_from_dict_no_parent():
    o = Option.from_dict(
        {"id": 14, "group_id": 4, "name": "Nik", "slug": "nik"}
    )
    assert o.parent_id is None


def test_verb_from_dict():
    v = Verb.from_dict(
        {
            "id": 35,
            "name": "Aditz laguntzailea",
            "slug": "aditz-laguntzailea",
            "is_default": 1,
            "combinations_index": [{"modua_id": 1}],
        }
    )
    assert v.id == 35
    assert v.name == "Aditz laguntzailea"
    assert v.is_default is True
    assert v.combinations_index == [{"modua_id": 1}]


def test_verb_from_dict_is_default_false():
    v = Verb.from_dict(
        {"id": 5, "name": "Egon", "slug": "egon", "is_default": 0,
         "combinations_index": []}
    )
    assert v.is_default is False


def test_verb_from_dict_missing_combinations_defaults_empty():
    v = Verb.from_dict(
        {"id": 5, "name": "Egon", "slug": "egon", "is_default": 0}
    )
    assert v.combinations_index == []


def test_conjugation_from_dict_full():
    c = Conjugation.from_dict(
        {"id": 99, "forma": "dut", "forma_hika": "diat / dinat"}
    )
    assert c.id == 99
    assert c.forma == "dut"
    assert c.forma_hika == "diat / dinat"


def test_conjugation_from_dict_no_form():
    """A combination with no finite form returns None values."""
    c = Conjugation.from_dict({"id": None, "forma": None, "forma_hika": None})
    assert c.id is None
    assert c.forma is None
    assert c.forma_hika is None
