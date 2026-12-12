"""Pruebas del buscador de elementos (core/finder.py)."""
import pytest

from mendeleev_app.core import finder


def syms(q):
    return [e["symbol"] for e, _ in finder.find(q)]


@pytest.mark.parametrize("query, first", [
    ("Fe", "Fe"), ("hierro", "Fe"), ("26", "Fe"), ("oxigeno", "O"), ("aurum", "Au"),
    ("Kalium", "K"), ("tungsten", "W"), ("potas", "K"),
])
def test_identity_first(query, first):
    assert syms(query)[0] == first


@pytest.mark.parametrize("query, expected", [
    ("gases nobles", ["He", "Ne", "Ar", "Kr", "Xe", "Rn"]),
    ("gas noble", ["He", "Ne", "Ar", "Kr", "Xe", "Rn"]),
    ("metales alcalinos", ["Li", "Na", "K", "Rb", "Cs", "Fr"]),
    ("líquidos", ["Br", "Hg"]),
    ("gas radiactivo", ["Rn"]),
    ("grupo 11", ["Cu", "Ag", "Au", "Rg"]),
    ("período 1", ["H", "He"]),
    ("grupo 17 líquido", ["Br"]),
    ("marie curie", ["Po", "Ra"]),
    ("Suecia 1803", ["Ce"]),
    ("España", ["W"]),
])
def test_by_facts(query, expected):
    assert syms(query) == expected


def test_no_metal_is_the_category():
    assert all(e["category"] == "nonmetal" for e, _ in finder.find("no metales"))


def test_year_and_reason():
    hits = {e["symbol"]: why for e, why in finder.find("1898")}
    assert set(hits) == {"Ne", "Kr", "Xe", "Po", "Rn", "Ra"}
    assert hits["Ra"] == "1898"
    assert dict((e["symbol"], w) for e, w in finder.find("seaborg"))["Pu"] == "Glenn T. Seaborg"


def test_nothing():
    assert finder.find("") == [] and finder.find("   ") == []
    assert finder.find("zzzz") == [] and finder.find("119") == []


def test_lab_search_stays_by_name():
    assert finder.search("gas noble") == []
    assert finder.search("ferrum")[0]["symbol"] == "Fe"
