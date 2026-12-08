"""Química mínima para el laboratorio: fórmulas, masas molares y ecuaciones.

Python puro (sin Qt): lo usan `core/lab.py` en la app y `tools/build_reactions.py` para
validar que cada ecuación del catálogo esté balanceada.
"""
from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache

_TOKEN = re.compile(r"([A-Z][a-z]?|\d+|\(|\))")
_SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


@lru_cache(maxsize=512)
def _parse(formula: str) -> tuple[tuple[str, int], ...]:
    clean = formula.replace("·", "").replace("↓", "").replace("↑", "").strip()
    tokens = _TOKEN.findall(clean)
    if "".join(tokens) != clean:
        raise ValueError(f"fórmula inválida: {formula!r}")
    stack: list[Counter] = [Counter()]
    last: Counter | str | None = None
    for tok in tokens:
        if tok == "(":
            stack.append(Counter())
            last = None
        elif tok == ")":
            if len(stack) == 1:
                raise ValueError(f"paréntesis sin abrir: {formula!r}")
            group = stack.pop()
            stack[-1].update(group)
            last = group
        elif tok.isdigit():
            n = int(tok)
            if isinstance(last, Counter):
                for k, v in last.items():
                    stack[-1][k] += v * (n - 1)
            elif isinstance(last, str):
                stack[-1][last] += n - 1
            else:
                raise ValueError(f"número suelto en {formula!r}")
            last = None
        else:
            stack[-1][tok] += 1
            last = tok
    if len(stack) != 1:
        raise ValueError(f"paréntesis sin cerrar: {formula!r}")
    return tuple(sorted(stack[0].items()))


def atoms(formula: str) -> dict[str, int]:
    """'Ca(OH)2' → {'Ca': 1, 'H': 2, 'O': 2}."""
    return dict(_parse(formula))


def molar_mass(formula: str, weights: dict[str, float]) -> float | None:
    """Masa molar en g/mol (None si falta la masa de algún elemento)."""
    total = 0.0
    for sym, n in _parse(formula):
        w = weights.get(sym)
        if w is None:
            return None
        total += w * n
    return total


def pretty(formula: str) -> str:
    """Subíndices de verdad: 'Fe2O3' → 'Fe₂O₃' (los coeficientes van aparte)."""
    return formula.translate(_SUB)


Term = tuple[int, str]   # (coeficiente, fórmula)


def parse_equation(eq: str) -> tuple[list[Term], list[Term]]:
    """'2 Na + Cl2 -> 2 NaCl' → ([(2,'Na'), (1,'Cl2')], [(2,'NaCl')])."""
    left, right = re.split(r"\s*(?:->|→)\s*", eq.strip())

    def side(text: str) -> list[Term]:
        out = []
        for part in re.split(r"\s+\+\s+", text.strip()):
            m = re.fullmatch(r"(\d+)?\s*(\S+)", part.strip())
            if not m:
                raise ValueError(f"término inválido: {part!r}")
            out.append((int(m.group(1) or 1), m.group(2)))
        return out

    return side(left), side(right)


def is_balanced(eq: str) -> bool:
    left, right = parse_equation(eq)

    def count(terms: list[Term]) -> Counter:
        c: Counter = Counter()
        for k, f in terms:
            for sym, n in _parse(f):
                c[sym] += k * n
        return c

    return count(left) == count(right)


def pretty_equation(eq: str) -> str:
    left, right = parse_equation(eq)

    def side(terms: list[Term]) -> str:
        return " + ".join((f"{k} " if k != 1 else "") + pretty(f) for k, f in terms)

    return f"{side(left)} → {side(right)}"
