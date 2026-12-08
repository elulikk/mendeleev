"""Pergamino del elemento: se despliega al hacer clic en una casilla.

Pensado para cualquier persona, no solo para químicos: arriba un dibujo (sello de
alquimista con el átomo de Bohr), después la historia y los datos más comunes, cada
uno con su ícono, su color y una frase que lo pone en contexto («se hunde en el agua»).

Rendimiento: los widgets se crean una sola vez y al cambiar de elemento solo se
actualizan los textos; el papel se cachea por tamaño y la animación solo cambia el
alto del widget (los hijos quedan recortados, no se vuelven a disponer).
"""
from __future__ import annotations

import datetime
import math
import re

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient,
)
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout,
    QWidget,
)

from ..core import repository as repo
from ..core.schema import CATEGORIES
from . import settings as st
from . import theme as th

# --- colores fijos del pergamino (es papel siempre, aunque la app esté en tema oscuro)
PAPER = "#eee2c6"
INK = "#2e2117"
INK_MUTED = "#6b5540"
INK_FAINT = "#98805f"
SEAL = "#8c2f23"          # lacre
WOOD_DARK = "#4a2e1a"
WOOD_LIGHT = "#9a6a3e"
SERIF = ["Palatino Linotype", "Book Antiqua", "Constantia", "Georgia", "serif"]
DISPLAY = ["Monotype Corsiva", "Palatino Linotype", "Book Antiqua", "serif"]
SYMBOLS = ["Segoe UI Symbol", "Segoe UI", "sans-serif"]
VS15 = "︎"           # fuerza el glifo monocromo (no el emoji a color)

ROD = 24       # alto de cada vara dibujada (si faltan las imágenes)
# proporciones medidas en la imagen del pergamino (relativas al ancho de la vara, perillas incluidas)
PAPER_INSET = 0.099   # margen del papel a cada lado de la vara
PAPER_W = 0.806       # ancho del papel
TOP_H = 0.192         # alto de la imagen de la vara de arriba (con el doblez del papel)
TOP_WOOD = 0.125      # hasta dónde llega la madera de arriba
BOT_H = 0.139         # alto de la imagen de la vara de abajo
BOT_PAPER = 0.027     # papel que asoma arriba de la vara de abajo
SHADOW = 10    # margen para la sombra
WIDTH = 560    # ancho de la vara: el papel ocupa ~81 % (ver PAPER_W)
MIN_WIDTH = 352   # en pantallas chicas el pergamino se angosta hasta acá para no tapar columnas

# Asociaciones de la alquimia: símbolo, y la frase para contarlo.
ALCHEMY: dict[str, tuple[str, str]] = {
    "Au": ("☉", "Los alquimistas lo asociaban con el Sol y lo dibujaban ☉: era el metal perfecto, la meta de la piedra filosofal."),
    "Ag": ("☽", "Los alquimistas lo asociaban con la Luna y lo dibujaban ☽."),
    "Fe": ("♂", "Los alquimistas lo asociaban con Marte, dios de la guerra, y lo dibujaban ♂: el metal de las espadas."),
    "Cu": ("♀", "Los alquimistas lo asociaban con Venus y lo dibujaban ♀ (por los espejos de cobre de la diosa)."),
    "Hg": ("☿", "Para los alquimistas era uno de los tres principios de la materia, junto al azufre y la sal; lo dibujaban ☿."),
    "Sn": ("♃", "Los alquimistas lo asociaban con Júpiter y lo dibujaban ♃."),
    "Pb": ("♄", "Los alquimistas lo asociaban con Saturno, lento y pesado, y lo dibujaban ♄. Soñaban con convertirlo en oro."),
    "S": ("🜍", "Para los alquimistas era el principio del fuego y de lo que arde; lo dibujaban 🜍."),
    "As": ("🜺", "Los alquimistas lo dibujaban 🜺; fue durante siglos el veneno favorito de las intrigas palaciegas."),
    "Sb": ("♁", "Los alquimistas lo llamaban «lobo de los metales» porque se «comía» las impurezas del oro."),
    "P": ("🜍", "Lo descubrió el alquimista Hennig Brand en 1669 buscando la piedra filosofal… destilando orina."),
    "C": ("🜃", "Los alquimistas lo conocían como carbón y diamante, sin saber que eran lo mismo."),
}

CATEGORY_BLURB = {
    "alkali": "Metales blandos que reaccionan con violencia al tocar el agua.",
    "alkaline_earth": "Metales livianos y reactivos; están en huesos, rocas y minerales.",
    "transition": "Metales duros y brillantes: herramientas, estructuras, cables y monedas.",
    "post_transition": "Metales blandos y fáciles de fundir, muy usados en aleaciones.",
    "lanthanide": "Tierras raras: imanes potentes, pantallas y láseres.",
    "actinide": "Pesados y radiactivos; casi todos los fabrica el ser humano.",
    "metalloid": "Mitad metal, mitad no metal: la base de los semiconductores.",
    "nonmetal": "Esenciales para la vida: forman el aire, el agua y la materia orgánica.",
    "halogen": "Muy reactivos: con los metales forman sales, como la sal de mesa.",
    "noble_gas": "Gases «nobles» que casi no reaccionan; brillan en los carteles de neón.",
    "unknown": "Superpesados: existieron apenas instantes en un laboratorio.",
}

PHASE_LOOK = {  # glifo alquímico del estado, color (sin amarillo), nombre
    "Sólido": ("🜃", "#6f7d8c", "Sólido"),
    "Líquido": ("🜄", "#2f6fb0", "Líquido"),
    "Gas": ("🜁", "#b65a2a", "Gas"),
}


def _font(families, px: float, weight=QFont.Normal, italic: bool = False) -> QFont:
    f = QFont()
    f.setFamilies(list(families))
    f.setPixelSize(max(6, round(px)))
    f.setWeight(weight)
    f.setItalic(italic)
    return f


def _num(v: float, d: int = 1) -> str:
    return repo.format_number(v, d)


