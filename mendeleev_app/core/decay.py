"""Motor de radiactividad: nucleidos, cadenas de decaimiento, Bateman, Monte Carlo,
datación y blindaje.

Lee `data/decay.json` (generado por `tools/build_decay.py`). Python puro, sin Qt.
"""
from __future__ import annotations

import json
import math
import random
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import repository as repo

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "decay.json"
LN2 = math.log(2)
AVOGADRO = 6.02214076e23
YEAR = 365.25 * 86400
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

# Modo -> (radiación que se ve, nombre corto en español)
MODE_INFO: dict[str, tuple[str, str]] = {
    "A": ("alpha", "α"),
    "B-": ("beta", "β⁻"),
    "B+": ("beta", "β⁺"),
    "EC": ("gamma", "CE"),
    "IT": ("gamma", "TI"),
    "2B-": ("beta", "2β⁻"),
    "2B+": ("beta", "2β⁺"),
    "B-n": ("beta", "β⁻n"),
    "B-p": ("beta", "β⁻p"),
    "B-d": ("beta", "β⁻d"),
    "B-t": ("beta", "β⁻t"),
    "B-A": ("beta", "β⁻α"),
    "B+p": ("beta", "β⁺p"),
    "B+A": ("beta", "β⁺α"),
    "B+pA": ("beta", "β⁺pα"),
    "p": ("alpha", "p"),
    "2p": ("alpha", "2p"),
    "3p": ("alpha", "3p"),
    "n": ("gamma", "n"),
    "2n": ("gamma", "2n"),
    "3n": ("gamma", "3n"),
    "4n": ("gamma", "4n"),
    "CD": ("alpha", "racimo"),
    "SF": ("gamma", "FE"),
}
MODE_LONG = {
    "A": "Alfa (α)", "B-": "Beta menos (β⁻)", "B+": "Beta más (β⁺)", "EC": "Captura electrónica (CE)",
    "IT": "Transición isomérica (TI)", "SF": "Fisión espontánea (FE)", "CD": "Desintegración en racimo",
    "2B-": "Doble beta menos", "2B+": "Doble beta más", "p": "Emisión de protón", "2p": "Emisión de dos protones",
    "n": "Emisión de neutrón", "2n": "Emisión de dos neutrones",
}


# ----------------------------------------------------------------- datos
@dataclass(frozen=True, slots=True)
class Mode:
    kind: str            # A, B-, B+, EC, SF…
    fraction: float      # 0-1
    child: str | None    # clave "Z-A" del hijo (None en fisión)

    @property
    def radiation(self) -> str:
        return MODE_INFO.get(self.kind, ("gamma", self.kind))[0]

    @property
    def short(self) -> str:
        return MODE_INFO.get(self.kind, ("", self.kind))[1]

    @property
    def long(self) -> str:
        return MODE_LONG.get(self.kind, self.short)


@dataclass(frozen=True, slots=True)
class Nuclide:
    z: int
    a: int
    mass: float                 # u (g/mol)
    half_life: float | None     # s; None = estable o desconocida
    stable: bool
    abundance: float | None     # % natural
    modes: tuple[Mode, ...]

    @property
    def key(self) -> str:
        return f"{self.z}-{self.a}"

    @property
    def n(self) -> int:
        return self.a - self.z

    @property
    def symbol(self) -> str:
        return repo.by_z(self.z)["symbol"] if 1 <= self.z <= len(repo.load()) else "?"

    @property
    def name(self) -> str:
        return repo.by_z(self.z)["name"] if 1 <= self.z <= len(repo.load()) else "?"

    @property
    def label(self) -> str:
        """«U-238»"""
        return f"{self.symbol}-{self.a}"

    @property
    def pretty(self) -> str:
        """«²³⁸U»"""
        return f"{str(self.a).translate(SUP)}{self.symbol}"

    @property
    def long_name(self) -> str:
        """«Uranio-238»"""
        return f"{self.name}-{self.a}"

    @property
    def radioactive(self) -> bool:
        return not self.stable and bool(self.modes) and bool(self.half_life)

    @property
    def lam(self) -> float:
        """Constante de decaimiento λ = ln2 / T½ (1/s). 0 si es estable."""
        return decay_constant(self.half_life) if self.radioactive else 0.0

    def main_mode(self) -> Mode | None:
        return self.modes[0] if self.modes else None

    def radiations(self) -> set[str]:
        """Tipos de radiación que emite (α, β y casi siempre γ acompañando)."""
        out = {m.radiation for m in self.modes if m.fraction > 0}
        if out & {"alpha", "beta"}:
            out.add("gamma")
        return out


