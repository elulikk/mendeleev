"""«Reaccionar» en la escena 3D: qué se forma con los átomos que hay y cómo quedan acomodados.

Usa el motor del laboratorio (`core.lab`): primero las reacciones del catálogo entre elementos y, si el par
no está, la estimación por reglas. Python puro, sin Qt: se puede probar sin abrir la app.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

from . import chem
from . import lab
from . import repository as repo

DIATOMIC = {"H": "Hidrógeno", "N": "Nitrógeno", "O": "Oxígeno", "F": "Flúor", "Cl": "Cloro", "Br": "Bromo",
            "I": "Yodo"}
# electrones que le faltan a cada no metal (lo que toma o comparte)
VALENCE = {"H": 1, "F": 1, "Cl": 1, "Br": 1, "I": 1, "At": 1, "O": 2, "S": 2, "Se": 2, "Te": 2,
           "N": 3, "P": 3, "As": 3, "Sb": 3, "B": 3, "C": 4, "Si": 4}
COVALENT_ANYWAY = {"AlBr3", "AlI3"}      # tienen metal pero en realidad comparten electrones
ROW_GAP = 0.45                           # igual que `atom.scene_layout`


@dataclass(frozen=True, slots=True)
class Molecule:
    indices: tuple[int, ...]             # átomos de la escena; el primero es el del medio
    formula: str
    name: str
    ionic: bool
    estimated: bool = False
    # iónico: (el que da, el que recibe, electrones); covalente: (uno, otro, orden del enlace)
    links: tuple[tuple[int, int, int], ...] = ()
    charges: tuple[tuple[int, int], ...] = ()      # (átomo, carga) de cada ion
    outcome: object = None                         # `lab.Outcome` (None en H₂, O₂…)


@dataclass(slots=True)
class Plan:
    molecules: list[Molecule] = field(default_factory=list)
    loose: list[int] = field(default_factory=list)  # los que quedan sueltos (rebotan)
    hint: str = ""                                  # qué falta para que se arme algo


def _element(sym: str) -> dict:
    return repo.by_symbol(sym)


def _metal(sym: str) -> bool:
    return _element(sym).get("category") in lab.METALS


def _recipes(symbols: set[str]) -> list[tuple[Counter, str, object]]:
    """(átomos que lleva, fórmula, resultado del laboratorio) para cada par de elementos presentes."""
    out = []
    for a, b in combinations(sorted(symbols), 2):
        o = lab.react([(a, 1.0), (b, 1.0)], lab.Conditions())
        if not (o.reacts and o.formula):
            continue
        need = Counter(chem.atoms(o.formula))
        if set(need) == {a, b}:
            out.append((need, o.formula, o))
    return out


def plan(symbols: list[str], room: int = 4) -> Plan:
    """Arma las moléculas posibles con los átomos de la escena (las más grandes primero)."""
    free: dict[str, list[int]] = {}
    for i, s in enumerate(symbols):
        free.setdefault(s, []).append(i)
    recipes = _recipes(set(symbols))
    result = Plan()

    def fits(need: Counter) -> bool:
        return all(len(free.get(s, ())) >= n for s, n in need.items())

    while True:
        ok = [r for r in recipes if fits(r[0])]
        if not ok:
            break
        need, formula, outcome = min(ok, key=lambda r: (r[2].estimated, -sum(r[0].values())))
        taken = {s: [free[s].pop(0) for _ in range(n)] for s, n in need.items()}
        result.molecules.append(_molecule(formula, outcome, taken))

    for s, name in DIATOMIC.items():          # dos iguales que van de a pares (H₂, O₂…)
        while len(free.get(s, ())) >= 2:
            i, j = free[s].pop(0), free[s].pop(0)
            result.molecules.append(Molecule((i, j), f"{s}2", name, False, links=((i, j, VALENCE[s]),)))

    result.loose = sorted(i for ids in free.values() for i in ids)
    if result.loose:
        result.hint = _hint(symbols, recipes, result, room)
    return result


def _hint(symbols: list[str], recipes, result: Plan, room: int) -> str:
    have = Counter(symbols[i] for i in result.loose)
    pending = [r for r in recipes if set(r[0]) <= set(have)]
    if not pending:
        return ""
    need, formula, o = min(pending, key=lambda r: (r[2].estimated, sum(r[0].values())))
    title = o.title[0].lower() + o.title[1:]

    def part(s: str, n: int) -> str:
        return f"{n} de {_element(s)['name'].lower()}"

    if sum(need.values()) > room:
        return (f"Para armar {title} ({chem.pretty(formula)}) hacen falta "
                f"{' y '.join(part(s, n) for s, n in need.items())}: son más átomos de los que entran acá.")
    missing = [part(s, n - have[s]) for s, n in need.items() if n > have[s]]
    if not missing:
        return ""
    return f"Para armar {title} ({chem.pretty(formula)}) falta sumar {' y '.join(missing)}."


def _molecule(formula: str, outcome, taken: dict[str, list[int]]) -> Molecule:
    (a, ia), (b, ib) = taken.items()
    ionic = (_metal(a) != _metal(b)) and formula not in COVALENT_ANYWAY
    if ionic:
        (metal, im), (other, io) = ((a, ia), (b, ib)) if _metal(a) else ((b, ib), (a, ia))
        q_other = VALENCE.get(other, 1)
        q_metal = q_other * len(io) // len(im)
        each = q_other if len(im) == 1 else q_metal
        links = tuple((m, o, each) for m in im for o in io)
        charges = tuple((m, q_metal) for m in im) + tuple((o, -q_other) for o in io)
    else:
        charges = ()
    # al medio va el que está solo; si hay uno de cada uno, el primero de la fórmula
    first = next(iter(chem.atoms(formula)))
    if ionic and len(ia) == len(ib):           # el metal a la izquierda, como se escribe la fórmula
        order = im + io
    elif len(ia) == len(ib):
        order = (ia + ib) if a == first else (ib + ia)
    else:
        order = (ia + ib) if len(ia) < len(ib) else (ib + ia)
    if not ionic:
        sym = {i: s for s, ids in taken.items() for i in ids}
        center = order[0]
        links = []
        for i in order[1:]:
            vals = [VALENCE[sym[k]] for k in (center, i) if sym[k] in VALENCE]
            if len(order) == 2:
                bond = min(vals, default=1)
            else:
                bond = VALENCE.get(sym[i], 1)
            links.append((center, i, bond))
        links = tuple(links)
    return Molecule(tuple(order), formula, outcome.title, ionic, outcome.estimated, links, charges, outcome)


def _angles(mol: Molecule) -> list[float]:
    """Hacia dónde sale cada átomo desde el del medio (grados; 90 = arriba)."""
    n = len(mol.indices) - 1
    if n == 1:
        return [0.0]
    if n == 2:
        if mol.formula == "H2O":
            return [-142.25, -37.75]         # 104,5° entre los dos hidrógenos
        if mol.formula == "SO2":
            return [-149.5, -30.5]           # 119°
        return [180.0, 0.0]
    return [90.0 + 360.0 * k / n for k in range(n)]


def layout(p: Plan, sizes: list[float], gap: float = ROW_GAP) -> tuple[list[tuple[float, float]], float, float]:
    """Posición (x, y) de cada átomo ya reaccionado, en fila de moléculas y sueltos, más el medio ancho
    y el medio alto para encuadrar."""
    units: list[tuple[int, dict[int, tuple[float, float]]]] = []
    for mol in p.molecules:
        c = mol.indices[0]
        local = {c: (0.0, 0.0)}
        for i, ang in zip(mol.indices[1:], _angles(mol)):
            d = (sizes[c] + sizes[i]) * (1.02 if mol.ionic else 0.86)
            local[i] = (d * math.cos(math.radians(ang)), d * math.sin(math.radians(ang)))
        units.append((min(mol.indices), local))
    units += [(i, {i: (0.0, 0.0)}) for i in p.loose]
    units.sort(key=lambda u: u[0])

    boxes = []
    for _k, local in units:
        boxes.append((min(x - sizes[i] for i, (x, _y) in local.items()),
                      max(x + sizes[i] for i, (x, _y) in local.items()),
                      min(y - sizes[i] for i, (_x, y) in local.items()),
                      max(y + sizes[i] for i, (_x, y) in local.items())))
    total = sum(b[1] - b[0] for b in boxes) + gap * max(0, len(boxes) - 1)
    pos: list[tuple[float, float]] = [(0.0, 0.0)] * len(sizes)
    x, half_h = -total / 2, 0.0
    for (_k, local), (x0, x1, y0, y1) in zip(units, boxes):
        mid = (y0 + y1) / 2
        for i, (dx, dy) in local.items():
            pos[i] = (x + dx - x0, dy - mid)
        half_h = max(half_h, (y1 - y0) / 2)
        x += (x1 - x0) + gap
    return pos, max(total / 2, 1e-6), max(half_h, 1e-6)


def strip_outer(shells: list[int], n: int) -> list[int]:
    """Cuántos electrones pone cada capa cuando el átomo entrega o comparte `n` (empieza por afuera)."""
    out = [0] * len(shells)
    for i in range(len(shells) - 1, -1, -1):
        take = min(n, shells[i])
        out[i] = take
        n -= take
        if not n:
            break
    return out