def shells(e: dict) -> list[int]:
    """Electrones por capa (n = 1, 2, …) a partir de la configuración completa."""
    out: dict[int, int] = {}
    for n, _l, k in re.findall(r"(\d)([spdfg])(\d+)", e.get("electron_config_full") or ""):
        out[int(n)] = out.get(int(n), 0) + int(k)
    if not out:
        return [e["z"]] if e["z"] <= 2 else []
    return [out.get(i, 0) for i in range(1, max(out) + 1)]


# ------------------------------------------------------------------ textos
def story(e: dict) -> str:
    year = (e.get("discovery_year") or "").strip()
    who = (e.get("discoverers") or "").strip()
    where = (e.get("discovery_location") or "").strip()
    parts = []
    if year.lower().startswith("antig") or who.lower().startswith("conocido"):
        parts.append("Se conoce desde la Antigüedad: la gente ya lo usaba miles de años antes de que existiera la química.")
    elif who or year:
        plural = " y " in who or "," in who
        s = ("Lo descubrieron " if plural else "Lo descubrió ") + (who or "alguien cuyo nombre no quedó registrado")
        if year:
            s += f" en {year}"
        if where:
            s += f" ({where})"
        parts.append(s + ".")
    if e.get("name_origin"):
        parts.append(e["name_origin"].strip())
    if e.get("radioactive") and e.get("abundance_crust") is None and e["z"] > 92:
        parts.append("No existe en la naturaleza: se fabrica en reactores y aceleradores, de a pocos átomos.")
    return " ".join(parts) or "Su historia todavía está por escribirse."


def curiosities(e: dict) -> list[str]:
    out: list[str] = []
    alch = ALCHEMY.get(e["symbol"])
    if alch:
        out.append(alch[1])
    mp, phase = e.get("melting_point"), e.get("phase")
    if phase == "Líquido":
        out.append("Es uno de los dos únicos elementos líquidos a temperatura ambiente (el otro es "
                   + ("el bromo" if e["symbol"] == "Hg" else "el mercurio") + ").")
    elif isinstance(mp, (int, float)) and 20 <= mp <= 37:
        out.append("Se derrite en la palma de la mano: funde a menos que la temperatura del cuerpo.")
    dens = [x.get("density") for x in repo.load() if isinstance(x.get("density"), (int, float))]
    d = e.get("density")
    if isinstance(d, (int, float)) and dens:
        if d == max(dens):
            out.append("Es el elemento más denso que se conoce: un litro pesaría más de 22 kilos.")
        elif d == min(dens):
            out.append("Es el elemento más liviano: por eso tiende a escaparse de la atmósfera.")
    if e.get("magnetic_type") == "Ferromagnético":
        out.append("Es uno de los poquísimos elementos que un imán atrae con fuerza.")
    if isinstance(e.get("superconducting_point"), (int, float)):
        out.append(f"Enfriado a {_num(e['superconducting_point'], 2)} K se vuelve superconductor: conduce la "
                   "electricidad sin ninguna pérdida.")
    if e.get("category") == "noble_gas" and len(out) < 2:
        out.append("Casi no se combina con nada: por eso los llamaron «nobles», como a la gente que no se mezclaba.")
    return out[:3]


def facts(e: dict) -> list[tuple[str, str, str, str, str]]:
    """(glifo, color, etiqueta, valor, frase) de los datos más comunes, en orden de interés."""
    out = []
    phase = e.get("phase")
    if phase in PHASE_LOOK:
        g, c, name = PHASE_LOOK[phase]
        hint = {"Sólido": "Así se encuentra a 25 °C", "Líquido": "Fluye como el agua a 25 °C",
                "Gas": "Invisible y volátil a 25 °C"}[phase]
        out.append((g, c, "Estado", name, hint))

    w = e.get("atomic_weight")
    if isinstance(w, (int, float)):
        out.append(("⚖", "#6b4f8a", "Masa atómica", repo.format_value("atomic_weight", w),
                    "Su átomo pesa como " + (f"{_num(w / 1.008, 0)} de hidrógeno" if e["z"] > 1 else "el más liviano de todos")))

    d = e.get("density")
    if isinstance(d, (int, float)):
        if phase == "Gas":
            k = d / 0.001225
            hint = (f"{_num(k, 1)} veces más pesado que el aire" if k >= 1.05 else
                    f"{_num(1 / k, 1)} veces más liviano que el aire" if k <= 0.95 else "Pesa casi lo mismo que el aire")
        elif d < 1:
            hint = "Flota en el agua"
        else:
            hint = f"Se hunde: pesa {_num(d, 1)} veces lo que el agua"
        out.append(("⚓", "#3f5f78", "Densidad", repo.format_value("density", d), hint))

    mp = e.get("melting_point")
    if isinstance(mp, (int, float)):
        label = {"Gas": "Se congela a", "Líquido": "Se congela a"}.get(phase, "Se derrite a")
        out.append(("🜂", "#b5452b", label, repo.format_value("melting_point", mp), _heat_hint(mp)))
    bp = e.get("boiling_point")
    if isinstance(bp, (int, float)):
        label = "Se vuelve líquido a" if phase == "Gas" else "Hierve a"
        out.append(("♨", "#a2552c", label, repo.format_value("boiling_point", bp), _heat_hint(bp)))

    if e.get("color"):
        out.append(("◈", "#7c5c3c", "Color", e["color"], "Cómo se ve una muestra pura"))

    et = e.get("electrical_type")
    if et:
        hint = {"Conductor": "Conduce la electricidad", "Aislante": "No deja pasar la corriente",
                "Semiconductor": "La base de los chips y los paneles solares"}.get(et, "")
        out.append(("⚡", "#2f6f8f", "Electricidad", et, hint))

    mt = e.get("magnetic_type")
    if mt:
        hint = {"Ferromagnético": "Un imán lo atrae con fuerza", "Paramagnético": "Un imán lo atrae apenas",
                "Diamagnético": "Un imán lo repele un poquito",
                "Antiferromagnético": "Sus imanes internos se cancelan"}.get(mt, "")
        out.append(("∩", "#8c2f23", "Magnetismo", mt, hint))

    if e.get("radioactive"):
        hl = e.get("half_life") or ""
        out.append(("☢", "#a8322a", "Radiactividad", "Radiactivo",
                    f"La mitad se desintegra en {hl}" if hl and hl != "Estable" else "Emite radiación: peligroso"))
    else:
        out.append(("☢", "#4f7a4a", "Radiactividad", "Estable", "No emite radiación"))

    ab = e.get("abundance_crust")
    if isinstance(ab, (int, float)):
        pct = ab / 1e4
        if pct >= 1:
            val, hint = f"{_num(pct, 1)} %", "Muy común en las rocas de la Tierra"
        elif ab >= 100:
            val, hint = repo.format_value("abundance_crust", ab), "Común en la corteza terrestre"
        elif ab >= 1:
            val, hint = repo.format_value("abundance_crust", ab), "Escaso en la corteza terrestre"
        else:
            val, hint = repo.format_value("abundance_crust", ab), "Muy raro: hay poquísimo"
        out.append(("♁", "#4f7a4a", "En la corteza", val, hint))
    elif e.get("radioactive"):
        out.append(("♁", "#4f7a4a", "En la corteza", "No hay", "Solo existe hecho en laboratorio"))

    year = (e.get("discovery_year") or "").strip()
    if year:
        if year.isdigit():
            ago = datetime.date.today().year - int(year)
            out.append(("✒", "#6b5540", "Descubierto", year, f"Hace {_num(ago, 0)} años"))
        else:
            out.append(("✒", "#6b5540", "Descubierto", year, "Lo conocían los antiguos"))
    return out