@lru_cache(maxsize=1)
def _all() -> dict[str, Nuclide]:
    with DATA_FILE.open(encoding="utf-8") as fh:
        raw = json.load(fh)["nuclides"]
    out = {}
    for key, d in raw.items():
        modes = tuple(Mode(m[0], float(m[1]), m[2]) for m in d["d"])
        out[key] = Nuclide(d["z"], d["a"], d["m"] or float(d["a"]), d["hl"], bool(d["st"]), d["ab"], modes)
    return out


def nuclide(z_or_key, a: int | None = None) -> Nuclide | None:
    key = z_or_key if a is None else f"{z_or_key}-{a}"
    return _all().get(key)


def all_nuclides() -> list[Nuclide]:
    return list(_all().values())


def isotopes_of(z: int) -> list[Nuclide]:
    return sorted((n for n in _all().values() if n.z == z), key=lambda n: n.a)


def default_isotope(z: int) -> Nuclide | None:
    """El isótopo radiactivo más representativo de un elemento: el natural más abundante;
    si no hay naturales, el de vida media más larga (C → C-14, K → K-40, U → U-238)."""
    radio = [n for n in isotopes_of(z) if n.radioactive]
    if not radio:
        return None
    if z == 6:
        return nuclide(6, 14)
    natural = [n for n in radio if n.abundance]
    if natural:
        return max(natural, key=lambda n: n.abundance)
    return max(radio, key=lambda n: n.half_life or 0)


_PARSE = re.compile(r"^\s*([A-Za-zÁÉÍÓÚáéíóúñÑ]+)\s*[-‐ ]?\s*(\d{1,3})\s*$")
_PARSE_PRE = re.compile(r"^\s*(\d{1,3})\s*[-‐ ]?\s*([A-Za-z]{1,2})\s*$")


def parse(text: str) -> Nuclide | None:
    """«U-238», «u238», «238U», «uranio 238», «Carbono-14»."""
    t = text.strip().translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789"))
    m = _PARSE.match(t)
    if m:
        sym, a = m.group(1), int(m.group(2))
    else:
        m = _PARSE_PRE.match(t)
        if not m:
            return None
        a, sym = int(m.group(1)), m.group(2)
    e = repo.by_symbol(sym)
    if e is None:
        from unicodedata import normalize

        def fold(s: str) -> str:
            return normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
        e = next((x for x in repo.load() if fold(x["name"]) == fold(sym)), None)
    if e is None:
        return None
    return nuclide(e["z"], a)


def search(text: str, limit: int = 12) -> list[Nuclide]:
    """Isótopos que coinciden con el texto (radiactivos primero)."""
    exact = parse(text)
    out: list[Nuclide] = [exact] if exact else []
    t = text.strip()
    if not t:
        return out
    m = re.match(r"^\s*([A-Za-zÁÉÍÓÚáéíóúñÑ]+)\s*[-‐ ]?\s*(\d*)\s*$", t)
    if m:
        sym, digits = m.group(1), m.group(2)
        cands = []
        from unicodedata import normalize

        def fold(s: str) -> str:
            return normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
        for e in repo.load():
            if e["symbol"].lower() == sym.lower() or fold(e["name"]).startswith(fold(sym)):
                cands.extend(isotopes_of(e["z"]))
        cands = [n for n in cands if not digits or str(n.a).startswith(digits)]
        cands.sort(key=lambda n: (not n.radioactive, -(n.abundance or 0), -(n.half_life or 0)))
        for n in cands:
            if n not in out:
                out.append(n)
    return out[:limit]


# ----------------------------------------------------------- magnitudes
def decay_constant(half_life_s: float | None) -> float:
    """λ = ln2 / T½."""
    if not half_life_s or half_life_s <= 0:
        return 0.0
    return LN2 / half_life_s


def remaining_fraction(t: float, half_life_s: float) -> float:
    return math.exp(-decay_constant(half_life_s) * t)


