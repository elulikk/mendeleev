"""Modelo del átomo para la vista 3D (Python puro, sin Qt).

- `isotope(e)`: Z, N y A del isótopo que se muestra (el número másico más cercano a la masa atómica).
- `shells(e)`: electrones por capa (modelo de Bohr), sacados de la configuración electrónica.
- `pack_nucleus(z, n)`: posiciones de protones y neutrones en una bola compacta. Se calcula una vez por
  isótopo (memoizado), así girar no cuesta nada.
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


def isotope(e: dict) -> Isotope:
    """El isótopo «típico»: número másico = masa atómica redondeada (U → 238, C → 12, Cl → 35)."""
    z = int(e["z"])
    w = e.get("atomic_weight")
    a = int(round(float(w))) if w else int(round(z * 2.5))
    return Isotope(z, max(0, a - z))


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