def _heat_hint(c: float) -> str:
    if c < -200:
        return "Casi en el cero absoluto"
    if c < -40:
        return "Muchísimo más frío que un freezer"
    if c < 0:
        return "Bajo cero"
    if c < 20:
        return "Más fresco que un día templado"
    if c <= 37:
        return "Con el calor de la mano alcanza"
    if c < 100:
        return "Menos que el agua hirviendo"
    if c < 300:
        return "Como un horno de cocina"
    if c < 1000:
        return "Al rojo vivo"
    if c < 1600:
        return "Más caliente que la lava de un volcán"
    if c < 3000:
        return "Solo en hornos industriales"
    return "De los que más calor aguantan"


# ------------------------------------------------------------------ piezas pintadas
class AtomSeal(QWidget):
    """Sello de alquimista: anillos de tinta con marcas y el átomo de Bohr adentro.
    Al cambiar de elemento los electrones giran hasta su lugar (una vez, no en loop)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(136, 136)
        self._e: dict | None = None
        self._shells: list[int] = []
        self._spin = 1.0
        self._anim = QVariantAnimation(self, duration=750, easingCurve=QEasingCurve.OutCubic,
                                       startValue=0.0, endValue=1.0)
        self._anim.valueChanged.connect(self._on_spin)

    def _on_spin(self, v) -> None:
        self._spin = float(v)
        self.update()

    def set_element(self, e: dict, animate: bool = True) -> None:
        self._e = e
        self._shells = shells(e)
        if animate:
            self._anim.stop()
            self._anim.start()
        else:
            self._spin = 1.0
        self.update()

    def paintEvent(self, ev) -> None:
        e = self._e
        if not e:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        R = self.width() / 2 - 3
        cat = th.manager().category_color(e.get("category"))
        ink = QColor(INK)

        # anillos y marcas de astrolabio
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(ink, 1.6))
        p.drawEllipse(c, R, R)
        p.setPen(QPen(ink, 0.8))
        p.drawEllipse(c, R - 5, R - 5)
        for i in range(72):
            a = math.tau * i / 72
            l = 4.5 if i % 6 == 0 else 2.2
            p.drawLine(QPointF(c.x() + math.cos(a) * (R - 5), c.y() + math.sin(a) * (R - 5)),
                       QPointF(c.x() + math.cos(a) * (R - 5 - l), c.y() + math.sin(a) * (R - 5 - l)))

        # capas de electrones
        sh = self._shells
        inner, outer = 17.0, R - 14
        n = max(1, len(sh))
        step = (outer - inner) / n
        spin = (1 - self._spin) * 2.2
        dot = QColor(cat).darker(150)
        faint = QColor(INK)
        faint.setAlphaF(0.35)
        for i, k in enumerate(sh):
            r = inner + step * (i + 1)
            p.setPen(QPen(faint, 0.8, Qt.DashLine if i % 2 else Qt.SolidLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r, r)
            if not k:
                continue
            p.setPen(QPen(QColor(PAPER), 1.0))
            p.setBrush(dot)
            d = 2.4 if k > 18 else 3.0
            off = i * 0.7 + spin * (1 if i % 2 else -1) * (1 + i * 0.25)
            for j in range(k):
                a = off + math.tau * j / k - math.pi / 2
                p.drawEllipse(QPointF(c.x() + math.cos(a) * r, c.y() + math.sin(a) * r), d, d)

        # núcleo con el símbolo
        g = QRadialGradient(c.x() - 4, c.y() - 5, inner * 1.6)
        g.setColorAt(0, cat.lighter(125))
        g.setColorAt(1, cat.darker(150))
        p.setPen(QPen(ink, 1.2))
        p.setBrush(g)
        p.drawEllipse(c, inner, inner)
        p.setPen(QColor("#fbf5e6"))
        p.setFont(_font(SERIF, 17 if len(e["symbol"]) < 3 else 13, QFont.Bold))
        p.drawText(QRectF(c.x() - inner, c.y() - inner, 2 * inner, 2 * inner), Qt.AlignCenter, e["symbol"])
        p.end()


class Badge(QWidget):
    """Círculo de color con un glifo monocromo blanco (estilo sello)."""

    def __init__(self, parent=None, size: int = 34) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._glyph = ""
        self._color = QColor(INK)

    def set(self, glyph: str, color: str) -> None:
        self._glyph, self._color = glyph, QColor(color)
        self.update()

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, self._color.lighter(118))
        g.setColorAt(1, self._color.darker(125))
        p.setPen(QPen(self._color.darker(160), 1.2))
        p.setBrush(g)
        p.drawEllipse(r)
        p.setPen(QColor("#fbf5e6"))
        p.setFont(_font(SYMBOLS, self.height() * 0.5))
        p.drawText(r, Qt.AlignCenter, self._glyph + VS15)
        p.end()


class FactTile(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ScrollFact")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 7, 8, 7)
        lay.setSpacing(9)
        self.badge = Badge()
        lay.addWidget(self.badge, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.label = QLabel()
        self.label.setObjectName("ScrollFactLabel")
        self.value = QLabel()
        self.value.setObjectName("ScrollFactValue")
        self.value.setWordWrap(True)
        self.hint = QLabel()
        self.hint.setObjectName("ScrollFactHint")
        self.hint.setWordWrap(True)
        for w in (self.label, self.value, self.hint):
            col.addWidget(w)
        lay.addLayout(col, 1)

    def set(self, glyph, color, label, value, hint) -> None:
        self.badge.set(glyph, color)
        self.label.setText(label.upper())
        self.value.setText(value)
        self.value.setStyleSheet(f"color: {QColor(color).darker(135).name()};")
        self.hint.setText(hint)
        self.hint.setVisible(bool(hint))


class Ornament(QWidget):
    """Filete de tinta con un rombo al medio (separador de secciones)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(14)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, y = self.width(), self.height() / 2
        col = QColor(INK_MUTED)
        g = QLinearGradient(0, 0, w, 0)
        c0 = QColor(col)
        c0.setAlpha(0)
        g.setColorAt(0, c0)
        g.setColorAt(0.5, col)
        g.setColorAt(1, c0)
        p.setPen(QPen(QBrush(g), 1))
        p.drawLine(QPointF(8, y), QPointF(w / 2 - 10, y))
        p.drawLine(QPointF(w / 2 + 10, y), QPointF(w - 8, y))
        p.setPen(QPen(col, 1))
        p.setBrush(QColor(SEAL))
        path = QPainterPath()
        path.moveTo(w / 2, y - 4.5)
        path.lineTo(w / 2 + 6, y)
        path.lineTo(w / 2, y + 4.5)
        path.lineTo(w / 2 - 6, y)
        path.closeSubpath()
        p.drawPath(path)
        p.end()