def activity(n_atoms: float, half_life_s: float | None) -> float:
    """Actividad A = λN, en becquerel."""
    return decay_constant(half_life_s) * n_atoms


def atoms_from_grams(grams: float, molar_mass: float) -> float:
    return grams / molar_mass * AVOGADRO


def atoms_from_moles(moles: float) -> float:
    return moles * AVOGADRO


def grams_from_atoms(n: float, molar_mass: float) -> float:
    return n * molar_mass / AVOGADRO


# ---------------------------------------------------------------- cadenas
@dataclass(slots=True)
class Chain:
    members: list[Nuclide]
    # aristas (padre, hijo, modo, fracción) con índices en `members`
    edges: list[tuple[int, int, Mode]] = field(default_factory=list)
    fission: dict[int, float] = field(default_factory=dict)   # índice -> fracción de FE

    def index(self, key: str) -> int:
        return next(i for i, m in enumerate(self.members) if m.key == key)

    @property
    def root(self) -> Nuclide:
        return self.members[0]

    def ends(self) -> list[Nuclide]:
        """Finales de la cadena (estables o sin datos)."""
        parents = {p for p, _c, _m in self.edges}
        return [m for i, m in enumerate(self.members) if i not in parents]

    def lambdas(self) -> list[float]:
        return [m.lam for m in self.members]


def build_chain(start: Nuclide | str, min_branch: float = 1e-3, max_members: int = 60) -> Chain:
    """Cadena de decaimiento desde `start` hasta los isótopos estables.

    Ramas con menos de `min_branch` de probabilidad se ignoran (salvo que sean la única)."""
    root = nuclide(start) if isinstance(start, str) else start
    if root is None:
        raise KeyError(start)
    seen: dict[str, int] = {}
    order: list[Nuclide] = []
    raw_edges: list[tuple[str, str, Mode]] = []
    fission: dict[str, float] = {}

    def visit(n: Nuclide) -> None:
        if n.key in seen or len(order) >= max_members:
            return
        seen[n.key] = -1
        if n.radioactive:
            kept = [m for m in n.modes if m.fraction >= min_branch or m is n.modes[0]]
            total = sum(m.fraction for m in kept) or 1.0
            for m in kept:
                # las ramas descartadas se reparten entre las que quedan (se conservan los átomos)
                m = Mode(m.kind, m.fraction / total, m.child)
                if m.child is None:
                    fission[n.key] = fission.get(n.key, 0) + m.fraction
                    continue
                child = nuclide(m.child)
                if child is None:
                    continue
                raw_edges.append((n.key, child.key, m))
                visit(child)
        order.append(n)

    visit(root)
    order.reverse()          # orden topológico: padres antes que hijos
    idx = {n.key: i for i, n in enumerate(order)}
    edges = [(idx[p], idx[c], m) for p, c, m in raw_edges if p in idx and c in idx]
    return Chain(order, edges, {idx[k]: f for k, f in fission.items() if k in idx})


