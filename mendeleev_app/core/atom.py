"""Modelo del átomo para la vista 3D (Python puro, sin Qt).

- `isotope(e, a)`: Z, N y A del isótopo que se muestra (por defecto, el número másico más cercano a la
  masa atómica). `isotope_options(z)` da la lista corta para elegir otro (estables, naturales y los
  radiactivos que duran algo) y `isotope_tag(nuc)` lo describe en palabras («estable · 98,94 % del natural»).
- `shells(e)`: electrones por capa (modelo de Bohr), sacados de la configuración electrónica.
- `pack_nucleus(z, n)`: posiciones de protones y neutrones en una bola compacta. Se calcula una vez por
  isótopo (memoizado), así girar no cuesta nada.
- `subshells(e)` y `cloud(e, radii)`: subcapas ocupadas y puntos de las nubes de los orbitales (s, p, d, f).
- `shell_radii(count, nucleus_r)`: radios de las órbitas (no a escala: el átomo real es ~100.000 veces el
  núcleo; acá se achica para que entre en la pantalla).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache

NUCLEON_R = 0.045          # radio de cada esferita del núcleo (unidades de escena; la última capa mide 1)
_R2A, _R2B = 0.7548776662466927, 0.5698402909980532   # 1/g y 1/g² con g el número plástico
_ORB = re.compile(r"(\d+)[spdfg](\d+)")


@dataclass(frozen=True, slots=True)
class Isotope:
    z: int
    n: int

    @property
    def a(self) -> int:
        return self.z + self.n


def isotope(e: dict, a: int | None = None) -> Isotope:
    """El isótopo con número másico `a`; sin `a`, el «típico»: masa atómica redondeada
    (U → 238, C → 12, Cl → 35)."""
    z = int(e["z"])
    if a is None:
        w = e.get("atomic_weight")
        a = int(round(float(w))) if w else int(round(z * 2.5))
    return Isotope(z, max(0, int(a) - z))


ISO_MIN_HALF_LIFE = 3600.0   # los radiactivos que viven menos de 1 h no suman a la lista (son cientos)


def isotope_options(z: int, typical: int | None = None, limit: int = 12) -> list:
    """Isótopos para elegir en la vista (objetos `decay.Nuclide`, ordenados por A).

    Entran todos los naturales (los estables de verdad son todos naturales: el dataset marca «estable»
    a algunos artificiales sin vida media medida, como C-21 o Tc-83, y esos no van); después, los radiactivos que duran al menos una hora,
    de la vida media más larga a la más corta, hasta `limit`. Si un elemento no tiene ninguno así (los
    superpesados), los 3 que más duran. El típico (`typical`) entra siempre si existe."""
    from . import decay as dk   # import tardío: la vista del átomo carga sin leer decay.json

    every = dk.isotopes_of(z)
    keep = [n for n in every if n.abundance]
    others = sorted((n for n in every if n not in keep and n.half_life),
                    key=lambda n: -n.half_life)
    long_lived = [n for n in others if n.half_life >= ISO_MIN_HALF_LIFE]
    keep += long_lived[: max(0, limit - len(keep))]
    if not keep:
        keep = others[:3]
    if typical is not None and all(n.a != typical for n in keep):
        extra = next((n for n in every if n.a == typical), None)
        if extra is not None:
            keep.append(extra)
    return sorted(keep, key=lambda n: n.a)


def isotope_tag(nuc) -> str:
    """En palabras: «estable · 98,94 % del natural», «radiactivo · vida media 5.700 años»."""
    from . import decay as dk
    from . import repository as repo

    if nuc.stable and nuc.abundance:
        tag = "estable"
    elif not nuc.half_life:
        tag = "vida media desconocida"
    else:
        tag = f"radiactivo · vida media {dk.format_duration(nuc.half_life)}"
    if nuc.abundance:
        ab = nuc.abundance
        tag += f" · {repo.format_number(ab, 2 if ab >= 1 else 4)} % del natural"
    return tag


def shells(e: dict) -> list[int]:
    """Electrones en cada capa (n = 1, 2, 3…) según `electron_config_full`.

    Si falta la configuración, se llenan las capas con 2, 8, 18, 32… (aproximado)."""
    cfg = e.get("electron_config_full") or ""
    counts: dict[int, int] = {}
    for n, k in _ORB.findall(cfg):
        counts[int(n)] = counts.get(int(n), 0) + int(k)
    if counts and sum(counts.values()) == int(e["z"]):
        return [counts.get(i, 0) for i in range(1, max(counts) + 1)]
    left, out, n = int(e["z"]), [], 1
    while left > 0:
        take = min(left, 2 * n * n)
        out.append(take)
        left -= take
        n += 1
    return out


def nucleus_radius(a: int) -> float:
    """Radio de la bola del núcleo (crece como A^(1/3), igual que los núcleos de verdad)."""
    return NUCLEON_R * 1.18 * max(1, a) ** (1.0 / 3.0) if a > 1 else 0.0


@lru_cache(maxsize=32)
def pack_nucleus(z: int, n: int) -> tuple[tuple[float, float, float, bool], ...]:
    """Posiciones (x, y, z, es_protón) de los A nucleones, centradas en el origen.

    Capas de cebolla con radio ∝ (k/A)^(1/3): reparte parejo el volumen de la bola sin superponer
    mucho. Protones y neutrones se intercalan con un paso fijo (determinista, sin azar) para que los
    dos colores queden mezclados como en los dibujos de los libros."""
    a = z + n
    if a <= 0:
        return ()
    if a == 1:
        return ((0.0, 0.0, 0.0, z == 1),)
    R = nucleus_radius(a)
    pts = []
    for k in range(a):
        t = (k + 0.5) / a
        r = R * t ** (1.0 / 3.0)
        # dirección con la secuencia R2 (dos irracionales independientes): con el ángulo de oro solo,
        # la altura y el giro quedan atados y el núcleo sale como un disco
        y = 1.0 - 2.0 * ((0.5 + k * _R2A) % 1.0)
        ring = math.sqrt(max(0.0, 1.0 - y * y))
        phi = 2.0 * math.pi * ((0.5 + k * _R2B) % 1.0)
        pts.append((r * ring * math.cos(phi), r * y, r * ring * math.sin(phi)))
    # intercalar: el protón i va al lugar más cercano a la proporción z/a del recorrido
    protons = {int((i + 0.5) * a / z) for i in range(z)} if z else set()
    return tuple((x, y, zz, k in protons) for k, (x, y, zz) in enumerate(pts))


def shell_radii(count: int, nucleus_r: float) -> list[float]:
    """Radio de cada órbita: la primera un poco afuera del núcleo y la última en 1."""
    if count <= 0:
        return []
    first = max(0.34, nucleus_r + 0.14)
    if count == 1:
        return [max(first, 0.55)]
    step = (1.0 - first) / (count - 1)
    return [first + i * step for i in range(count)]


def shell_tilt(i: int) -> tuple[float, float]:
    """Inclinación (alrededor de X y de Y) de la órbita i: cada capa en su plano, fijo y prolijo."""
    return (0.35 + 0.55 * math.sin(i * 2.1 + 0.4), i * 0.9)


def shell_speed(i: int) -> float:
    """Vueltas por segundo de la capa i (las de adentro, más rápido)."""
    return 0.32 / (1.0 + 0.55 * i)


# ---------------------------------------------------------------- nubes (orbitales s, p, d, f)
_L = {"s": 0, "p": 1, "d": 2, "f": 3, "g": 4}
_SUB = re.compile(r"(\d+)([spdfg])(\d+)")
CLOUD_BUDGET = 5200        # puntos en total (Python puro: proyectarlos cada cuadro tiene que ser barato)
_PTS_PER_E = 480           # puntos por electrón en átomos chicos


def _ang(l: int, m: int, x: float, y: float, z: float) -> float:
    """Parte angular real (sin normalizar) del orbital (l, m) en la dirección unitaria (x, y, z)."""
    if l == 0:
        return 1.0
    if l == 1:
        return (x, y, z)[m]
    if l == 2:
        return (x * y, y * z, x * z, x * x - y * y, 3 * z * z - 1)[m]
    return (z * (5 * z * z - 3), x * (5 * z * z - 1), y * (5 * z * z - 1), z * (x * x - y * y),
            2 * x * y * z, x * (x * x - 3 * y * y), y * (3 * x * x - y * y))[m]


_ANG_MAX = {(0, 0): 1.0}


def _ang_max(l: int, m: int) -> float:
    """Máximo de _ang² sobre la esfera (para el muestreo por rechazo), buscado una vez."""
    key = (l, m)
    if key not in _ANG_MAX:
        best, k = 0.0, 4000
        for i in range(k):
            y = 1.0 - 2.0 * (i + 0.5) / k
            ring = math.sqrt(1.0 - y * y)
            phi = i * 2.399963229728653
            best = max(best, _ang(l, m, ring * math.cos(phi), y, ring * math.sin(phi)) ** 2)
        _ANG_MAX[key] = best * 1.02
    return _ANG_MAX[key]


def subshells(e: dict) -> list[tuple[int, int, int]]:
    """(n, l, electrones) de cada subcapa ocupada: '1s2 2s2 2p4' → [(1,0,2), (2,0,2), (2,1,4)]."""
    out = [(int(n), _L[t], int(k)) for n, t, k in _SUB.findall(e.get("electron_config_full") or "")]
    if out and sum(k for *_, k in out) == int(e["z"]):
        return [s for s in out if s[2] > 0]
    # sin configuración: una nube s por capa de Bohr (aproximado, pero dibuja algo)
    return [(i + 1, 0, c) for i, c in enumerate(shells(e)) if c]


def orbital_fill(l: int, count: int) -> list[int]:
    """Electrones en cada orbital de la subcapa (regla de Hund: primero uno en cada uno, después pares)."""
    m = 2 * l + 1
    return [(1 if i < count else 0) + (1 if i < count - m else 0) for i in range(m)]


@lru_cache(maxsize=16)
def _cloud(config: str, z: int, radii: tuple[float, ...], seed: int):
    import random

    rnd = random.Random(seed)
    subs = subshells({"z": z, "electron_config_full": config})
    n_max = max((n for n, *_ in subs), default=1)
    is_core = [n < n_max and count == 2 * (2 * l + 1) for n, l, count in subs]
    # los de afuera (y las subcapas a medio llenar) se llevan más puntos: son las formas que importan
    weight = sum((0.35 if c else 1.0) * k for c, (*_, k) in zip(is_core, subs))
    per_e = min(_PTS_PER_E, CLOUD_BUDGET / max(1.0, weight))
    pts = []
    for (n, l, count), core in zip(subs, is_core):
        r_n = radii[min(n, len(radii)) - 1] if radii else 1.0
        # forma radial: gamma con moda en la órbita de Bohr; las subcapas con más l, un poco más afuera
        k = 16.0 + 2.0 * l
        # la s queda más adentro y los lóbulos p, d, f salen hasta la órbita: si no, la bola s los tapa
        scale = r_n * (0.6 if l == 0 else 0.86 + 0.04 * l) / (k - 1.0)
        for m, ne in enumerate(orbital_fill(l, count)):
            if not ne:
                continue
            top = _ang_max(l, m)
            for _ in range(max(6, int(round(per_e * ne * (0.35 if core else 1.0))))):
                while True:   # dirección con densidad ∝ ángulo⁴ (rechazo): ψ² con los lóbulos resaltados
                    y = rnd.uniform(-1.0, 1.0)
                    phi = rnd.uniform(0.0, 2.0 * math.pi)
                    ring = math.sqrt(1.0 - y * y)
                    x, zz = ring * math.cos(phi), ring * math.sin(phi)
                    if rnd.random() * top * top <= _ang(l, m, x, y, zz) ** 4:
                        break
                r = rnd.gammavariate(k, scale)
                pts.append((x * r, y * r, zz * r, l, m, core))
    return tuple(pts)


def cloud(e: dict, radii: list[float]) -> tuple[tuple[float, float, float, int, int, bool], ...]:
    """Puntos (x, y, z, l, m, de_adentro) repartidos como la densidad de los electrones: más puntos donde es más probable
    encontrar uno. Formas reales de los orbitales (s bola, p lóbulos, d tréboles, f flores), tamaño ajustado
    a las órbitas de Bohr de la vista. `de_adentro` marca las subcapas llenas de capas internas (se dibujan
    tenues: llenas son una bola pareja y taparían las formas de afuera). Determinista (semilla = Z) y memoizado: se arma una vez."""
    return _cloud(e.get("electron_config_full") or "", int(e["z"]), tuple(round(r, 6) for r in radii),
                  int(e["z"]))


# ---------------------------------------------------------------- escena con varios átomos
SCENE_MAX = 4                # átomos que entran a la vez en la escena


def scene_size(e: dict) -> float:
    """Tamaño relativo del átomo en la escena (la última órbita mide esto): sigue el radio atómico,
    con raíz para que el hidrógeno no quede como un punto al lado del cesio."""
    r = e.get("atomic_radius")
    if not r:
        r = 60.0 + 25.0 * len(shells(e))     # sin dato (los superpesados): por la cantidad de capas
    return max(0.5, min(1.4, (float(r) / 140.0) ** 0.5))


def scene_layout(sizes: list[float], gap: float = 0.45) -> list[float]:
    """Centro (x) de cada átomo, en fila de izquierda a derecha y centrada en 0: cada uno ocupa su
    diámetro (2·tamaño) más un espacio entre vecinos, así no se tocan aunque giren."""
    if not sizes:
        return []
    total = sum(2 * s for s in sizes) + gap * (len(sizes) - 1)
    out, x = [], -total / 2
    for s in sizes:
        out.append(x + s)
        x += 2 * s + gap
    return out


def scene_extent(sizes: list[float], gap: float = 0.45) -> tuple[float, float]:
    """(medio ancho, medio alto) de la fila de átomos, para encuadrarla."""
    if not sizes:
        return (1.0, 1.0)
    return ((sum(2 * s for s in sizes) + gap * (len(sizes) - 1)) / 2, max(sizes))


# ---------------------------------------------------------------- vibrar con la temperatura
AGITATION_T_MAX = 6273.15       # K: el tope del termómetro de la ventana 3D (6.000 °C)
AGITATION_X = 0.2               # corrimiento máximo a lo ancho: menos que medio espacio entre átomos
AGITATION_Y = 0.3               # a lo alto hay más lugar
_AGITATION_STATE = {"solid": 0.35, "liquid": 0.65, "gas": 1.0}


def heat_level(t_k: float) -> float:
    """0 (cero absoluto) a 1 (tope del termómetro). Sube rápido al principio para que a temperatura
    ambiente ya se note el temblor."""
    return max(0.0, min(1.0, t_k / AGITATION_T_MAX)) ** 0.4


def agitation(t_k: float, state: str, a: int) -> tuple[float, float, float]:
    """(amplitud x, amplitud y, vueltas por segundo) del temblor de un átomo de número másico `a`.

    Un sólido tiembla rápido y cortito en su lugar; un líquido se hamaca; un gas va más lejos. A igual
    temperatura los pesados van más lento. Es una ilustración, no una simulación."""
    u = heat_level(t_k)
    reach = u * _AGITATION_STATE.get(state, 0.35)
    base = {"solid": 1.6 + 4.5 * u, "liquid": 0.8 + 2.2 * u, "gas": 0.6 + 1.9 * u}.get(state, 1.6 + 4.5 * u)
    heavy = max(0.55, min(1.5, (23.0 / max(1, a)) ** 0.25))
    return (min(AGITATION_X, 0.45 * reach), min(AGITATION_Y, 0.7 * reach), base * heavy if u else 0.0)


def jitter(phase: float, amp_x: float, amp_y: float, seed: int) -> tuple[float, float]:
    """Corrimiento (x, y) en el instante `phase` (en vueltas). Mezcla dos ondas por eje para que no se
    vea como un péndulo; nunca pasa de las amplitudes. `seed` desfasa a cada átomo."""
    w = 2 * math.pi * phase
    s = seed * 2.399
    x = 0.65 * math.sin(w + s) + 0.35 * math.sin(2.31 * w + 3 * s)
    y = 0.65 * math.sin(1.27 * w + 2 * s + 1.0) + 0.35 * math.sin(2.83 * w + 5 * s)
    return (amp_x * x, amp_y * y)
