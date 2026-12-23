"""Explicaciones simples de Radiactividad: una analogía por pestaña y la física aparte (Python puro).

Igual que `explain.py` en el laboratorio, la capa de arriba tiene que entenderla un chico de 10 años. Las
fórmulas van en `science`, que la ventana muestra en el desplegable «Ver la física».
Los textos usan HTML mínimo; las clases `alpha`, `beta` y `gamma` las colorea la interfaz.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import decay as dk
from . import explain
from . import repository as repo
from . import rutherford as ru

ALPHA = "<b class='alpha'>alfa (α)</b>"
BETA = "<b class='beta'>beta (β)</b>"
GAMMA = "<b class='gamma'>gamma (γ)</b>"


@dataclass(frozen=True, slots=True)
class RadioText:
    simple: str      # la analogía, siempre a la vista
    teaser: str      # qué hay adentro del desplegable
    science: str     # fórmulas y detalles


def _the(nuc: dk.Nuclide) -> str:
    """«el uranio-238», «la plata-110»."""
    return f"{explain.friendly(nuc.symbol)}-{nuc.a}"


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _scale(half_life: float) -> str:
    """Una comparación de todos los días, solo cuando el número solo no dice nada."""
    if half_life < 0.1:
        return " (¡menos que un parpadeo!)"
    years = half_life / dk.YEAR
    if years > 13.8e9:
        return " (¡más que la edad del universo!)"
    if 4e9 < years < 5.2e9:
        return " (¡como la edad de la Tierra!)"
    if years > 66e6:
        return " (¡más que el tiempo que pasó desde los dinosaurios!)"
    return ""


def decay(nuc: dk.Nuclide) -> RadioText:
    hl = dk.format_duration(nuc.half_life)
    simple = (f"Cada punto es un átomo. Son como <b>pochoclos en la olla</b>: sabés que van a ir explotando, pero "
              f"nunca cuál sigue. En {_the(nuc)}, cada <b>{hl}</b>{_scale(nuc.half_life)} cambia la mitad de los "
              "que quedan: de 100 quedan 50, después 25, después 12… Ese tiempo se llama <b>vida media</b>.")
    mode = nuc.main_mode()
    how = f" {nuc.pretty} decae sobre todo por {mode.long[:1].lower() + mode.long[1:]}." if mode else ""
    science = (f"<b>Ley del decaimiento:</b> N(t) = N₀ · (½)<sup>t/T½</sup> = N₀ · e<sup>−λt</sup>, con "
               f"λ = ln 2 / T½ = {dk.format_sci(nuc.lam, '1/s')}.{how}<br>"
               "<b>Actividad:</b> A = λ · N, en becquerel (1 Bq = 1 decaimiento por segundo). Con la misma cantidad "
               "de átomos, el de vida media más corta es el más activo.<br>"
               "<b>Azar:</b> cada átomo tiene siempre la misma probabilidad de decaer, sin importar su edad; la "
               "curva suave aparece recién al juntar muchísimos.")
    return RadioText(simple, "fórmula de la vida media y actividad", science)


def chain(ch: dk.Chain) -> RadioText:
    root = ch.root
    ends = ch.ends()
    middle = len(ch.members) - 1 - sum(1 for m in ends if m is not root)
    who = _cap(_the(root))
    stable = [m for m in ends if m.stable]
    floor = " o ".join(_the(m) for m in stable)
    if ends == [root]:
        simple = f"{who} se parte en pedazos en vez de bajar escalón por escalón: por eso acá no hay escalera."
    else:
        simple = (f"Es como <b>bajar una escalera</b>. {who} no está en paz por dentro: en cada escalón larga un "
                  "pedacito y se convierte en otro átomo. ")
        if middle == 1:
            simple += "En el camino pasa por <b>1 átomo distinto</b>"
        elif middle:
            simple += f"En el camino aparecen <b>{repo.format_number(middle, 0)} átomos distintos</b>"
        else:
            simple += "Esta escalera tiene <b>un solo escalón</b>"
        simple += (f", hasta llegar al piso: <b>{floor}</b>. Ahí se queda tranquilo y ya no cambia más." if floor else
                   ", y no se sabe bien cómo sigue: son átomos que casi nadie llegó a ver.")
    science = ("<b>α:</b> pierde 2 protones y 2 neutrones (Z − 2, A − 4). <b>β⁻:</b> un neutrón se vuelve protón "
               "(Z + 1, A igual). <b>β⁺ o captura electrónica:</b> un protón se vuelve neutrón (Z − 1, A igual).<br>"
               "<b>Ramas:</b> algunos núcleos pueden decaer de dos formas; el porcentaje dice cuántos van por cada "
               "lado. Las cantidades de toda la cadena se calculan con las ecuaciones de Bateman.<br>"
               "<b>Equilibrio secular:</b> si el primero dura muchísimo más que el resto, con el tiempo todos los "
               "de la cadena decaen al mismo ritmo.")
    return RadioText(simple, "qué cambia en cada paso y las ramas", science)


def shield() -> RadioText:
    w = repo.format_number(dk.RADIATION_WEIGHT["alpha"], 0)
    simple = (f"La {ALPHA} es una <b>pelota de bowling</b>: pega fuerte, pero la frena un papel. La {BETA} es una "
              f"<b>bolita</b>: atraviesa el papel y la frena una chapa de aluminio. La {GAMMA} es una <b>luz "
              "invisible</b> que atraviesa casi todo: ni el plomo grueso la frena del todo. Y cuanto más lejos "
              "estás, menos te llega, como el calor de una fogata. El <b>sievert</b> mide cuánto lastima al cuerpo "
              "lo que sí llega.")
    science = ("<b>α:</b> núcleos de helio; se frenan en unos centímetros de aire. <b>β:</b> electrones; los frenan "
               "unos milímetros de aluminio. <b>γ:</b> fotones de muy alta energía; cada «capa hemirreductora» deja "
               "pasar la mitad (≈ 1 cm de plomo, ≈ 6 cm de hormigón): I = I₀ · e<sup>−μx</sup>.<br>"
               "<b>Distancia:</b> ley de la inversa del cuadrado: al doble de distancia llega un cuarto.<br>"
               f"<b>Sievert:</b> dosis equivalente H = w<sub>R</sub> · D, con D en gray (J/kg) y w<sub>R</sub> = {w} "
               "para α y 1 para β y γ (ICRP 103).")
    return RadioText(simple, "qué es cada radiación, distancia y dosis", science)


def dating() -> RadioText:
    simple = ("Los átomos radiactivos son un <b>reloj de arena</b>: van cayendo siempre al mismo ritmo y nadie los "
              "puede apurar. Si sabés cuánta arena había al principio y mirás cuánta queda arriba, sabés <b>hace "
              "cuánto lo dieron vuelta</b>. Para huesos y madera se usa un reloj rápido (carbono-14); para rocas, "
              "uno lentísimo (uranio).")
    c14 = dk.format_duration(dk.C14_HALF_LIFE)
    u238 = dk.format_duration(dk.U238_HALF_LIFE)
    science = (f"<b>Carbono-14:</b> decae por β⁻ a N-14 con vida media de {c14}. Edad = −ln(fracción que queda) / λ. "
               "La fracción es respecto de un ser vivo; en la práctica se corrige con anillos de árboles, porque el "
               "C-14 del aire fue cambiando.<br>"
               f"<b>Uranio–plomo:</b> el U-238 llega a Pb-206 en 14 pasos, con vida media de {u238}. "
               "Edad = ln(1 + Pb/U) / λ. Supone que el cristal nació sin plomo y que no perdió ni ganó nada.")
    return RadioText(simple, "las cuentas de la edad", science)


def rutherford_note(model: str, z: int, energy: float, mass: float, name: str) -> tuple[str, str]:
    """Nota de «Conteos por ángulo»: (lo que pasa, en palabras; los números, para «Ver la física»)."""
    d = ru.closest_approach(z, energy)
    touch = ru.nuclear_radius(mass) + ru.nuclear_radius(4)
    speed = repo.format_number(energy, 1)
    if model == ru.THOMSON:
        simple = ("Si el átomo fuera un <b>budín blando</b>, las pelotitas lo cruzarían casi derecho y "
                  "ninguna volvería. Eso esperaban ver.")
        science = (f"Thomson: con α de {speed} MeV contra {name}, el desvío típico es de "
                   f"{repo.format_number(math.degrees(ru.thomson_rms(z, energy)), 1)}° y la chance de pasar "
                   "los 90° es prácticamente cero.")
    elif d < touch:
        simple = ("Van tan rápido que algunas llegan a <b>chocar contra el núcleo</b>. Ahí las cuentas de "
                  "Rutherford ya no alcanzan: así se supo qué tamaño tiene.")
        science = (f"A {speed} MeV la α llega a {repo.format_number(d, 1)} fm, menos que la suma de los radios "
                   f"({repo.format_number(touch, 1)} fm): actúa la fuerza nuclear. 1 fm = 10⁻¹⁵ m.")
    else:
        simple = ("Acá apuntamos <b>cerca del núcleo</b> para que veas más rebotes. En la lámina de oro de "
                  f"verdad volvía apenas 1 de cada {repo.format_number(ru.REAL_GOLD_RATIO, 0)}.")
        science = (f"Haz hasta {repo.format_number(ru.B_MAX, 0)} fm del núcleo; con {speed} MeV, la α que va de "
                   f"frente frena a {repo.format_number(d, 1)} fm. 1 fm = 10⁻¹⁵ m.")
    return simple, science


def rutherford() -> RadioText:
    simple = ("Imaginate que tirás <b>pelotitas de ping-pong contra una pared de papel</b>: esperás que pasen todas. "
              "Casi todas pasan, pero cada tanto ¡una te vuelve a la cara! Entonces el papel tiene escondido algo "
              "chiquito y durísimo. Así se descubrió que el átomo es casi todo vacío, con un <b>núcleo</b> diminuto "
              "en el medio.")
    science = ("<b>Por qué rebota:</b> la α y el núcleo tienen carga positiva y se repelen (fuerza de Coulomb). "
               "Cuanto más de frente llega, más se desvía: tan(θ/2) = d / 2b, con d la distancia mínima en un "
               "choque frontal y b cuánto le erra al centro.<br>"
               "<b>Cuántas:</b> las que salen con ángulo θ son proporcionales a (Z / E)² / sen⁴(θ/2): más rebotes "
               "con núcleos de más carga y partículas más lentas.")
    return RadioText(simple, "por qué rebota y cuántas", science)
