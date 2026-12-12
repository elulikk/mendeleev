"""Búsqueda de elementos: por nombre, símbolo o Z, y también por lo que se sabe de ellos
(latín, categoría, estado, quién los descubrió, dónde y cuándo). Python puro, sin UI.

- `search()`: solo identidad (nombre, símbolo, Z, inglés, latín). La usa el estante del laboratorio.
- `find()`: todo lo anterior y además los datos; devuelve cada elemento con el motivo del acierto.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from . import repository as repo
from .schema import CATEGORIES

_FILTER = re.compile(r"\b(grupo|periodo|bloque)\s+(\w+)")
_FILTER_KEY = {"grupo": "group", "periodo": "period", "bloque": "block"}
_STOP = {"de", "del", "la", "el", "los", "las", "en", "y", "por"}


def fold(text: str) -> str:
    """Minúsculas sin tildes (para buscar)."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", fold(text))


@lru_cache(maxsize=1)
def _names() -> list[tuple[dict, str, str, str, str]]:
    return [(e, fold(e["name"]), fold(e.get("name_en") or ""), fold(e.get("name_latin") or ""),
             e["symbol"].lower()) for e in repo.load()]


def _by_name(q: str) -> list[tuple[dict, str]]:
    """(elemento, motivo) por identidad, del acierto más exacto al más flojo."""
    if q.isdigit():
        z = int(q)
        return [(repo.by_z(z), "")] if 1 <= z <= len(repo.load()) else []
    scored = []
    for e, name, en, latin, sym in _names():
        why = ""
        if sym == q:
            score = 0
        elif name == q:
            score = 1
        elif name.startswith(q):
            score = 2
        elif sym.startswith(q):
            score = 3
        elif latin.startswith(q):
            score, why = 4, f"en latín, {e['name_latin']}"
        elif en.startswith(q):
            score, why = 4, f"en inglés, {e['name_en']}"
        elif q in name:
            score = 5
        elif q in latin:
            score, why = 6, f"en latín, {e['name_latin']}"
        elif q in en:
            score, why = 6, f"en inglés, {e['name_en']}"
        else:
            continue
        scored.append((score, e["z"], e, why))
    scored.sort(key=lambda t: t[:2])
    return [(e, why) for _, _, e, why in scored]


def search(query: str, limit: int = 9) -> list[dict]:
    """Elementos por nombre, símbolo o número atómico."""
    q = fold(query.strip())
    return [e for e, _ in _by_name(q)[:limit]] if q else []


# ---------------------------------------------------------------- por datos
def _people(text: str) -> list[str]:
    """Separa «A, B y C» en personas, sin romper «Pierre y Marie Curie»."""
    return re.split(r", y |, | y ", text) if len(text) > 40 else [text]


@lru_cache(maxsize=1)
def _facts() -> list[tuple[dict, list[tuple[str, tuple[str, ...]]]]]:
    """Por elemento: [(motivo a mostrar, palabras que lo encuentran)]. Motivo vacío = ya se ve en la fila."""
    out = []
    for e in repo.load():
        facts: list[tuple[str, str]] = [
            ("", " ".join(str(e.get(k) or "") for k in ("name", "name_en", "name_latin"))),
            ("", CATEGORIES.get(e.get("category") or "", "")),
        ]
        phase = e.get("phase")
        if phase and phase != "Desconocido":
            facts.append((f"{phase.lower()} a 25 °C", phase))
        if e.get("radioactive"):
            facts.append(("radiactivo", "radiactivo radioactivo"))
        for key in ("magnetic_type", "electrical_type"):
            if e.get(key):
                facts.append((e[key].lower(), e[key]))
        year = str(e.get("discovery_year") or "")
        if year:
            facts.append((year if year.isdigit() else "conocido desde la Antigüedad", year))
        if year.isdigit():    # los antiguos no tienen descubridor
            facts += [(who, who) for who in _people(e.get("discoverers") or "") if who]
        facts += [(place, place) for place in (e.get("discovery_location") or "").split(" / ") if place]
        out.append((e, [(why, tuple(_words(text))) for why, text in facts]))
    return out


def _forms(word: str) -> tuple[str, ...]:
    """La palabra y sus singulares posibles («gases» → gas, «halógenos» → halógeno)."""
    forms = [word]
    if len(word) > 4 and word.endswith("s"):
        forms.append(word[:-1])
        if word.endswith("es"):
            forms.append(word[:-2])
    return tuple(forms)


def _hit(forms: tuple[str, ...], words: tuple[str, ...]) -> int:
    """2 = palabra justa, 1 = empieza igual, 0 = nada. Los singulares solo valen como palabra justa."""
    if any(f in words for f in forms):
        return 2
    return int(len(forms[0]) >= 3 and any(w.startswith(forms[0]) for w in words))


def _category(tokens: list[tuple[str, ...]]) -> str | None:
    """La categoría que nombra la búsqueda entera («metales alcalinos» → alkali), si nombra una."""
    for key, label in CATEGORIES.items():
        words = _words(label)
        if len(words) == len(tokens) and all(w in forms for w, forms in zip(words, tokens)):
            return key
    return None


def _by_facts(q: str) -> list[tuple[dict, str]]:
    filters = [(_FILTER_KEY[k], v) for k, v in _FILTER.findall(q)]
    raw = [w for w in _words(_FILTER.sub(" ", q)) if w not in _STOP]
    if not filters and (not raw or max(map(len, raw)) < 3):
        return []
    tokens = [_forms(w) for w in raw]
    cat = _category(tokens) if tokens else None
    scored = []
    for e, facts in _facts():
        if any(fold(str(e.get(k) or "")) != v for k, v in filters):
            continue
        if cat is not None:
            if e.get("category") == cat:
                scored.append((0, e["z"], e, ""))
            continue
        whys: list[str] = []
        loose = 0
        for forms in tokens:
            level, why = max(((_hit(forms, words), why) for why, words in facts), key=lambda t: t[0])
            if not level:
                break
            loose += level == 1
            if why and why not in whys:
                whys.append(why)
        else:
            scored.append((loose, e["z"], e, " · ".join(whys)))
    scored.sort(key=lambda t: t[:2])
    return [(e, why) for _, _, e, why in scored]


def find(query: str) -> list[tuple[dict, str]]:
    """Elementos que responden a la búsqueda con el motivo («Marie Curie», «1898»), primero por
    nombre y después por sus datos. Varias palabras se combinan: «gas radiactivo», «Suecia 1803»."""
    q = fold(query.strip())
    if not q:
        return []
    named = _by_name(q)
    if q.isdigit() and named:    # 26 es el hierro, no un año a medio escribir
        return named
    seen = {e["z"] for e, _ in named}
    return named + [(e, why) for e, why in _by_facts(q) if e["z"] not in seen]
