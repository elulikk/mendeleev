"""Casilla estilo «lámina escolar»: la disposición de los afiches de tabla periódica.

    ┌──────────────────────────────┐
    │ 9,01              ●  12      │  masa atómica · óxido ácido/básico · isótopos
    ├──────────────────────────────┤
    │ Be                 +2        │  estados de oxidación
    │                  1,57        │  electronegatividad (Pauling)
    │                  9,32        │  1.ª energía de ionización (eV)
    │ 4               1.287        │  punto de fusión (°C)
    │                 2.468        │  punto de ebullición (°C)
    │                  1,85        │  densidad (g/cm³)
    │                  1,05        │  radio atómico (Å)
    │ BERILIO                      │
    │ (BERYLLIUM)           ⬡      │  nombre en latín · estructura cristalina
    │ [He] 2s²                     │
    └──────────────────────────────┘

En pantalla, con casillas de menos de FULL_MIN_W px de ancho, la columna completa no se
lee: va la versión «resumida» (masa, símbolo, Z, nombre y tres datos con letra grande).
La completa queda para casillas grandes (pantallas grandes o la casilla explicada).

Solo QPainter, sin estado: lo usan la tabla (con la capa estática cacheada) y la
casilla explicada de la leyenda. Los colores los decide quien llama.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF

from ..core import repository as repo

EV_TO_KJMOL = 96.4853
ASPECT = 1.18          # alto / ancho de la casilla
ACID = QColor("#d23a3a")
BASIC = QColor("#2f6fc9")

# (clave, etiqueta para la casilla explicada) en el orden de la columna derecha
VALUE_ROWS = (
    ("oxidation_states", "Estados de oxidación"),
    ("electronegativity", "Electronegatividad (Pauling)"),
    ("ionization_ev", "Potencial 1.ª ionización (eV)"),
    ("melting_point", "Punto de fusión (°C)"),
    ("boiling_point", "Punto de ebullición (°C)"),
    ("density", "Densidad (g/cm³)"),
    ("radius_a", "Radio atómico (Å)"),
)

# versión resumida: pocos datos, letra grande (para leer cómodo en un monitor común)
REDUCED_ROWS = (
    ("electronegativity", "Electronegatividad (Pauling)"),
    ("melting_point", "Punto de fusión (°C)"),
    ("density", "Densidad (g/cm³)"),
)
FULL_MIN_W = 130    # px de ancho desde donde la columna de 7 datos se lee (letra ≥ 11 px)
MIN_DETAIL_W = 50   # debajo de esto solo masa, símbolo, Z y nombre

FULL, REDUCED, MINIMAL = "full", "reduced", "min"


def level_for(width: float) -> str:
    """Cuánto detalle entra legible en una casilla de este ancho."""
    if width >= FULL_MIN_W:
        return FULL
    return REDUCED if width >= MIN_DETAIL_W else MINIMAL


def rows_for(level: str) -> tuple[tuple[str, str], ...]:
    return VALUE_ROWS if level == FULL else REDUCED_ROWS if level == REDUCED else ()


_SUP = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")


# ------------------------------------------------------------------ textos
def fixed(v: float, decimals: int) -> str:
    """Decimales fijos con formato argentino (51,96 y no 52, como en las láminas)."""
    t = f"{v:,.{decimals}f}"
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def oxidation_text(states) -> str:
    """«+2,3,6» como en las láminas; los negativos al final: «+1,3,5,7 −1»."""
    if not states:
        return "—"
    nums = []
    for s in states:
        try:
            nums.append(int(str(s).replace("−", "-")))
        except ValueError:
            pass
    pos = sorted(n for n in nums if n > 0)
    neg = sorted((n for n in nums if n < 0), reverse=True)
    parts = []
    if pos:
        parts.append("+" + ",".join(str(n) for n in pos))
    if neg:
        parts.append(",".join(f"−{-n}" for n in neg))
    if not parts:
        return "0"
    return " ".join(parts)


def config_text(conf: str | None) -> str:
    """«[He] 2s2» → «[He] 2s²»."""
    if not conf:
        return "—"
    out = []
    for tok in conf.split():
        if tok.startswith("["):
            out.append(tok)
        else:  # nivel + letra + electrones, p. ej. 3d10
            j = 0
            while j < len(tok) and tok[j].isdigit():
                j += 1
            out.append(tok[: j + 1] + tok[j + 1:].translate(_SUP))
    return " ".join(out)


def values(e: dict, rows=VALUE_ROWS) -> list[str]:
    """Los datos de la columna derecha, ya formateados."""
    ie = e.get("ionization_energy")
    r = e.get("atomic_radius")
    num = repo.format_number
    out = []
    for key, _ in rows:
        if key == "oxidation_states":
            out.append(oxidation_text(e.get(key)))
        elif key == "ionization_ev":
            out.append(fixed(ie / EV_TO_KJMOL, 2) if ie else "—")
        elif key == "radius_a":
            out.append(fixed(r / 100, 2) if r else "—")
        elif key in ("melting_point", "boiling_point"):
            v = e.get(key)
            out.append(num(v, 0) if isinstance(v, (int, float)) else "—")
        elif key == "density":
            v = e.get(key)
            out.append(fixed(v, 2) if isinstance(v, (int, float)) and v >= 0.01
                       else repo.format_value("density", v, with_unit=False))
        elif key == "electronegativity":
            v = e.get(key)
            out.append(fixed(v, 2) if isinstance(v, (int, float)) else "—")
        else:
            out.append(repo.format_value(key, e.get(key), with_unit=False))
    return out


def mass_text(e: dict) -> str:
    w = e.get("atomic_weight")
    if not isinstance(w, (int, float)):
        return "—"
    if e.get("radioactive") and e.get("stable_isotopes") in (None, []) and e["z"] > 83:
        return f"({round(w)})"     # sin isótopos estables: masa del más estable entre paréntesis
    return fixed(w, 2)


# ------------------------------------------------------------------ dibujo
class Fonts:
    """Fuentes de la casilla para un ancho dado (se cachean por tamaño)."""

    _cache: dict[tuple[str, int], "Fonts"] = {}

    def __init__(self, family: str, w: float) -> None:
        def f(px: float, weight=QFont.Normal, italic=False) -> QFont:
            font = QFont(family)
            font.setPixelSize(max(3, round(px)))
            font.setWeight(weight)
            font.setItalic(italic)
            return font

        self.mass = f(w * 0.135, QFont.Bold)
        self.iso = f(w * 0.11, QFont.DemiBold)
        self.sym = f(w * 0.36, QFont.Black)
        self.z = f(w * 0.17, QFont.Bold)
        self.name = f(w * 0.10, QFont.Bold)
        self.latin = f(w * 0.075, QFont.DemiBold, italic=True)
        self.conf = f(w * 0.085, QFont.Normal)
        self.val = f(w * 0.088, QFont.DemiBold)
        # resumida: menos datos, más letra
        self.mass_big = f(w * 0.15, QFont.Bold)
        self.name_big = f(w * 0.135, QFont.Bold)
        self.val_big = f(w * 0.15, QFont.DemiBold)

    @classmethod
    def get(cls, family: str, w: float) -> "Fonts":
        key = (family, round(w))
        if key not in cls._cache:
            if len(cls._cache) > 64:
                cls._cache.clear()
            cls._cache[key] = cls(family, w)
        return cls._cache[key]


def _fit(p: QPainter, font: QFont, rect: QRectF, text: str, align) -> None:
    """Dibuja achicando la letra si no entra a lo ancho (nunca recorta a «…»)."""
    fm = QFontMetricsF(font)
    w = fm.horizontalAdvance(text)
    if w > rect.width() > 0:
        f2 = QFont(font)
        f2.setPixelSize(max(3, int(font.pixelSize() * rect.width() / w)))
        p.setFont(f2)
    else:
        p.setFont(font)
    p.drawText(rect, align, text)


def paint_oxide_dot(p: QPainter, rect: QRectF, character: str | None, outline: QColor) -> None:
    """Circulito: rojo ácido, azul básico, mitad y mitad anfótero."""
    if not character:
        return
    p.save()
    p.setPen(Qt.NoPen)
    if character == "Anfótero":
        p.setBrush(ACID)
        p.drawPie(rect, 0, 180 * 16)
        p.setBrush(BASIC)
        p.drawPie(rect, 180 * 16, 180 * 16)
    else:
        p.setBrush(ACID if character == "Ácido" else BASIC)
        p.drawEllipse(rect)
    o = QColor(outline)
    o.setAlpha(90)
    p.setPen(QPen(o, max(0.6, rect.width() * 0.08)))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(rect)
    p.restore()


def paint_crystal_icon(p: QPainter, rect: QRectF, structure: str | None, color: QColor) -> None:
    """Dibujito de la red cristalina, en línea fina (como los de las láminas)."""
    if not structure:
        return
    s = structure.lower()
    p.save()
    lw = max(0.6, rect.width() * 0.07)
    p.setPen(QPen(color, lw, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    c = rect.center()
    w, h = rect.width(), rect.height()
    dot = max(0.8, w * 0.07)

    def box(x0, y0, bw, bh, dx, dy):
        """Prisma en perspectiva caballera: cara frontal + fondo desplazado."""
        f = QRectF(x0, y0 + dy, bw, bh)
        b = f.translated(dx, -dy)
        p.drawRect(f)
        p.drawLine(f.topLeft(), b.topLeft())
        p.drawLine(f.topRight(), b.topRight())
        p.drawLine(f.bottomRight(), b.bottomRight())
        p.drawLine(b.topLeft(), b.topRight())
        p.drawLine(b.topRight(), b.bottomRight())
        return f, b

    def dots(points):
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for pt in points:
            p.drawEllipse(pt, dot, dot)
        p.restore()

    x0, y0 = rect.left() + w * 0.08, rect.top() + h * 0.08
    if s.startswith("hexagonal"):
        r = min(w, h) * 0.46
        p.drawPolygon(QPolygonF([QPointF(c.x() + r * dx, c.y() + r * dy) for dx, dy in
                                 ((1, 0), (0.5, 0.866), (-0.5, 0.866), (-1, 0), (-0.5, -0.866), (0.5, -0.866))]))
    elif s.startswith("romboédrica"):
        p.drawPolygon(QPolygonF([QPointF(rect.left() + w * 0.3, rect.top() + h * 0.12),
                                 QPointF(rect.right() - w * 0.04, rect.top() + h * 0.12),
                                 QPointF(rect.right() - w * 0.3, rect.bottom() - h * 0.12),
                                 QPointF(rect.left() + w * 0.04, rect.bottom() - h * 0.12)]))
    elif s.startswith("monoclínica"):
        path = QPainterPath()
        path.addPolygon(QPolygonF([QPointF(rect.left() + w * 0.28, rect.top() + h * 0.1),
                                   QPointF(rect.right() - w * 0.05, rect.top() + h * 0.1),
                                   QPointF(rect.right() - w * 0.28, rect.bottom() - h * 0.1),
                                   QPointF(rect.left() + w * 0.05, rect.bottom() - h * 0.1)]))
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(rect.left() + w * 0.05, rect.bottom() - h * 0.1),
                   QPointF(rect.left() + w * 0.28, rect.top() + h * 0.1))
    elif s.startswith("ortorrómbica"):
        box(x0, y0, w * 0.62, h * 0.50, w * 0.22, h * 0.22)
    elif s.startswith("tetragonal"):
        box(x0 + w * 0.08, y0, w * 0.46, h * 0.64, w * 0.22, h * 0.2)
    else:  # cúbicas
        bw = min(w, h) * 0.58
        f, b = box(x0, y0, bw, bw, bw * 0.34, bw * 0.34)
        mid_f, mid_b = f.center(), b.center()
        if "cuerpo" in s:
            dots([QPointF((mid_f.x() + mid_b.x()) / 2, (mid_f.y() + mid_b.y()) / 2)])
        elif "caras" in s:
            dots([mid_f, QPointF((f.left() + b.left()) / 2 + bw * 0.5, f.top() - bw * 0.17)])
        elif "diamante" in s:
            dots([QPointF(f.left() + bw * 0.3, f.top() + bw * 0.35), QPointF(f.left() + bw * 0.72, f.top() + bw * 0.7)])
    p.restore()


class Geometry:
    """Rectángulos de cada dato dentro de la casilla (sirven también para las flechas de la leyenda)."""

    def __init__(self, r: QRectF, level: str = FULL) -> None:
        w, h = r.width(), r.height()
        pad = w * 0.06
        self.pad = pad
        self.top = QRectF(r.left() + pad, r.top() + h * 0.01, w - 2 * pad, h * 0.135)
        self.sep_y = r.top() + h * 0.15
        self.mass = QRectF(self.top.left(), self.top.top(), w * 0.55, self.top.height())
        d = h * 0.08
        self.iso = QRectF(r.right() - pad - w * 0.2, self.top.top(), w * 0.2, self.top.height())
        self.dot = QRectF(self.iso.left() - d * 1.25, self.top.center().y() - d / 2, d, d)
        col_top = r.top() + h * 0.165
        col_bot = r.top() + h * 0.70
        self.col = QRectF(r.left() + w * 0.56, col_top, w * 0.44 - pad, col_bot - col_top)
        self.sym = QRectF(r.left() + pad * 0.8, col_top, w * 0.52, h * 0.29)
        self.z = QRectF(r.left() + pad, r.top() + h * 0.46, w * 0.45, h * 0.16)
        self.name = QRectF(r.left() + pad, r.top() + h * 0.70, w - 2 * pad, h * 0.10)
        self.latin = QRectF(r.left() + pad, r.top() + h * 0.80, w * 0.72, h * 0.085)
        self.icon = QRectF(r.right() - pad - h * 0.1, r.top() + h * 0.79, h * 0.1, h * 0.1)
        self.conf = QRectF(r.left() + pad, r.top() + h * 0.885, w - 2 * pad, h * 0.105)
        if level != FULL:
            # resumida: la columna es más ancha y baja hasta el nombre; el nombre ocupa el pie
            col_bot = r.top() + h * 0.70
            self.col = QRectF(r.left() + w * 0.50, col_top, w * 0.50 - pad, col_bot - col_top)
            self.sym = QRectF(r.left() + pad * 0.8, col_top, w * 0.48, h * 0.29)
            self.name = QRectF(r.left() + pad, r.top() + h * 0.73, w - 2 * pad, h * 0.19)
        n = len(rows_for(level))
        lh = self.col.height() / max(1, n)
        self.rows = [QRectF(self.col.left(), self.col.top() + i * lh, self.col.width(), lh) for i in range(n)]


def paint_cell(p: QPainter, r: QRectF, e: dict, fg: QColor, family: str, *, level: str = FULL) -> None:
    """Contenido de la casilla (el fondo y el borde los pinta quien llama).

    `level`: FULL (lámina completa), REDUCED (tres datos grandes) o MINIMAL
    (masa, símbolo, Z y nombre). Ver `level_for()`.
    """
    g = Geometry(r, level)
    F = Fonts.get(family, r.width())
    full = level == FULL
    muted = QColor(fg)
    muted.setAlphaF(0.82 if full else 0.9)
    # cabecera: masa · óxido · isótopos, con una línea abajo
    p.setPen(fg)
    _fit(p, F.mass if full else F.mass_big, g.mass, mass_text(e), Qt.AlignLeft | Qt.AlignVCenter)
    if level != MINIMAL:
        paint_oxide_dot(p, g.dot, e.get("oxide_character"), fg)
    if full:
        n = e.get("isotope_count")
        if n:
            p.setPen(muted)
            _fit(p, F.iso, g.iso, str(n), Qt.AlignRight | Qt.AlignVCenter)
    line = QColor(fg)
    line.setAlphaF(0.35)
    p.setPen(QPen(line, max(0.6, r.width() * 0.012)))
    p.drawLine(QPointF(r.left() + g.pad * 0.3, g.sep_y), QPointF(r.right() - g.pad * 0.3, g.sep_y))
    # símbolo grande y número atómico
    p.setPen(fg)
    _fit(p, F.sym, g.sym, e["symbol"], Qt.AlignLeft | Qt.AlignVCenter)
    _fit(p, F.z, g.z, str(e["z"]), Qt.AlignLeft | Qt.AlignVCenter)
    _fit(p, F.name if full else F.name_big, g.name, e["name"].upper(), Qt.AlignLeft | Qt.AlignVCenter)
    if level == MINIMAL:
        return
    # columna de datos a la derecha
    p.setPen(muted)
    for rect, txt in zip(g.rows, values(e, rows_for(level))):
        _fit(p, F.val if full else F.val_big, rect, txt, Qt.AlignRight | Qt.AlignVCenter)
    if not full:
        return
    latin = e.get("name_latin")
    if latin:
        _fit(p, F.latin, g.latin, f"({latin.upper()})", Qt.AlignLeft | Qt.AlignVCenter)
    paint_crystal_icon(p, g.icon, e.get("crystal_structure"), muted)
    p.setPen(fg)
    _fit(p, F.conf, g.conf, config_text(e.get("electron_config")), Qt.AlignLeft | Qt.AlignVCenter)


# Etiquetas de la casilla explicada (leyenda): (qué dato, de qué lado va la flecha)
LEFT_LABELS = (
    ("mass", "Masa atómica"),
    ("sym", "Símbolo"),
    ("z", "Número atómico"),
    ("name", "Nombre"),
    ("latin", "Nombre en latín"),
    ("conf", "Configuración electrónica"),
)
TOP_LABEL = ("dot", "Carácter ácido-base del óxido")


def paint_explained(p: QPainter, area: QRectF, e: dict, fill: QColor, border: QColor, fg: QColor,
                     label_color: QColor, family: str, radius_k: float = 0.11, level: str = FULL) -> None:
    """Casilla grande con flechas que explican cada dato (como la del Berilio en la lámina).

    `level` es el de las casillas de la tabla: se explica lo que de verdad se ve en ellas."""
    full = level == FULL
    value_rows = rows_for(REDUCED if level == MINIMAL else level)
    left_labels = LEFT_LABELS if full else tuple(x for x in LEFT_LABELS if x[0] in ("mass", "sym", "z", "name"))
    n_right = len(value_rows) + (3 if full else 1)   # [isótopos] + datos + [estructura] + colores
    label_px = max(8.0, min(area.height() * 0.062, area.width() * 0.024))
    for _ in range(2):    # la letra no puede ser más alta que el lugar de cada rótulo de la derecha
        lf = QFont(family)
        lf.setPixelSize(round(label_px))
        fm = QFontMetricsF(lf)
        left_w = max(fm.horizontalAdvance(t) for _, t in left_labels) + label_px * 2.2
        right_w = (max(fm.horizontalAdvance(t) for _, t in value_rows + (("", "Estructura cristalina"),))
                   + label_px * 2.6)
        top_h = label_px * 2.4
        ch = area.height() - top_h - label_px * 0.4
        cw = ch / ASPECT
        cw = min(cw, area.width() - left_w - right_w)
        ch = cw * ASPECT
        slot = ch / n_right
        if label_px <= slot * 0.9 or label_px <= 7.5:
            break
        label_px = max(7.5, slot * 0.9)
    cell = QRectF(area.left() + left_w, area.top() + top_h, cw, ch)
    # la casilla
    rad = cw * radius_k
    p.setPen(QPen(border, max(1.0, cw * 0.02)))
    p.setBrush(fill)
    p.drawRoundedRect(cell, rad, rad)
    cell_level = FULL if full else REDUCED
    paint_cell(p, cell, e, fg, family, level=cell_level)
    g = Geometry(cell, cell_level)

    p.setFont(lf)
    pen = QPen(label_color, max(0.8, label_px * 0.09))

    def arrow(a: QPointF, b: QPointF) -> None:
        p.setPen(pen)
        p.drawLine(a, b)
        d = b - a
        ln = max(1e-6, (d.x() ** 2 + d.y() ** 2) ** 0.5)
        ux, uy = d.x() / ln, d.y() / ln
        s = label_px * 0.45
        p.setBrush(label_color)
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([b, QPointF(b.x() - ux * s - uy * s * 0.55, b.y() - uy * s + ux * s * 0.55),
                                 QPointF(b.x() - ux * s + uy * s * 0.55, b.y() - uy * s - ux * s * 0.55)]))

    # izquierda
    for key, text in left_labels:
        tr = getattr(g, key)
        y = tr.center().y()
        p.setPen(label_color)
        p.drawText(QRectF(area.left(), y - label_px, left_w - label_px * 1.6, label_px * 2),
                   Qt.AlignRight | Qt.AlignVCenter, text)
        arrow(QPointF(area.left() + left_w - label_px * 1.4, y), QPointF(tr.left() - label_px * 0.15, y))
    # derecha: los 7 datos + estructura
    rows = list(zip(g.rows, (t for _, t in value_rows)))
    if full:
        rows = [(g.iso, "Número de isótopos")] + rows + [(g.icon, "Estructura cristalina")]
    x_txt = cell.right() + label_px * 2.2
    # los rótulos van parejos a lo alto de la casilla (las filas son más bajas que la letra)
    # y la flecha baja o sube en diagonal hasta su dato
    for i, (tr, text) in enumerate(rows):
        y = cell.top() + slot * (i + 0.5)
        p.setPen(label_color)
        p.drawText(QRectF(x_txt, y - label_px, right_w, label_px * 2), Qt.AlignLeft | Qt.AlignVCenter, text)
        inside = tr is g.icon or tr is g.iso
        arrow(QPointF(x_txt - label_px * 0.3, y), QPointF(tr.right() + label_px * 0.2 if inside
                                                          else cell.right() + label_px * 0.2, tr.center().y()))
    # arriba: carácter del óxido, con la flecha bajando al circulito
    key, text = TOP_LABEL
    tr = getattr(g, key)
    tx = fm.horizontalAdvance(text)
    x = min(tr.center().x() - tx / 2, area.right() - tx - 2)
    p.setPen(label_color)
    p.drawText(QRectF(x, area.top(), tx + 2, label_px * 1.4), Qt.AlignLeft | Qt.AlignVCenter, text)
    arrow(QPointF(tr.center().x(), area.top() + label_px * 1.5), QPointF(tr.center().x(), tr.top() - label_px * 0.1))

    # referencia de colores del óxido, en el último lugar de la derecha
    y = cell.top() + slot * (len(rows) + 0.5)
    items = (("Ácido", "ácido"), ("Básico", "básico"), ("Anfótero", "anfótero"))
    room = area.right() - x_txt - 2
    sf = QFont(lf)
    need = sum(fm.horizontalAdvance(t) for _, t in items) + label_px * (3 * 1.35 * 0.85 + 2 * 0.9)
    if need > room > 0:
        sf.setPixelSize(max(6, int(lf.pixelSize() * room / need)))
    fm = QFontMetricsF(sf)
    label_px = sf.pixelSize()
    d = label_px * 0.85
    x = x_txt
    p.setFont(sf)
    for character, text in items:
        paint_oxide_dot(p, QRectF(x, y - d / 2, d, d), character, label_color)
        p.setPen(label_color)
        tw = fm.horizontalAdvance(text)
        p.drawText(QRectF(x + d * 1.35, y - label_px, tw + 2, label_px * 2), Qt.AlignLeft | Qt.AlignVCenter, text)
        x += d * 1.35 + tw + label_px * 0.9
