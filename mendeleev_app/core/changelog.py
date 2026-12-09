"""Lector de `CHANGELOG.md` (Keep a Changelog en español) para mostrar las novedades dentro de la app.

Python puro: separa versiones, tipos de cambio e ítems, y aparta el detalle técnico
(rutas de archivos, scripts de `tools/`, el registro de Windows) para que la vista de
novedades hable de lo que cambia para quien usa la app.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")

# Tipo de cambio → (rótulo corto, clave de color)
KINDS = {
    "agregado": ("Nuevo", "new"),
    "cambiado": ("Mejorado", "changed"),
    "corregido": ("Corregido", "fixed"),
    "quitado": ("Quitado", "removed"),
    "eliminado": ("Quitado", "removed"),
    "obsoleto": ("Obsoleto", "removed"),
    "seguridad": ("Seguridad", "fixed"),
}

_TECH_TOKEN = re.compile(r"`[^`]*(?:/|\\|\w\.(?:py|json|md|bat|ini|ico)\b|HKCU|QSettings|--)[^`]*`")
_TECH_WORDS = re.compile(r"\b(?:PyInstaller|AppUserModelID|ViewSpec|venv|QSettings|llvmpipe|"
                         r"elementActivated|AUMID)\b", re.I)
_PAREN = re.compile(r"\s*\([^()]*\)")


@dataclass
class Item:
    text: str                       # markdown en línea del ítem (sin el "- ")
    children: list["Item"] = field(default_factory=list)
    tech: bool = False              # solo detalle técnico (se oculta salvo que se pida)
    plain: str = ""                 # versión para el público (sin las oraciones técnicas)


@dataclass
class Section:
    kind: str                       # clave de KINDS ("agregado", …)
    title: str                      # como está en el archivo ("✨ Agregado")
    items: list[Item] = field(default_factory=list)

    @property
    def label(self) -> str:
        return KINDS.get(self.kind, (self.title, "changed"))[0]

    @property
    def color_key(self) -> str:
        return KINDS.get(self.kind, ("", "changed"))[1]


@dataclass
class Release:
    version: str                    # "0.2.0" o "Sin publicar"
    date: str = ""                  # "2026-12-08"
    sections: list[Section] = field(default_factory=list)

    @property
    def unreleased(self) -> bool:
        return not re.match(r"\d", self.version)

    @property
    def title(self) -> str:
        return "Próxima versión" if self.unreleased else f"Versión {self.version}"

    @property
    def nice_date(self) -> str:
        if self.unreleased:
            return "en preparación"
        return nice_date(self.date)

    def count(self, tech: bool = False) -> int:
        return sum(1 for s in self.sections for i in s.items if tech or not i.tech)


def nice_date(iso: str) -> str:
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    if not m:
        return iso
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    return f"{d} de {MONTHS[mo - 1]} de {y}" if 1 <= mo <= 12 else iso


def _sentences(text: str) -> list[str]:
    # corta en oraciones (". " + mayúscula) y en "; ", sin romper números (0,8 s)
    return [s for s in re.split(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚÑ¿«(`])|(?<=;)\s+", text.strip()) if s]


def _strip_tech_parens(s: str) -> str:
    """Saca los paréntesis que solo traen detalle técnico: «Contrato (`core/schema.py`): …»."""
    return _PAREN.sub(lambda m: "" if _is_tech_sentence(m.group(0)) else m.group(0), s)


def _is_tech_sentence(s: str) -> bool:
    return bool(_TECH_TOKEN.search(s) or _TECH_WORDS.search(s))


def _classify(item: Item) -> None:
    sents = [_strip_tech_parens(x) for x in _sentences(item.text)]
    keep: list[str] = []
    dropped = False
    for x in sents:
        if _is_tech_sentence(x):
            dropped = True
            if keep and keep[-1].endswith(";"):
                keep[-1] = keep[-1][:-1] + "."
            continue
        if dropped and keep and keep[-1].endswith(".") and x[:1].islower():
            x = x[:1].upper() + x[1:]
        keep.append(x)
        dropped = False
    if keep and keep[-1].endswith(";"):
        keep[-1] = keep[-1][:-1] + "."
    for c in item.children:
        _classify(c)
    if not keep or _is_tech_sentence(sents[0]):
        # sin la primera oración (la que nombra el cambio) lo que queda no se entiende solo
        item.tech = all(c.tech for c in item.children) if item.children else True
        item.plain = item.text
    else:
        item.plain = " ".join(keep)
        # si sacamos oraciones y la última quedó con ":" colgando, se deja igual (introduce la sublista)


def parse(text: str) -> list[Release]:
    releases: list[Release] = []
    rel: Release | None = None
    sec: Section | None = None
    parent: Item | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        m = re.match(r"^##\s+\[?([^\]\s]+(?:\s[^\]\-]+)?)\]?\s*(?:-\s*(\S+))?", line)
        if line.startswith("## ") and m:
            rel = Release(m[1].strip(), (m[2] or "").strip())
            releases.append(rel)
            sec, parent = None, None
            continue
        if rel is None:
            continue
        if line.startswith("### "):
            title = line[4:].strip()
            word = re.sub(r"[^a-záéíóúñ]", "", title.lower().split()[-1]) if title.split() else ""
            sec = Section(word, title)
            rel.sections.append(sec)
            parent = None
            continue
        mi = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if mi and sec is not None:
            indent = len(mi[1].replace("\t", "    "))
            it = Item(mi[2].strip())
            if indent >= 2 and parent is not None:
                parent.children.append(it)
            else:
                sec.items.append(it)
                parent = it
            continue
        if line.strip() and sec is not None and sec.items:
            # línea de continuación de un ítem largo
            tgt = sec.items[-1].children[-1] if sec.items[-1].children else sec.items[-1]
            tgt.text += " " + line.strip()
    for r in releases:
        for s in r.sections:
            for i in s.items:
                _classify(i)
    return [r for r in releases if r.sections]


def search(releases: list[Release], query: str, tech: bool = False) -> list[tuple[Release, Section, Item]]:
    """Ítems que contienen todas las palabras de `query` (sin importar tildes ni mayúsculas)."""
    words = [w for w in _fold(query).split() if w]
    out = []
    for r in releases:
        for s in r.sections:
            for i in s.items:
                if i.tech and not tech:
                    continue
                hay = _fold(i.text + " " + " ".join(c.text for c in i.children))
                if all(w in hay for w in words):
                    out.append((r, s, i))
    return out


def _fold(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
