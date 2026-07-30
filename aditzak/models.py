"""Data models for aditzak.eus verb conjugation data."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Group:
    """A conjugation axis: Modua (mood), Aldia (tense), Mota (argument
    structure), Nork (ergative), Nori (dative), Nor (absolutive)."""

    id: int
    name: str
    slug: str
    order: int

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Group":
        return cls(
            id=d["id"], name=d["name"], slug=d["slug"], order=d.get("order", 0)
        )


@dataclass
class Option:
    """A selectable value within a group (e.g. 'Nik' in group 'Nork')."""

    id: int
    group_id: int
    name: str
    slug: str
    parent_id: int | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Option":
        return cls(
            id=d["id"],
            group_id=d["group_id"],
            name=d["name"],
            slug=d["slug"],
            parent_id=d.get("parent_id"),
        )


@dataclass
class Verb:
    """A conjugatable verb (e.g. 'Egon', 'Aditz laguntzailea').

    `combinations_index` lists every valid (modua, aldia, mota, nork, nori,
    nor) combination the API accepts for this verb — used to drive the
    dependent dropdowns in the website and our interactive CLI."""

    id: int
    name: str
    slug: str
    is_default: bool
    combinations_index: list[dict[str, Any]]

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Verb":
        return cls(
            id=d["id"],
            name=d["name"],
            slug=d["slug"],
            is_default=bool(d.get("is_default", 0)),
            combinations_index=d.get("combinations_index", []),
        )


@dataclass
class Conjugation:
    """Result of a /combination lookup: the finite verb form."""

    id: int | None
    forma: str | None
    forma_hika: str | None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Conjugation":
        return cls(
            id=d.get("id"),
            forma=d.get("forma"),
            forma_hika=d.get("forma_hika"),
        )