# ---------------------------------------------------------------- Bateman
class Bateman:
    """Solución analítica de dN/dt = M·N para una cadena con ramas (orden topológico).

    N_k(t) = Σ_j C[k][j]·e^(−λ_j t). Si dos λ coinciden se separan un poquito."""

    def __init__(self, chain: Chain, n0: list[float] | float = 1.0) -> None:
        self.chain = chain
        k = len(chain.members)
        lam = chain.lambdas()
        # λ repetidos: perturbar (no hay solución con términos t·e^(−λt) acá)
        for i in range(k):
            for j in range(i):
                if lam[i] and abs(lam[i] - lam[j]) <= 1e-9 * lam[i]:
                    lam[i] *= 1 + 1e-6
        self.lam = lam
        if isinstance(n0, (int, float)):
            n0 = [float(n0)] + [0.0] * (k - 1)
        self.n0 = list(n0)
        parents: list[list[tuple[int, float]]] = [[] for _ in range(k)]
        for p, c, m in chain.edges:
            parents[c].append((p, m.fraction * lam[p]))
        C = [[0.0] * k for _ in range(k)]
        for i in range(k):
            for j in range(i):
                s = sum(rate * C[p][j] for p, rate in parents[i])
                if s:
                    C[i][j] = s / (lam[i] - lam[j])
            C[i][i] = self.n0[i] - sum(C[i][j] for j in range(i))
        self.C = C
        # piso de ruido: debajo de esto la suma de exponenciales es puro redondeo
        self.floor = [1e-13 * max((abs(c) for c in row), default=0.0) for row in C]

    def at(self, t: float) -> list[float]:
        """N de cada miembro al tiempo t (s).

        Se usa N_k = N_k(0) + Σ_j C_kj·(e^(−λ_j t) − 1) con expm1: algebraicamente igual
        (Σ_j C_kj = N_k(0)) pero sin la cancelación catastrófica a tiempos cortos."""
        e = [math.expm1(-l * t) if l * t < 745 else -1.0 for l in self.lam]
        out = []
        for k, row in enumerate(self.C):
            v = self.n0[k] + sum(c * x for c, x in zip(row, e) if c)
            out.append(v if v > self.floor[k] else 0.0)
        return out

    def curves(self, times: list[float]) -> list[list[float]]:
        """N(t) de cada miembro en cada tiempo: lista por tiempo."""
        return [self.at(t) for t in times]

    def activity(self, t: float, values: list[float] | None = None) -> float:
        n = values if values is not None else self.at(t)
        return sum(l * x for l, x in zip(self.chain.lambdas(), n))

    def mass_grams(self, t: float, values: list[float] | None = None) -> float:
        n = values if values is not None else self.at(t)
        return sum(grams_from_atoms(x, m.mass) for x, m in zip(n, self.chain.members))


def time_range(chain: Chain) -> tuple[float, float]:
    """(t mínimo, t máximo) razonables para el deslizador logarítmico, en segundos."""
    hls = [m.half_life for m in chain.members if m.radioactive]
    if not hls:
        return 1.0, YEAR
    root_hl = chain.root.half_life or max(hls)
    lo = max(min(hls) * 0.05, 1e-9)
    hi = max(max(hls), root_hl) * 12
    lo = min(lo, root_hl * 1e-3)
    return lo, hi


# ------------------------------------------------------------ Monte Carlo
@dataclass(slots=True)
class Event:
    t: float
    kind: str        # modo (A, B-, …)
    src: int         # índice del miembro que decae
    dst: int         # índice del hijo (-1 si fisión)


def sample_histories(chain: Chain, n: int, seed: int | None = None,
                     horizon: float = math.inf) -> list[list[Event]]:
    """Historia completa de `n` átomos del primer miembro: cada uno decae en tiempos
    exponenciales y elige rama según la fracción. Exacto (no depende del paso de tiempo)."""
    rng = random.Random(seed)
    lam = chain.lambdas()
    outs: dict[int, list[tuple[int, Mode]]] = {}
    for p, c, m in chain.edges:
        outs.setdefault(p, []).append((c, m))
    for i, f in chain.fission.items():
        outs.setdefault(i, []).append((-1, Mode("SF", f, None)))
    hist: list[list[Event]] = []
    for _ in range(n):
        ev: list[Event] = []
        cur, t = 0, 0.0
        while lam[cur] > 0 and cur in outs:
            t += rng.expovariate(lam[cur])
            if t > horizon:
                break
            opts = outs[cur]
            total = sum(m.fraction for _c, m in opts) or 1.0
            r = rng.random() * total
            for c, m in opts:
                r -= m.fraction
                if r <= 0:
                    break
            ev.append(Event(t, m.kind, cur, c))
            if c < 0:
                break
            cur = c
        hist.append(ev)
    return hist


def state_at(history: list[Event], t: float) -> int:
    """Índice del miembro en que está el átomo al tiempo t (-1 si fisionó)."""
    cur = 0
    for e in history:
        if e.t > t:
            break
        cur = e.dst
    return cur


# --------------------------------------------------------------- datación
C14_HALF_LIFE = 5730 * YEAR          # vida media de Libby corregida (Cambridge)
U238_HALF_LIFE = 4.468e9 * YEAR
U235_HALF_LIFE = 7.038e8 * YEAR


def age_from_fraction(fraction: float, half_life_s: float) -> float:
    """Edad (s) de una muestra que conserva `fraction` (0-1] del isótopo padre."""
    if fraction <= 0:
        return math.inf
    if fraction >= 1:
        return 0.0
    return -math.log(fraction) / decay_constant(half_life_s)