class SealButton(QToolButton):
    """Botón de cerrar: sello de lacre con una ✕ clara encima, que se agranda al pasar el mouse."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_Hover, True)
        self._hover = False

    def enterEvent(self, ev) -> None:
        self._hover = True
        self.update()
        super().enterEvent(ev)

    def leaveEvent(self, ev) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(ev)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        W, H = self.width(), self.height()
        k = 1.0 if self._hover else 0.86
        d = min(W, H) * k
        r = QRectF((W - d) / 2, (H - d) / 2, d, d)
        seal = th.asset("lacre.png")
        if seal.isNull():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(SEAL))
            p.drawEllipse(r)
        else:
            p.drawPixmap(r, seal, QRectF(seal.rect()))
        # ✕ en tinta clara con sombra, para que se entienda que cierra
        c = r.center()
        a = d * 0.2
        for col, off, wpen in ((QColor(30, 10, 5, 170), 1.2, 3.6), (QColor("#f6ecd8"), 0.0, 2.6)):
            p.setPen(QPen(col, wpen * (1.1 if self._hover else 1.0), Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(c.x() - a + off, c.y() - a + off), QPointF(c.x() + a + off, c.y() + a + off))
            p.drawLine(QPointF(c.x() + a + off, c.y() - a + off), QPointF(c.x() - a + off, c.y() + a + off))
        p.end()


class Rod(QWidget):
    """Vara de madera torneada con perillas en las puntas."""

    def __init__(self, parent=None, image: str = "vara_arriba.png", fade_from: float = 0.0) -> None:
        super().__init__(parent)
        self._image = image
        # la imagen de arriba trae una franja de papel que termina en un corte recto: desde esta
        # fracción del alto se desvanece para fundirse con el papel de abajo (0 = sin fundido)
        self._fade_from = fade_from
        self._cache: tuple[QSize, QPixmap] | None = None
        self.opacity = 1.0    # baja mientras se ve el pergamino enrollado (apertura y cierre)

    def _faded(self, pm: QPixmap) -> QPixmap:
        """La imagen escalada al tamaño de la vara, con el borde de abajo fundido; cacheada."""
        size = self.size()
        if self._cache and self._cache[0] == size:
            return self._cache[1]
        dpr = self.devicePixelRatioF()
        out = QPixmap(round(size.width() * dpr), round(size.height() * dpr))
        out.setDevicePixelRatio(dpr)
        out.fill(Qt.transparent)
        W, H = size.width(), size.height()
        q = QPainter(out)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.drawPixmap(QRectF(0, 0, W, H), pm, QRectF(pm.rect()))
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        g = QLinearGradient(0, H * self._fade_from, 0, H)
        g.setColorAt(0, QColor(0, 0, 0, 255))
        g.setColorAt(0.55, QColor(0, 0, 0, 150))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        q.fillRect(QRectF(0, H * self._fade_from, W, H * (1 - self._fade_from) + 1), g)
        q.end()
        self._cache = (QSize(size), out)
        return out

    def paintEvent(self, ev) -> None:
        if self.opacity <= 0.01:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self.opacity)
        W, H = self.width(), self.height()
        pm = th.asset(self._image)
        if not pm.isNull():   # la vara pintada (imagen del tema)
            if self._fade_from > 0:
                p.drawPixmap(0, 0, self._faded(pm))
            else:
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                p.drawPixmap(QRectF(0, 0, W, H), pm, QRectF(pm.rect()))
            p.end()
            return
        knob = H * 0.9
        body = QRectF(knob * 0.6, H * 0.2, W - knob * 1.2, H * 0.6)
        g = QLinearGradient(0, body.top(), 0, body.bottom())
        g.setColorAt(0, QColor(WOOD_DARK))
        g.setColorAt(0.35, QColor(WOOD_LIGHT))
        g.setColorAt(0.55, QColor("#7a5130"))
        g.setColorAt(1, QColor("#2f1d10"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(body, body.height() / 2, body.height() / 2)
        for x in (knob / 2 + 1, W - knob / 2 - 1):
            kg = QRadialGradient(x - knob * 0.15, H / 2 - knob * 0.15, knob * 0.6)
            kg.setColorAt(0, QColor("#b07a45"))
            kg.setColorAt(1, QColor("#3a2414"))
            p.setBrush(kg)
            p.drawEllipse(QPointF(x, H / 2), knob / 2, knob / 2 * 0.92)
        p.end()


class Rolled(QWidget):
    """El pergamino enrollado con cordeles: se ve al abrir y al cerrar, y se funde con las varas."""

    FADE = 0.45    # fracción del recorrido de la animación en la que se desvanece

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.opacity = 0.0

    def available(self) -> bool:
        return not th.asset("enrollado.png").isNull()

    def paintEvent(self, ev) -> None:
        pm = th.asset("enrollado.png")
        if self.opacity <= 0.01 or pm.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self.opacity)
        W, H = self.width(), self.height()
        k = min(W / pm.width(), H / pm.height())
        w, h = pm.width() * k, pm.height() * k
        p.drawPixmap(QRectF((W - w) / 2, (H - h) / 2, w, h), pm, QRectF(pm.rect()))
        p.end()


SCROLL_QSS = f"""
QWidget#ScrollContent {{ background: transparent; }}
QWidget#ScrollContent QLabel {{ color: {INK}; background: transparent; font-family: "Palatino Linotype", "Book Antiqua", serif; }}
QWidget#ScrollContent QLabel#ScrollName {{ font-family: "Monotype Corsiva", "Palatino Linotype", serif; font-size: 30pt; color: {INK}; }}
QWidget#ScrollContent QLabel#ScrollSub {{ color: {INK_MUTED}; font-size: 10pt; }}
QWidget#ScrollContent QLabel#ScrollBlurb {{ color: {INK_MUTED}; font-style: italic; font-size: 10pt; }}
QWidget#ScrollContent QLabel#ScrollSection {{ font-family: "Monotype Corsiva", "Palatino Linotype", serif; font-size: 17pt; color: {SEAL}; }}
QWidget#ScrollContent QLabel#ScrollStory {{ font-size: 10.5pt; }}
QWidget#ScrollContent QLabel#ScrollCurio {{ font-size: 10pt; color: #3d2c1e; background: rgba(140, 47, 35, 0.07);
    border-left: 3px solid {SEAL}; padding: 5px 8px; }}
