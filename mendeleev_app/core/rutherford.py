"""Experimento de Rutherford (lámina de oro): dispersión de partículas α. Python puro.

Unidades: distancias en femtómetros (fm), energías en MeV, ángulos en radianes salvo que
el nombre diga `_deg`. La constante de Coulomb va como e²/(4πε₀) = 1,44 MeV·fm.

Dos modelos para comparar:
- **Rutherford**: toda la carga positiva en un núcleo puntual. La α sigue una hipérbola y se
  desvía tan(θ/2) = d / (2b), con d la distancia de máximo acercamiento en un choque de frente.
  La sección eficaz es dσ/dΩ = (d/4)² / sin⁴(θ/2).
- **Thomson** («pudín de pasas»): la carga positiva repartida en todo el átomo. Cada átomo apenas
  desvía la α; la suma de muchos desvíos chiquitos da una campana de ~1° y casi nada pasa de 90°.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

COULOMB = 1.44            # e²/(4πε₀) en MeV·fm
ALPHA_CHARGE = 2          # carga de la α (en e)
ALPHA_MASS = 3727.379     # MeV/c²
R0 = 1.2                  # radio nuclear: R = R0·A^(1/3) fm
B_MAX = 500.0             # parámetro de impacto máximo del haz simulado (fm)
THOMSON_RMS_DEG = 1.0     # desvío típico de Thomson para oro a 5 MeV (por eje, en grados)
REAL_GOLD_RATIO = 8000    # Geiger y Marsden (1909): ~1 de cada 8.000 rebotaba

RUTHERFORD = "rutherford"
THOMSON = "thomson"


# ------------------------------------------------------------------ fórmulas
def closest_approach(z: int, energy_mev: float) -> float:
    """Distancia de máximo acercamiento en un choque de frente (fm): d = k·zα·Z / E."""
    return COULOMB * ALPHA_CHARGE * z / energy_mev


def nuclear_radius(mass_number: float) -> float:
    return R0 * mass_number ** (1 / 3)


def deflection_angle(b: float, z: int, energy_mev: float) -> float:
    """Ángulo de desvío θ (rad) para un parámetro de impacto b (fm): tan(θ/2) = d/(2b)."""
    d = closest_approach(z, energy_mev)
    b = abs(b)
    if b == 0:
        return math.pi
    return 2 * math.atan(d / (2 * b))


def impact_parameter(theta: float, z: int, energy_mev: float) -> float:
    """El b (fm) que da un desvío θ: b = d / (2·tan(θ/2))."""
    if theta <= 0:
        return math.inf
    if theta >= math.pi:
        return 0.0
    return closest_approach(z, energy_mev) / (2 * math.tan(theta / 2))


def min_distance(b: float, z: int, energy_mev: float) -> float:
    """Distancia mínima al núcleo de la hipérbola (fm): r = (d/2)(1 + √(1 + (2b/d)²))."""
    d = closest_approach(z, energy_mev)
    return d / 2 * (1 + math.sqrt(1 + (2 * b / d) ** 2))


def cross_section(theta: float, z: int, energy_mev: float) -> float:
    """Sección eficaz diferencial de Rutherford dσ/dΩ (fm²/sr) ∝ 1/sin⁴(θ/2)."""
    s = math.sin(theta / 2)
    if s == 0:
        return math.inf
    d = closest_approach(z, energy_mev)
    return (d / 4) ** 2 / s ** 4


def thomson_rms(z: int, energy_mev: float) -> float:
    """Desvío típico por eje del modelo de Thomson (rad): crece con Z y baja con la energía."""
    return math.radians(THOMSON_RMS_DEG) * (z / 79) * (5.0 / energy_mev)


def fraction_beyond(theta: float, model: str, z: int, energy_mev: float, b_max: float = B_MAX) -> float:
    """Fracción teórica de α que salen desviadas más de θ."""
    if model == THOMSON:
        s = thomson_rms(z, energy_mev)
        return math.exp(-theta ** 2 / (2 * s * s))
    b = impact_parameter(theta, z, energy_mev)
    return min(1.0, (b / b_max) ** 2)


def expected_counts(edges_deg: list[float], n: int, model: str, z: int, energy_mev: float,
                    b_max: float = B_MAX) -> list[float]:
    """Conteos esperados por intervalo de ángulo para n disparos (curva teórica del histograma)."""
    out = []
    for a, b in zip(edges_deg, edges_deg[1:]):
        fa = fraction_beyond(math.radians(a), model, z, energy_mev, b_max)
        fb = fraction_beyond(math.radians(b), model, z, energy_mev, b_max)
        out.append(n * max(0.0, fa - fb))
    return out


# ------------------------------------------------------------------ disparos
@dataclass(slots=True)
class Shot:
    """Una α disparada: parámetro de impacto (fm), ángulo de desvío y para qué lado sale."""
    b: float
    theta: float      # rad, 0..π
    side: int         # +1 arriba, −1 abajo (proyección en el plano del dibujo)

    @property
    def theta_deg(self) -> float:
        return math.degrees(self.theta)


def shoot(model: str, z: int, energy_mev: float, rng: random.Random | None = None,
          b_max: float = B_MAX) -> Shot:
    """Una α al azar. Rutherford: b uniforme sobre el disco del haz (P(b) ∝ b)."""
    rng = rng or random
    side = 1 if rng.random() < 0.5 else -1
    if model == THOMSON:
        s = thomson_rms(z, energy_mev)
        theta = min(math.pi, math.hypot(rng.gauss(0, s), rng.gauss(0, s)))
        return Shot(b=b_max * math.sqrt(rng.random()), theta=theta, side=side)
    b = b_max * math.sqrt(rng.random())
    return Shot(b=b, theta=deflection_angle(b, z, energy_mev), side=side)


def shoot_many(n: int, model: str, z: int, energy_mev: float, seed: int | None = None,
               b_max: float = B_MAX) -> list[Shot]:
    rng = random.Random(seed)
    return [shoot(model, z, energy_mev, rng, b_max) for _ in range(n)]


def histogram(shots, edges_deg: list[float]) -> list[int]:
    counts = [0] * (len(edges_deg) - 1)
    top = len(counts) - 1
    lo, hi = edges_deg[0], edges_deg[-1]
    step = (hi - lo) / len(counts)
    for s in shots:
        a = s.theta_deg if isinstance(s, Shot) else s
        i = int((a - lo) / step)
        counts[min(max(i, 0), top)] += 1
    return counts


# ------------------------------------------------------------------ trayectorias
def trajectory(b: float, z: int, energy_mev: float, extent: float, samples: int = 140) -> list[tuple[float, float]]:
    """Camino de una α que entra desde la izquierda a altura b, con el núcleo en el origen.

    Integra la fuerza de Coulomb con velocity Verlet y paso adaptativo (más fino cerca del
    núcleo) y devuelve `samples` puntos a intervalos de tiempo iguales: la α se frena al
    acercarse, como en la realidad. Empieza en x = −extent y termina al salir de ese radio.
    """
    k = COULOMB * ALPHA_CHARGE * z / ALPHA_MASS      # aceleración = k / r² (c = 1)
    v0 = math.sqrt(2 * energy_mev / ALPHA_MASS)
    x, y = -extent, b
    vx, vy = v0, 0.0
    t_total = 2.6 * extent / v0                        # alcanza de sobra para salir
    dt_out = t_total / samples
    pts = [(x, y)]
    t = 0.0
    next_out = dt_out
    d = closest_approach(z, energy_mev)

    def acc(px: float, py: float) -> tuple[float, float]:
        r2 = px * px + py * py
        r = math.sqrt(r2)
        f = k / (r2 * r)
        return f * px, f * py

    ax, ay = acc(x, y)
    while len(pts) < samples * 3:
        r = math.hypot(x, y)
        v = math.hypot(vx, vy)
        dt = min(dt_out, 0.01 * max(r, d * 0.05) / v)
        if t + dt > next_out:
            dt = next_out - t
        x += vx * dt + 0.5 * ax * dt * dt
        y += vy * dt + 0.5 * ay * dt * dt
        nax, nay = acc(x, y)
        vx += 0.5 * (ax + nax) * dt
        vy += 0.5 * (ay + nay) * dt
        ax, ay = nax, nay
        t += dt
        if t >= next_out - 1e-12:
            pts.append((x, y))
            next_out += dt_out
            if x * vx + y * vy > 0 and x * x + y * y > (extent * 1.05) ** 2:
                break
    return pts


def thomson_trajectory(b: float, theta: float, side: int, extent: float, atom_radius: float,
                       samples: int = 140) -> list[tuple[float, float]]:
    """Camino de una α por un átomo de Thomson: casi derecho, gira θ de a poco mientras lo cruza."""
    half = math.sqrt(max(0.0, atom_radius ** 2 - b * b))
    x0, x1 = -half, half
    total = 2 * extent
    pts = []
    x, y, ang = -extent, b, 0.0
    step = total * 1.05 / samples
    for _ in range(samples + 1):
        pts.append((x, y))
        if x0 < x < x1 and x1 > x0:
            ang = side * theta * (x - x0) / (x1 - x0)
        elif x >= x1:
            ang = side * theta
        x += step * math.cos(ang)
        y += step * math.sin(ang)
    return pts


# ------------------------------------------------------------------ estadística
EDGES_DEG = [float(a) for a in range(0, 181, 5)]


class Tally:
    """Conteo de lo que llegó a la pantalla: histograma por ángulo y contadores. Sin Qt."""

    def __init__(self, edges_deg: list[float] | None = None) -> None:
        self.edges = list(edges_deg or EDGES_DEG)
        self.reset()

    def reset(self) -> None:
        self.counts = [0] * (len(self.edges) - 1)
        self.n = 0
        self.over10 = 0
        self.over90 = 0
        self.max_deg = 0.0

    def add(self, shot: Shot) -> None:
        a = shot.theta_deg
        lo, hi = self.edges[0], self.edges[-1]
        i = int((a - lo) / (hi - lo) * len(self.counts))
        self.counts[min(max(i, 0), len(self.counts) - 1)] += 1
        self.n += 1
        if a > 10:
            self.over10 += 1
        if a > 90:
            self.over90 += 1
        if a > self.max_deg:
            self.max_deg = a

    def one_in(self, hits: int) -> float | None:
        """«1 de cada N»: N = disparos / hits (None si todavía no hubo ninguno)."""
        return self.n / hits if hits else None