def carbon14_age(fraction_modern: float) -> float:
    """Edad por radiocarbono a partir del C-14 que queda respecto de un ser vivo (0-1)."""
    return age_from_fraction(fraction_modern, C14_HALF_LIFE)


def uranium_lead_age(pb_per_u: float, half_life_s: float = U238_HALF_LIFE) -> float:
    """Edad U–Pb: t = ln(1 + Pb/U) / λ (todo el plomo radiogénico vino del uranio)."""
    if pb_per_u <= 0:
        return 0.0
    return math.log1p(pb_per_u) / decay_constant(half_life_s)


def pb_per_u_at(t: float, half_life_s: float = U238_HALF_LIFE) -> float:
    """Inverso de uranium_lead_age: Pb/U que se acumula en t segundos."""
    return math.expm1(decay_constant(half_life_s) * t)


# --------------------------------------------------------------- blindaje
@dataclass(frozen=True, slots=True)
class Material:
    key: str
    name: str
    density: float           # g/cm³
    gamma_mu: float          # coeficiente másico de atenuación γ a ~1 MeV (cm²/g)
    alpha_range: float       # alcance másico de α de 5 MeV (mg/cm²)
    color: str               # para dibujarlo (sin amarillo)


MATERIALS: dict[str, Material] = {m.key: m for m in (
    Material("papel", "Papel", 0.80, 0.0695, 4.6, "#d9cfc0"),
    Material("piel", "Piel", 1.09, 0.0700, 4.4, "#c98f7a"),
    Material("agua", "Agua", 1.00, 0.0707, 4.4, "#5a9bd5"),
    Material("aluminio", "Aluminio", 2.70, 0.0615, 5.9, "#a7b1bd"),
    Material("hormigon", "Hormigón", 2.30, 0.0635, 5.5, "#8d8a84"),
    Material("plomo", "Plomo", 11.35, 0.0710, 13.6, "#56606e"),
)}
AIR = Material("aire", "Aire", 0.001205, 0.0636, 4.5, "#000000")

# Energías típicas (MeV) para cada tipo de radiación
ALPHA_E = 5.0
BETA_E = 1.0
GAMMA_E = 1.0


def beta_range(e_mev: float = BETA_E) -> float:
    """Alcance másico máximo de un β (g/cm²), Katz–Penfold."""
    if e_mev <= 0.8:
        return 0.412 * e_mev ** (1.265 - 0.0954 * math.log(e_mev))
    return 0.530 * e_mev - 0.106


def transmission(kind: str, material: Material, thickness_cm: float) -> float:
    """Fracción (0-1) de partículas `kind` ('alpha', 'beta', 'gamma') que atraviesa el material."""
    if thickness_cm <= 0:
        return 1.0
    mass = material.density * thickness_cm          # g/cm²
    if kind == "alpha":
        r = material.alpha_range / 1000.0             # g/cm²
        # corte suave alrededor del alcance (straggling de ~4 %)
        x = (mass - r) / (0.04 * r)
        return 1.0 / (1.0 + math.exp(min(60.0, x)))
    if kind == "beta":
        r = beta_range(BETA_E)
        if mass >= r:
            return 0.0
        mu = 17.0 * BETA_E ** -1.14                   # cm²/g
        return math.exp(-mu * mass) * (1 - mass / r) ** 0.5
    return math.exp(-material.gamma_mu * mass)


def half_value_layer(material: Material) -> float:
    """Espesor (cm) que deja pasar la mitad de los γ."""
    return LN2 / (material.gamma_mu * material.density)


def shield(kind: str, layers: list[tuple[str, float]], distance_cm: float = 0.0,
           ref_distance_cm: float = 10.0) -> dict[str, float]:
    """Atravesar capas [(material, espesor cm)] y una distancia de aire.

    Devuelve `shield` (fracción que atraviesa las capas y el aire) y `total`, que suma la
    ley de la inversa del cuadrado respecto de `ref_distance_cm`."""
    f = 1.0
    for key, t in layers:
        mat = MATERIALS.get(key)
        if mat is not None:
            f *= transmission(kind, mat, t)
    air = transmission(kind, AIR, distance_cm)
    f *= air
    geo = inverse_square(distance_cm, ref_distance_cm)
    return {"shield": f, "air": air, "geometry": geo, "total": f * geo}