QFrame#ScrollFact {{ background: rgba(255, 250, 238, 0.45); border: 1px solid rgba(110, 85, 60, 0.28); border-radius: 9px; }}
QWidget#ScrollContent QLabel#ScrollFactLabel {{ color: {INK_FAINT}; font-size: 8.5pt; letter-spacing: 1px; font-weight: 600; }}
QWidget#ScrollContent QLabel#ScrollFactValue {{ font-size: 11.5pt; font-weight: 700; }}
QWidget#ScrollContent QLabel#ScrollFactHint {{ color: {INK_MUTED}; font-size: 9pt; font-style: italic; }}
QWidget#ScrollContent QLabel#ScrollFoot {{ color: {INK_FAINT}; font-size: 9pt; font-style: italic; }}
QPushButton#ScrollBtn, QPushButton#ScrollBtnSeal {{ font-family: "Palatino Linotype", serif; font-size: 10pt;
    padding: 5px 14px; border-radius: 8px; color: {INK}; background: rgba(255, 250, 238, 0.55);
    border: 1px solid rgba(110, 85, 60, 0.45); }}
QPushButton#ScrollBtn:hover {{ border-color: {SEAL}; }}
QPushButton#ScrollBtnSeal {{ background: {SEAL}; color: #f6ecd8; border-color: #5e1d15; font-weight: 700; }}
QPushButton#ScrollBtnSeal:hover {{ background: #a33a2c; }}
QToolButton#ScrollClose {{ background: transparent; border: none; color: {INK_MUTED}; font-size: 13pt; padding: 0; }}
QToolButton#ScrollClose:hover {{ color: {SEAL}; }}
QScrollArea#ScrollArea, QScrollArea#ScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollArea#ScrollArea QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollArea#ScrollArea QScrollBar::handle:vertical {{ background: rgba(90, 62, 36, 0.35); border-radius: 3px; min-height: 30px; }}
QScrollArea#ScrollArea QScrollBar::add-line, QScrollArea#ScrollArea QScrollBar::sub-line {{ height: 0; }}
"""


class ScrollContent(QWidget):
    def __init__(self, owner: "ElementScroll") -> None:
        super().__init__()
        self.setObjectName("ScrollContent")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 14, 24, 12)
        lay.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.seal = AtomSeal()
        head.addWidget(self.seal, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.name = QLabel()
        self.name.setObjectName("ScrollName")
        self.name.setMinimumWidth(1)   # el ancho lo maneja _fit_name achicando la letra
        self.sub = QLabel()
        self.sub.setObjectName("ScrollSub")
        self.sub.setTextFormat(Qt.RichText)
        self.sub.setWordWrap(True)
        self.blurb = QLabel()
        self.blurb.setObjectName("ScrollBlurb")
        self.blurb.setWordWrap(True)
        col.addStretch(1)
        for w in (self.name, self.sub, self.blurb):
            col.addWidget(w)
        col.addStretch(1)
        head.addLayout(col, 1)
        lay.addLayout(head)

        lay.addWidget(Ornament())
        lay.addWidget(self._section("Historia"))
        self.story = QLabel()
        self.story.setObjectName("ScrollStory")
        self.story.setWordWrap(True)
        self.story.setAlignment(Qt.AlignJustify | Qt.AlignTop)
        lay.addWidget(self.story)
        self.curios = [QLabel() for _ in range(3)]
        for c in self.curios:
            c.setObjectName("ScrollCurio")
            c.setWordWrap(True)
            lay.addWidget(c)

        lay.addWidget(Ornament())
        lay.addWidget(self._section("Lo esencial"))
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(8)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.tiles = [FactTile() for _ in range(12)]
        self._cols = 2
        self._n_facts = 0
        self._name_pt = 30.0
        lay.addLayout(self.grid)

        lay.addSpacing(4)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.btn3d = QPushButton("Ver en 3D")
        self.btn3d.setObjectName("ScrollBtnSeal")
        self.btn3d.setToolTip("Muestra 3D del elemento (también con doble clic o F3)")
        self.btn_card = QPushButton("Ficha completa")
        self.btn_card.setObjectName("ScrollBtn")
        self.btn_card.setToolTip("Abre el panel lateral con todas las propiedades (Ctrl+I)")
        for b in (self.btn3d, self.btn_card):
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)
            foot.addWidget(b)
        foot.addStretch(1)
        hint = QLabel("← → para recorrer · Esc cierra")
        hint.setObjectName("ScrollFoot")
        foot.addWidget(hint)
        self.foot_hint = hint
        lay.addLayout(foot)
        self.btn3d.clicked.connect(lambda: owner.open3d.emit(owner.z()))
        self.btn_card.clicked.connect(owner.fullCard.emit)

    @staticmethod
    def _section(text: str) -> QLabel:
        lab = QLabel(text)
        lab.setObjectName("ScrollSection")
        return lab

    def set_element(self, e: dict, animate: bool) -> None:
        self.seal.set_element(e, animate)
        self.name.setText(e["name"])
        cat_key = e.get("category") or "unknown"
        cat = th.manager().category_color(cat_key).darker(135).name()
        alch = ALCHEMY.get(e["symbol"])
        glyph = f" &nbsp;<span style='font-family:\"Segoe UI Symbol\"; color:{SEAL}'>{alch[0]}{VS15}</span>" if alch else ""
        en = f" · <i>{e['name_en']}</i>" if e.get("name_en") else ""
        self.sub.setText(f"N.º {e['z']} · <b>{e['symbol']}</b>{en}{glyph}<br>"
                         f"<span style='color:{cat}; font-weight:700'>● {CATEGORIES.get(cat_key, '—')}</span>")
        self.blurb.setText(CATEGORY_BLURB.get(cat_key, ""))
        self.story.setText(story(e))
        cur = curiosities(e)
        for i, lab in enumerate(self.curios):
            if i < len(cur):
                lab.setText(("✦ ¿Sabías que…? " if i == 0 else "✦ ") + cur[i])
                lab.show()
            else:
                lab.hide()
        data = facts(e)
        for i, tile in enumerate(self.tiles):
            if i < len(data):
                tile.set(*data[i])
        self._n_facts = len(data)
        self._fill_grid()

    def fit(self, inner_w: int) -> None:
        """Acomoda el contenido al ancho útil del papel: nombre que entre y, si hace falta,
        la versión angosta (fichas de a una)."""
        self.set_narrow(False)
        self._fit_name(inner_w)
        self.layout().activate()
        if self.minimumSizeHint().width() > inner_w - 10:   # 10: la barra de desplazamiento
            self.set_narrow(True)
            self._fit_name(inner_w)

    def _fit_name(self, inner_w: int) -> None:
        """Achica la letra del nombre (de 30 a 14 pt, por la escala de texto) si no entra al lado del sello."""
        m = self.layout().contentsMargins()
        avail = inner_w - 10 - m.left() - m.right() - self.seal.width() - 14 - 4
        f = QFont(self.name.font())
        k = th.text_scale()
        pt = round(30.0 * k)
        while pt > 14 * k:
            f.setPointSizeF(pt)
            if QFontMetrics(f).horizontalAdvance(self.name.text()) <= avail:
                break
            pt -= 1
        if pt != self._name_pt:
            self._name_pt = pt
            self.name.setStyleSheet(f"font-size: {pt:g}pt;")

    def set_narrow(self, narrow: bool) -> None:
        """Papel angosto: fichas en una columna, sello más chico y sin la ayuda del pie."""
        cols = 1 if narrow else 2
        self.seal.setFixedSize(*((108, 108) if narrow else (136, 136)))
        self.foot_hint.setVisible(not narrow)
        # angosto: el contenido arranca debajo del lacre ✕ para que el nombre no quede tapado
        side, top = (14, 36) if narrow else (24, 14)
        self.layout().setContentsMargins(side, top, side, 12)
        if cols != self._cols:
            self._cols = cols
            self.grid.setColumnStretch(1, 0 if narrow else 1)
            self._fill_grid()

    def _fill_grid(self) -> None:
        # fichas: se reacomodan solo las que tienen dato
        while self.grid.count():
            self.grid.takeAt(0)
        c = self._cols
        for i, tile in enumerate(self.tiles):
            if i < self._n_facts:
                self.grid.addWidget(tile, i // c, i % c)
                tile.show()
            else:
                tile.hide()


POS_KEY = "scroll/pos"   # dónde dejó el usuario el pergamino (relativo al panel de la tabla)


class ElementScroll(QWidget):
    """El pergamino flotante. Vive sobre el panel de la tabla; no es modal: podés seguir
    haciendo clic en otras casillas (se actualiza) o doble clic para el 3D."""

    closed = Signal()
    open3d = Signal(int)
    fullCard = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("ElementScroll")
        self.setStyleSheet(th.qss(SCROLL_QSS))
        th.manager().changed.connect(self._on_theme)
        self._e: dict | None = None
        self._h_target = 0
        self._paper_cache: tuple[QSize, QPixmap] | None = None
        self._closing = False

        self.area = QScrollArea(self)
        self.area.setObjectName("ScrollArea")
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.viewport().setAutoFillBackground(False)
        self.content = ScrollContent(self)
        self.area.setWidget(self.content)
        self.top_rod = Rod(self, "vara_arriba.png", fade_from=TOP_WOOD / TOP_H + 0.06)
        self.bottom_rod = Rod(self, "vara_abajo.png")
        self.close_btn = SealButton(self)
        self.close_btn.setObjectName("ScrollClose")
        # las varas sirven de manija: arrastrar mueve el pergamino, doble clic lo vuelve a su lugar
        self._manual: tuple[int, int] | None = st.get_point(POS_KEY)   # se recuerda entre sesiones
        self._drag_from = None
        for rod in (self.top_rod, self.bottom_rod):
            rod.setCursor(Qt.OpenHandCursor)
            rod.setToolTip("Arrastrá para mover el pergamino · doble clic para volverlo a su lugar")
            rod.installEventFilter(self)
        self.close_btn.setToolTip("Enrollar el pergamino (Esc)")
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setFocusPolicy(Qt.NoFocus)
        self.close_btn.clicked.connect(self.close_scroll)
        self.rolled = Rolled(self)
        self._from_h = 0    # alto al empezar la animación (para el fundido del enrollado)

        self._anim = QVariantAnimation(self, easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_height)
        self._anim.finished.connect(self._on_anim_done)
        self.hide()

    def _on_theme(self, _t) -> None:
        """Cambió el tema o el tamaño del texto: se vuelve a estilar y a medir."""
        self.setStyleSheet(th.qss(SCROLL_QSS))
        self.content._name_pt = 0.0
        self.reposition()

    # ------------------------------------------------------------ API
    def z(self) -> int:
        return self._e["z"] if self._e else 0

    def is_open(self) -> bool:
        return self.isVisible() and not self._closing

    def show_element(self, e: dict, anchor: QRectF | None = None) -> None:
        """Despliega el pergamino (o lo actualiza si ya estaba abierto)."""
        was_open = self.is_open()
        same = was_open and self._e is not None and self._e["z"] == e["z"]
        self._e = e
        if not same:
            self.content.set_element(e, animate=True)
        self._place(anchor, keep_side=was_open)
        if not was_open:
            self._closing = False
            self.resize(self.width(), self._rolled_h())
            self.show()
            self.raise_()
            if self.rolled.available():   # arranca enrollado y se despliega: curva que empieza lenta
                self._animate_to(self._h_target, 420, QEasingCurve.InOutCubic)
            else:
                self._animate_to(self._h_target, 230)
        else:
            self._animate_to(self._h_target, 140)

    def close_scroll(self) -> None:
        if not self.isVisible() or self._closing:
            return
        self._closing = True
        if self.rolled.available():   # termina lento, para que se vea cómo queda enrollado
            self._animate_to(self._rolled_h(), 300, QEasingCurve.OutCubic)
        else:
            self._animate_to(self._rolled_h(), 150, QEasingCurve.InCubic)

    def reposition(self) -> None:
        if self.isVisible():
            self._place(None, keep_side=True)
            self.resize(self.width(), self._h_target)

    # ------------------------------------------------------------ disposición
    def _geo(self, w: int, h: int) -> tuple[int, int, int, QRectF]:
        """Ancho de la vara, alto de cada vara y rectángulo del papel, con las proporciones de la imagen."""
        rw = w - 2 * SHADOW
        if th.asset("vara_arriba.png").isNull():
            return rw, ROD, ROD, QRectF(SHADOW + 8, SHADOW + ROD / 2, rw - 16, h - 2 * SHADOW - ROD)
        top_h, bot_h = round(rw * TOP_H), round(rw * BOT_H)
        top = SHADOW + rw * TOP_WOOD
        bottom = h - SHADOW - bot_h + rw * BOT_PAPER
        return rw, top_h, bot_h, QRectF(SHADOW + rw * PAPER_INSET, top, rw * PAPER_W, max(0.0, bottom - top))

    def _rolled_h(self) -> int:
        _rw, top_h, bot_h, _r = self._geo(self.width(), 0)
        return top_h + bot_h + 2 * SHADOW

    def _place(self, anchor: QRectF | None, keep_side: bool) -> None:
        par = self.parentWidget()
        pw, ph = par.width(), par.height()
        w = min(th.px(WIDTH) + 2 * SHADOW, max(MIN_WIDTH, int(pw * 0.52)))
        _rw, top_h, bot_h, paper = self._geo(w, 1000)
        inner_w = int(paper.width()) - 12
        self.content.fit(inner_w)
        # alto según el contenido (con texto que se ajusta al ancho)
        lay = self.content.layout()
        lay.activate()
        want = (self.content.heightForWidth(inner_w) if self.content.hasHeightForWidth()
                else self.content.sizeHint().height())
        h = min(ph - 12, want + top_h + bot_h + 2 * SHADOW + 10)
        self._h_target = max(top_h + bot_h + 2 * SHADOW + 60, h)
        if anchor is not None and not anchor.isNull():
            right = anchor.center().x() < pw / 2      # elemento a la izquierda → pergamino a la derecha
        elif keep_side:
            right = self.x() > pw / 2 - w / 2
        else:
            right = True
        x, y = (pw - w - 6 if right else 6), 4
        if self._manual is not None:   # lo movió el usuario: se queda donde lo dejó (dentro del panel)
            x = max(0, min(self._manual[0], pw - w))
            y = max(0, min(self._manual[1], max(0, ph - self._h_target)))
        self.setGeometry(x, y, w, self.height() if self.isVisible() else self._h_target)
        self._layout_children(self._h_target)

    def _layout_children(self, full_h: int) -> None:
        w = self.width()
        rw, top_h, bot_h, paper = self._geo(w, full_h)
        area_top = SHADOW + top_h - 2
        self.area.setGeometry(int(paper.left() + 6), area_top, int(paper.width() - 12),
                              int(full_h - SHADOW - bot_h - area_top + 2))
        self.top_rod.setGeometry(SHADOW, SHADOW, rw, top_h)
        # el lacre va en la esquina del papel, justo debajo de la madera
        self.close_btn.setGeometry(int(paper.right() - 46), SHADOW + top_h - 4, 38, 38)
        self._place_bottom_rod()

    def _place_bottom_rod(self) -> None:
        rw, _top_h, bot_h, _r = self._geo(self.width(), self.height())
        self.bottom_rod.setGeometry(SHADOW, self.height() - SHADOW - bot_h, rw, bot_h)
        self.bottom_rod.raise_()
        self.top_rod.raise_()
        self.close_btn.raise_()
        rolled_h = self._rolled_h()
        self.rolled.setGeometry(SHADOW, SHADOW, rw, max(1, rolled_h - 2 * SHADOW))
        self.rolled.raise_()
        self._update_rolled()

    def _update_rolled(self) -> None:
        """Opacidad del enrollado según cuánto falta para estar enrollado del todo."""
        o = 0.0
        if self.rolled.available():
            rolled_h = self._rolled_h()
            span = max(1, max(self._h_target, self._from_h) - rolled_h)
            o = max(0.0, min(1.0, 1 - (self.height() - rolled_h) / (span * Rolled.FADE)))
        if abs(o - self.rolled.opacity) > 0.004:
            self.rolled.opacity = o
            for w in (self.top_rod, self.bottom_rod):
                w.opacity = 1 - o
                w.update()
            self.close_btn.setVisible(o < 0.5)
            self.area.setVisible(o < 0.35)    # el texto aparece cuando el papel ya se desplegó
            self.rolled.update()
            self.update()                     # el papel se funde junto con las varas

    # ------------------------------------------------------------ arrastre
    def eventFilter(self, obj, ev) -> bool:
        from PySide6.QtCore import QEvent

        if obj in (self.top_rod, self.bottom_rod):
            t = ev.type()
            if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                self._drag_from = ev.globalPosition().toPoint() - self.pos()
                obj.setCursor(Qt.ClosedHandCursor)
                return True
            if t == QEvent.MouseMove and self._drag_from is not None:
                par = self.parentWidget()
                pos = ev.globalPosition().toPoint() - self._drag_from
                x = max(0, min(pos.x(), par.width() - self.width()))
                y = max(0, min(pos.y(), max(0, par.height() - self.height())))
                self.move(x, y)
                self._manual = (x, y)
                return True
            if t == QEvent.MouseButtonRelease and self._drag_from is not None:
                self._drag_from = None
                obj.setCursor(Qt.OpenHandCursor)
                st.put_point(POS_KEY, self._manual)
                return True
            if t == QEvent.MouseButtonDblClick:
                self._manual = None
                st.put_point(POS_KEY, None)
                self._place(None, keep_side=True)
                return True
        return super().eventFilter(obj, ev)

    # ------------------------------------------------------------ animación
    def _animate_to(self, h: int, ms: int, curve=QEasingCurve.OutCubic) -> None:
        self._anim.stop()
        self._from_h = self.height()
        self._anim.setDuration(ms)
        self._anim.setEasingCurve(curve)
        self._anim.setStartValue(self.height())
        self._anim.setEndValue(int(h))
        self._anim.start()

    def _on_height(self, v) -> None:
        self.resize(self.width(), int(v))
        self._place_bottom_rod()

    def _on_anim_done(self) -> None:
        if self._closing:
            self.hide()
            self._closing = False
            self.closed.emit()

    # ------------------------------------------------------------ pintado
    def _paper(self, size: QSize) -> QPixmap:
        """Papel con bordes gastados, sombreado bajo las varas y sombra; cacheado por tamaño."""
        if self._paper_cache and self._paper_cache[0] == size:
            return self._paper_cache[1]
        dpr = self.devicePixelRatioF()
        pm = QPixmap(round(size.width() * dpr), round(size.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = size.width(), size.height()
        _rw, _top_h, bot_h, r = self._geo(W, H)
        if r.height() > 2:
            # sombra suave
            for i in range(SHADOW, 0, -2):
                c = QColor(30, 18, 8, int(5 + (SHADOW - i) * 2.2))
                p.setPen(Qt.NoPen)
                p.setBrush(c)
                p.drawRoundedRect(r.adjusted(-i * 0.6, 0, i * 0.6, i * 0.8), 6, 6)
            # borde irregular a los costados
            path = QPainterPath()
            path.moveTo(r.left(), r.top())
            path.lineTo(r.right(), r.top())
            steps = max(4, int(r.height() / 14))
            for k in range(1, steps + 1):
                y = r.top() + r.height() * k / steps
                path.lineTo(r.right() + math.sin(k * 1.7) * 1.6 + math.sin(k * 0.6) * 1.2, y)
            path.lineTo(r.left(), r.bottom())
            for k in range(steps - 1, 0, -1):
                y = r.top() + r.height() * k / steps
                path.lineTo(r.left() + math.sin(k * 1.3 + 1) * 1.6 + math.cos(k * 0.7) * 1.2, y)
            path.closeSubpath()
            sheet = th.asset("papel.png")
            if not sheet.isNull():   # el papel pintado ya trae bordes, manchas y curvatura
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                p.drawPixmap(r, sheet, QRectF(sheet.rect()))
                corner = th.asset("esquinero.png")
                if not corner.isNull() and r.height() > 220:
                    # filigranas a pluma en las esquinas de abajo, apenas marcadas
                    from PySide6.QtGui import QTransform
                    cs = 58.0
                    p.setOpacity(0.35)
                    for sx, x in ((1, r.left() + 14), (-1, r.right() - 14)):
                        img = corner.transformed(QTransform().scale(sx, -1))
                        tgt = QRectF(x if sx > 0 else x - cs, r.bottom() - bot_h - 6 - cs, cs, cs)
                        p.drawPixmap(tgt, img, QRectF(img.rect()))
                    p.setOpacity(1)
                p.end()
                self._paper_cache = (QSize(size), pm)
                return pm
            tex, _ = th.paper_texture(PAPER)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(tex))
            p.drawPath(path)
            p.setClipPath(path)
            # bordes quemados
            for x0, x1 in ((r.left(), r.left() + 26), (r.right(), r.right() - 26)):
                g = QLinearGradient(x0, 0, x1, 0)
                g.setColorAt(0, QColor(110, 70, 35, 90))
                g.setColorAt(1, QColor(110, 70, 35, 0))
                p.fillRect(QRectF(min(x0, x1), r.top(), 26, r.height()), g)
            # curvatura bajo la vara de arriba y sobre la de abajo
            for y0, y1 in ((r.top(), r.top() + 22), (r.bottom(), r.bottom() - 22)):
                g = QLinearGradient(0, y0, 0, y1)
                g.setColorAt(0, QColor(60, 36, 16, 85))
                g.setColorAt(1, QColor(60, 36, 16, 0))
                p.fillRect(QRectF(r.left(), min(y0, y1), r.width(), 22), g)
            p.setClipping(False)
            p.setPen(QPen(QColor(110, 80, 50, 120), 1))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        p.end()
        self._paper_cache = (QSize(size), pm)
        return pm

    def paintEvent(self, ev) -> None:
        o = 1 - self.rolled.opacity
        if o <= 0.01:
            return
        p = QPainter(self)
        p.setOpacity(o)
        p.drawPixmap(0, 0, self._paper(self.size()))
        p.end()

    def resizeEvent(self, ev) -> None:
        if not self._anim.state() == QVariantAnimation.Running:
            self._layout_children(max(self.height(), self._h_target))
        super().resizeEvent(ev)