# Factores de ponderación de la radiación (ICRP 103): un gray de α daña como 20 de β o γ.
RADIATION_WEIGHT = {"alpha": 20.0, "beta": 1.0, "gamma": 1.0}
RADIATION_ENERGY = {"alpha": ALPHA_E, "beta": BETA_E, "gamma": GAMMA_E}
DEAD_SKIN_CM = 0.007        # capa córnea de la piel (~70 µm de células muertas)


def equivalent_dose_shares(arriving: dict[str, float], inside: bool = False) -> dict[str, float]:
    """Reparto (0-1) de la dosis equivalente entre α, β y γ.

    `arriving` es la fracción de cada tipo que llega al cuerpo (o la que emite la fuente).
    Afuera del cuerpo, las α tienen que cruzar la piel muerta (casi nunca lo logran);
    adentro (respirada o tragada) cada partícula deja toda su energía en tejido vivo.
    Cuenta energía típica × w_R: es una comparación, no una dosis absoluta."""
    raw = {}
    for kind, frac in arriving.items():
        f = max(0.0, frac)
        if kind == "alpha" and not inside:
            f *= transmission("alpha", MATERIALS["piel"], DEAD_SKIN_CM)
        raw[kind] = f * RADIATION_ENERGY.get(kind, 1.0) * RADIATION_WEIGHT.get(kind, 1.0)
    total = sum(raw.values())
    return {k: (v / total if total > 0 else 0.0) for k, v in raw.items()}


def inverse_square(distance_cm: float, ref_distance_cm: float = 10.0) -> float:
    """Intensidad relativa a la de `ref_distance_cm` (≤ 1 dentro de esa distancia se satura)."""
    d = max(distance_cm, 1e-6)
    return min(1.0, (ref_distance_cm / d) ** 2)


# ---------------------------------------------------------------- textos
def format_duration(seconds: float, sig: int = 3) -> str:
    """Duración legible en español: «3,2 µs», «12 min», «4.468 millones de años»."""
    if seconds is None or math.isnan(seconds):
        return "—"
    if math.isinf(seconds):
        return "∞"
    if seconds <= 0:
        return "0 s"

    def n(v: float) -> str:
        if v >= 100:
            return repo.format_number(round(v), 0)
        d = max(0, sig - 1 - int(math.floor(math.log10(v)))) if v > 0 else 0
        return repo.format_number(round(v, d), d) if d else repo.format_number(round(v), 0)

    if seconds < 1e-6:
        if seconds < 1e-9:
            return f"{repo.format_number(seconds, None)} s"
        return f"{n(seconds * 1e9)} ns"
    if seconds < 1e-3:
        return f"{n(seconds * 1e6)} µs"
    if seconds < 1:
        return f"{n(seconds * 1e3)} ms"
    if seconds < 60:
        return f"{n(seconds)} s"
    if seconds < 3600:
        return f"{n(seconds / 60)} min"
    if seconds < 86400:
        return f"{n(seconds / 3600)} h"
    if seconds < YEAR:
        return f"{n(seconds / 86400)} días"
    y = seconds / YEAR
    if y < 1e3:
        return f"{n(y)} años"
    if y < 1e6:
        return f"{n(y / 1e3)} mil años"
    if y < 1e9:
        return f"{n(y / 1e6)} millones de años"
    if y < 1e12:
        return f"{n(y / 1e9)} mil millones de años"
    return f"{repo.format_number(y, None)} años"


def format_sci(v: float, unit: str = "") -> str:
    """Número grande o chico con formato argentino («6,02 × 10²³»)."""
    if v == 0:
        s = "0"
    elif 1e-3 <= abs(v) < 1e6:
        s = repo.format_number(v, 3 if abs(v) < 10 else 2 if abs(v) < 1000 else 0)
    else:
        exp = int(math.floor(math.log10(abs(v))))
        mant = v / 10 ** exp
        if round(mant, 2) >= 10:
            mant /= 10
            exp += 1
        s = f"{repo.format_number(round(mant, 2), 2)} × 10{str(exp).replace('-', '⁻').translate(SUP)}"
    return f"{s} {unit}".strip()
