"""Motor de render de la tabla periódica exportable.

`render(design, painter, target)` dibuja la hoja completa dentro de `target`
(coordenadas del dispositivo). El mismo código sirve para la vista previa
(QImage), el PDF vectorial (QPdfWriter), el PNG en alta resolución y el SVG.

Trabaja en unidades lógicas de 1/10 mm (`U`) y corrige el tamaño de las fuentes
según el dpi del dispositivo, así el resultado es idéntico en cualquier salida.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
)

from ..core import repository as repo
from ..core.schema import CATEGORIES, PROP_BY_KEY, Kind
from .design import BLOCK_LABELS, TableDesign

U = 10.0  # unidades lógicas por milímetro

_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_CONF_RE = re.compile(r"([spdf])(\d+)")


# =========================================================================== util
def page_size_units(design: TableDesign) -> tuple[float, float]:
    w, h = design.page_mm()
    return w * U, h * U


def luminance(c: QColor) -> float:
    def ch(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c.redF()) + 0.7152 * ch(c.greenF()) + 0.0722 * ch(c.blueF())


def auto_text_color(bg: QColor) -> QColor:
    """Texto oscuro o blanco según el contraste WCAG con el fondo."""
    lum = luminance(bg)
    dark = QColor("#1b2129")
    contrast_dark = (lum + 0.05) / (luminance(dark) + 0.05)
    contrast_white = 1.05 / (lum + 0.05)
    return dark if contrast_dark >= contrast_white else QColor("#ffffff")


def mix(a: QColor, b: QColor, t: float) -> QColor:
    """t=0 → a, t=1 → b."""
    return QColor.fromRgbF(
        a.redF() + (b.redF() - a.redF()) * t,
        a.greenF() + (b.greenF() - a.greenF()) * t,
        a.blueF() + (b.blueF() - a.blueF()) * t,
    )


def gradient_color(colors: list[QColor], t: float) -> QColor:
    t = min(1.0, max(0.0, t))
    if len(colors) == 2:
        return mix(colors[0], colors[1], t)
    if t <= 0.5:
        return mix(colors[0], colors[1], t * 2)
    return mix(colors[1], colors[2], (t - 0.5) * 2)


def element_phase(el: dict) -> str:
    ph = el.get("phase")
    if ph:
        return ph
    mp, bp = el.get("melting_point"), el.get("boiling_point")
    if isinstance(bp, (int, float)) and bp < 25:
        return "Gas"
    if isinstance(mp, (int, float)):
        if mp > 25:
            return "Sólido"
        if isinstance(bp, (int, float)) and bp >= 25:
            return "Líquido"
    return "Desconocido"


def slot_text(el: dict, key: str, with_unit: bool) -> str:
    if not key:
        return ""
    value = el.get(key)
    if key == "phase":
        value = element_phase(el)
    text = repo.format_value(key, value, with_unit=with_unit)
    if key in ("electron_config", "electron_config_full") and text != "—":
        text = _CONF_RE.sub(lambda m: m.group(1) + m.group(2).translate(_SUP), text)
    if "× 10^" in text:
        base, exp = text.split("× 10^")
        text = f"{base}× 10{exp.translate(_SUP).replace('-', '⁻')}"
    return text


def slot_label(key: str, with_unit: bool) -> str:
    prop = PROP_BY_KEY.get(key)
    if prop is None:
        return ""
    if with_unit and prop.unit:
        return f"{prop.label} ({prop.unit})"
    return prop.label


# =========================================================================== contexto
class _Ctx:
    """Envoltorio del QPainter con fuentes en unidades lógicas."""

    def __init__(self, painter: QPainter, design: TableDesign):
        self.p = painter
        self.d = design
        dev = painter.device()
        self.dpi = float(dev.logicalDpiY()) if dev is not None else 96.0
        self._fonts: dict = {}

    def font(self, size: float, bold: bool = False, italic: bool = False) -> QFont:
        key = (round(size, 3), bold, italic)
        f = self._fonts.get(key)
        if f is None:
            f = QFont(self.d.font_family)
            f.setPointSizeF(max(size, 0.5) * 72.0 / self.dpi)
            f.setBold(bold)
            f.setItalic(italic)
            f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
            f.setKerning(True)
            self._fonts[key] = f
        return f

    def metrics(self, font: QFont) -> QFontMetricsF:
        return QFontMetricsF(font, self.p.device())

    def fit(self, text: str, size: float, max_w: float, bold=False, italic=False,
            min_ratio: float = 0.55) -> tuple[QFont, str, float]:
        """Fuente que hace entrar `text` en `max_w`: achica y, si no alcanza, elide."""
        f = self.font(size, bold, italic)
        if not text or max_w <= 0:
            return f, text, size
        tw = self.metrics(f).horizontalAdvance(text)
        if tw <= max_w:
            return f, text, size
        new = size * max_w / tw * 0.985
        if new >= size * min_ratio:
            return self.font(new, bold, italic), text, new
        new = size * min_ratio
        f = self.font(new, bold, italic)
        return f, self.metrics(f).elidedText(text, Qt.TextElideMode.ElideRight, max_w), new

    def text(self, rect: QRectF, text: str, size: float, color: QColor, align, bold=False,
             italic=False, min_ratio=0.55) -> float:
        """Dibuja texto ajustado al ancho de `rect`. Devuelve el ancho usado."""
        if not text:
            return 0.0
        f, t, _ = self.fit(text, size, rect.width(), bold, italic, min_ratio)
        self.p.setFont(f)
        self.p.setPen(color)
        self.p.drawText(rect, int(align) | int(Qt.TextFlag.TextDontClip), t)
        return self.metrics(f).horizontalAdvance(t)


# =========================================================================== colores
class _Colorizer:
    def __init__(self, d: TableDesign):
        self.d = d
        self.heat = [QColor(c) for c in (d.heat_colors if d.heat_three else
                                         [d.heat_colors[0], d.heat_colors[2]])]
        self.range = None
        if d.color_mode == "heatmap" and d.heat_prop:
            vals = [v for e in repo.load() if isinstance(v := e.get(d.heat_prop), (int, float))
                    and not isinstance(v, bool)]
            if d.heat_log:
                vals = [v for v in vals if v > 0]
            if vals:
                self.range = (min(vals), max(vals))

    def heat_t(self, v: float) -> float | None:
        if self.range is None:
            return None
        lo, hi = self.range
        if self.d.heat_log:
            if v <= 0:
                return 0.0
            lo, hi, v = math.log10(lo), math.log10(hi), math.log10(v)
        return 0.5 if hi == lo else (v - lo) / (hi - lo)

    def missing(self, el: dict) -> bool:
        if self.d.color_mode != "heatmap":
            return False
        v = self.d_value(el)
        return v is None or self.heat_t(v) is None

    def d_value(self, el: dict):
        v = el.get(self.d.heat_prop)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            return None
        return v

    def base(self, el: dict) -> QColor | None:
        d = self.d
        mode = d.color_mode
        if mode == "category":
            return QColor(d.category_colors.get(el.get("category") or "unknown",
                                                 d.category_colors.get("unknown", "#9e9e9e")))
        if mode == "heatmap":
            v = el.get(d.heat_prop)
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                return QColor(d.missing_color)
            t = self.heat_t(v)
            return QColor(d.missing_color) if t is None else gradient_color(self.heat, t)
        if mode == "block":
            return QColor(d.block_colors.get(el.get("block") or "", "#cfd6dd"))
        if mode == "phase":
            return QColor(d.phase_colors.get(element_phase(el), "#cfd6dd"))
        return None

    def style(self, base: QColor | None) -> tuple[QColor, QColor | None, float, QColor]:
        """(relleno, borde, grosor, texto) para un color base según el estilo."""
        d = self.d
        page = QColor(d.page_color)
        bw = d.border_width_mm * U
        neutral = QColor("#8a96a3")
        if base is None:
            fill, border = page, QColor(d.border_color)
            bw = max(bw, 0.2 * U)
        elif d.fill_style == "soft":
            fill = mix(base, QColor("#ffffff"), 0.74)
            border, bw = base.darker(115), max(bw, 0.35 * U)
        elif d.fill_style == "outline":
            fill = page
            border, bw = QColor(base), max(bw, 0.4 * U)
            while luminance(border) > 0.3:
                border = border.darker(115)
        else:
            fill = base
            border = base.darker(135)
        if d.border_mode == "color":
            border = QColor(d.border_color)
        elif d.border_mode == "none" and (base is not None and d.fill_style == "solid"):
            border = None
        if border is None and base is None:
            border = neutral
        text = auto_text_color(fill) if d.text_auto else QColor(d.text_color)
        return fill, border, bw, text


# =========================================================================== casilla
@dataclass
class _Line:
    key: str
    slot: object
    size: float
    y: float      # top relativo a la casilla
    h: float


def _cell_layout(d: TableDesign, w: float, h: float) -> dict:
    """Posiciones verticales de cada ranura dentro de una casilla de w×h."""
    pad_x = w * 0.075
    pad_y = h * 0.06
    inner_h = h - 2 * pad_y
    corner = 0.135 * h
    center = 0.34 * h
    under = 0.115 * h
    line = 0.104 * h
    lh = 1.18  # interlineado

    top_keys = [s for s in (d.tl, d.tr) if s.prop]
    top_size = max([corner * s.scale for s in top_keys], default=0.0)
    blocks = []  # (nombre, slot, size)
    if d.center.prop:
        blocks.append(("center", d.center, center * d.center.scale))
    if d.under.prop:
        blocks.append(("under", d.under, under * d.under.scale))
    lines = [(f"line{i}", s, line * s.scale) for i, s in enumerate(d.lines) if s.prop]

    def total(k: float) -> float:
        t = top_size * lh * k
        t += sum(sz * lh * k for _, _, sz in blocks)
        t += sum(sz * lh * k for _, _, sz in lines)
        return t

    k = 1.0
    if d.auto_size and lines:
        # Lo fijo (esquinas, centro, nombre) conserva su tamaño mientras las líneas
        # dejen un mínimo legible; el resto del alto se reparte entre las líneas
        # según su tamaño relativo.
        fixed = total(1.0) - sum(sz * lh for _, _, sz in lines)
        min_lines = inner_h * min(0.6, 0.12 + 0.02 * len(lines))
        kf = 1.0 if inner_h - fixed >= min_lines else max(0.05, (inner_h - min_lines) / fixed)
        top_size *= kf
        blocks = [(n, s_, sz * kf) for n, s_, sz in blocks]
        avail = inner_h - fixed * kf
        weight = sum(s_.scale for _, s_, _ in lines) or 1.0
        cap = 0.16 * h
        lines = [(n, s_, min(cap, avail * s_.scale / weight / lh)) for n, s_, _ in lines]
    else:
        need = total(1.0)
        if need > inner_h and need > 0:
            k = inner_h / need
    out: dict = {"pad_x": pad_x, "top": None, "items": []}
    y = pad_y
    if top_keys:
        out["top"] = (y, top_size * k)
        y += top_size * lh * k
    bottom = h - pad_y
    line_items = []
    yb = bottom
    for name, s, sz in reversed(lines):
        hh = sz * lh * k
        yb -= hh
        line_items.append(_Line(name, s, sz * k, yb, hh))
    line_items.reverse()
    block_h = sum(sz * lh * k for _, _, sz in blocks)
    free = (yb - y) - block_h
    # el bloque central va algo más cerca de arriba que del centro geométrico
    yc = y + max(0.0, free) * (0.42 if lines else 0.5)
    for name, s, sz in blocks:
        hh = sz * lh * k
        out["items"].append(_Line(name, s, sz * k, yc, hh))
        yc += hh
    out["items"].extend(line_items)
    return out


def _draw_labeled(ctx: _Ctx, row: QRectF, label: str, value: str, size: float, color: QColor,
                  soft: QColor, bold: bool, ratio: float) -> float:
    """Línea «etiqueta … valor»: la etiqueta a la izquierda, el valor a la derecha."""
    gap = size * 0.5
    f, v, _ = ctx.fit(value, size, row.width() * 0.75, bold, False, ratio)
    vw = ctx.metrics(f).horizontalAdvance(v)
    ctx.p.setFont(f)
    ctx.p.setPen(color)
    ctx.p.drawText(row, int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                   | int(Qt.TextFlag.TextDontClip), v)
    lab = QRectF(row.left(), row.top(), max(0.0, row.width() - vw - gap), row.height())
    lw = ctx.text(lab, label, size * 0.82, soft,
                  Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, False, min_ratio=ratio)
    return vw + lw + gap


def draw_cell(ctx: _Ctx, el: dict, rect: QRectF, colors: _Colorizer,
              fill_override: tuple | None = None) -> dict[str, QPointF]:
    """Dibuja una casilla y devuelve el anclaje (centro) de cada ranura usada."""
    d, p = ctx.d, ctx.p
    fill, border, bw, text = fill_override or colors.style(colors.base(el))
    w, h = rect.width(), rect.height()
    radius = d.corner_radius * w
    r = rect.adjusted(bw / 2, bw / 2, -bw / 2, -bw / 2) if border is not None else rect
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    if fill_override is None and colors.missing(el):
        fill = QColor(d.missing_color)
        border = fill.darker(150)
        bw = max(bw, 0.25 * U)
        text = auto_text_color(fill) if d.text_auto else text
        pen = QPen(border, bw)
        pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
    else:
        p.setPen(QPen(border, bw) if border is not None else Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawPath(path)

    lay = _cell_layout(d, w, h)
    pad = lay["pad_x"] + (bw * 0.5 if border is not None else 0)
    x0, inner_w = rect.left() + pad, w - 2 * pad
    soft = QColor(text)
    soft.setAlphaF(0.82)
    anchors: dict[str, QPointF] = {}
    if lay["top"] is not None:
        ty, ts = lay["top"]
        row = QRectF(x0, rect.top() + ty, inner_w, ts * 1.18)
        used = 0.0
        if d.tl.prop:
            used = ctx.text(row, slot_text(el, d.tl.prop, d.tl.unit), ts * d.tl.scale / max(
                d.tl.scale, d.tr.scale if d.tr.prop else 0), text,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, d.tl.bold)
            anchors["tl"] = QPointF(x0 + used / 2, row.center().y())
        if d.tr.prop:
            gap = inner_w * 0.06 if used else 0
            rr = QRectF(x0 + used + gap, row.top(), inner_w - used - gap, row.height())
            size = ts * d.tr.scale / max(d.tr.scale, d.tl.scale if d.tl.prop else 0)
            uw = ctx.text(rr, slot_text(el, d.tr.prop, d.tr.unit), size, soft,
                          Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, d.tr.bold)
            anchors["tr"] = QPointF(rr.right() - uw / 2, row.center().y())
    for it in lay["items"]:
        row = QRectF(x0, rect.top() + it.y, inner_w, it.h)
        color = text if it.key in ("center", "under") or it.slot.bold else soft
        ratio = 0.7 if it.key == "center" else (0.2 if d.fit_text else 0.5)
        value = slot_text(el, it.slot.prop, it.slot.unit)
        if it.slot.label and it.key.startswith("line"):
            uw = _draw_labeled(ctx, row, PROP_BY_KEY[it.slot.prop].short, value, it.size,
                               color, soft, it.slot.bold, ratio)
        else:
            uw = ctx.text(row, value, it.size, color,
                          Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, it.slot.bold,
                          min_ratio=ratio)
        anchors[it.key] = QPointF(row.center().x(), row.center().y())
        anchors[it.key + "_w"] = QPointF(uw, 0)
    return anchors


# =========================================================================== grilla
@dataclass
class _Grid:
    ncols: int
    w: float
    h: float
    sp: float
    x0: float          # borde izquierdo de la columna 1
    y0: float          # borde superior de la fila 1
    f_gap: float
    inline: bool

    def col_x(self, c: float) -> float:
        return self.x0 + (c - 1) * (self.w + self.sp)

    def row_y(self, r: float) -> float:
        if r <= 7.5 or self.inline:
            return self.y0 + (r - 1) * (self.h + self.sp)
        return self.y0 + 7 * (self.h + self.sp) + self.f_gap + (r - 9) * (self.h + self.sp)

    def cell(self, c: float, r: float) -> QRectF:
        return QRectF(self.col_x(c), self.row_y(r), self.w, self.h)

    def span(self, c1: float, r1: float, c2: float, r2: float) -> QRectF:
        a, b = self.cell(c1, r1), self.cell(c2, r2)
        return QRectF(a.topLeft(), b.bottomRight())


def element_pos(el: dict, inline: bool) -> tuple[int, int]:
    x, y = el["xpos"], el["ypos"]
    if not inline:
        return x, y
    if y >= 9:
        return x, y - 3          # lantánidos → fila 6, actínidos → fila 7
    return (x + 14 if x >= 3 else x), y


def _grid_metrics(d: TableDesign):
    inline = d.f_block == "inline"
    ncols = 32 if inline else 18
    rows = 7 if inline else 9
    return inline, ncols, rows


def _fit_grid(d: TableDesign, area: QRectF) -> _Grid:
    inline, ncols, rows = _grid_metrics(d)
    a = d.cell_aspect
    s = d.spacing
    f_gap_k = 0.0 if inline else 0.42   # en altos de casilla
    gn_k = 0.32 if d.show_group_numbers else 0.0   # banda de números de grupo (× h)
    pn_k = 0.38 if d.show_period_numbers else 0.0  # columna de períodos (× w)
    # ancho total = w*(pn + ncols + (ncols-1)*s); alto = h*(gn + rows + f_gap) + (rows-1)*s*w
    units_w = pn_k + ncols + (ncols - 1) * s
    w_by_w = area.width() / units_w
    units_h = a * (gn_k + rows + f_gap_k) + (rows - 1 - (0 if inline else 1)) * s
    w_by_h = area.height() / units_h
    w = min(w_by_w, w_by_h)
    h = w * a
    tot_w = w * units_w
    tot_h = w * units_h
    left = area.left() + (area.width() - tot_w) / 2
    top = area.top() + max(0.0, area.height() - tot_h) * 0.3
    return _Grid(ncols, w, h, s * w, left + pn_k * w, top + gn_k * h, f_gap_k * h, inline)


# =========================================================================== marco ornamental
ORNAMENT_SLICE = 120        # px de la imagen (512) que ocupa cada esquina con su filigrana
_ornament_cache: dict[str, QImage] = {}


def _ornament_image(color: QColor) -> QImage | None:
    """`marco.png` (el de «Acerca de») teñido del color pedido; None si falta la imagen."""
    key = color.name()
    if key not in _ornament_cache:
        import sys
        from pathlib import Path

        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        img = QImage(str(base / "mendeleev_app" / "ui" / "assets" / "pergamino" / "marco.png"))
        if img.isNull():
            return None
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        p = QPainter(img)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(img.rect(), color)
        p.end()
        _ornament_cache[key] = img
    return _ornament_cache[key]


def _paint_ornament(p: QPainter, rect: QRectF, color: QColor, corner: float) -> bool:
    """Marco en 9 partes: esquinas enteras, bordes estirados. Devuelve False si no hay imagen."""
    img = _ornament_image(color)
    if img is None:
        return False
    sw, sh, c = img.width(), img.height(), ORNAMENT_SLICE
    xs_src = (0, c, sw - c, sw)
    ys_src = (0, c, sh - c, sh)
    xs = (rect.left(), rect.left() + corner, rect.right() - corner, rect.right())
    ys = (rect.top(), rect.top() + corner, rect.bottom() - corner, rect.bottom())
    for i in range(3):
        for j in range(3):
            if i == 1 and j == 1:
                continue    # el centro es papel en blanco
            p.drawImage(QRectF(xs[i], ys[j], xs[i + 1] - xs[i], ys[j + 1] - ys[j]), img,
                        QRectF(xs_src[i], ys_src[j], xs_src[i + 1] - xs_src[i], ys_src[j + 1] - ys_src[j]))
    return True


# =========================================================================== render
def render(design: TableDesign, painter: QPainter, target: QRectF) -> None:
    """Dibuja la hoja completa de `design` dentro de `target` (coords del dispositivo)."""
    d = design
    pw, ph = page_size_units(d)
    painter.save()
    s = min(target.width() / pw, target.height() / ph)
    painter.translate(target.left() + (target.width() - pw * s) / 2,
                      target.top() + (target.height() - ph * s) / 2)
    painter.scale(s, s)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                           | QPainter.RenderHint.SmoothPixmapTransform)
    ctx = _Ctx(painter, d)
    colors = _Colorizer(d)

    painter.fillRect(QRectF(0, 0, pw, ph), QColor(d.page_color))
    m = d.margin_mm * U
    area = QRectF(m, m, pw - 2 * m, ph - 2 * m)
    title_c = QColor(d.title_color)
    muted = mix(title_c, QColor(d.page_color), 0.45)

    base = min(pw, ph)
    if d.ornament:
        corner = base * 0.075
        if _paint_ornament(painter, QRectF(area), title_c, corner):
            # la tabla no pisa las esquinas con filigrana
            k = corner * 0.62
            area.adjust(k, k, -k, -k)

    # Encabezado
    if d.title:
        ts = base * 0.034
        r = QRectF(area.left(), area.top(), area.width(), ts * 1.3)
        ctx.text(r, d.title, ts, title_c, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                 bold=True)
        area.setTop(r.bottom() + ts * 0.1)
    if d.subtitle:
        ss = base * 0.016
        r = QRectF(area.left(), area.top(), area.width(), ss * 1.35)
        ctx.text(r, d.subtitle, ss, muted, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        area.setTop(r.bottom())
    if d.title or d.subtitle:
        area.setTop(area.top() + base * 0.012)
    if d.footer:
        fs = base * 0.012
        r = QRectF(area.left(), area.bottom() - fs * 1.4, area.width(), fs * 1.4)
        ctx.text(r, d.footer, fs, muted, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        area.setBottom(r.top() - base * 0.006)

    # Leyenda fuera de la tabla
    legend_on = d.show_legend and (d.show_sample or d.color_mode != "none")
    legend_rect = None
    if legend_on and d.legend_position == "bottom":
        lh = area.height() * 0.2
        legend_rect = QRectF(area.left(), area.bottom() - lh, area.width(), lh)
        area.setBottom(legend_rect.top() - area.height() * 0.025)
    elif legend_on and d.legend_position == "right":
        lw = area.width() * 0.2
        legend_rect = QRectF(area.right() - lw, area.top(), lw, area.height())
        area.setRight(legend_rect.left() - area.width() * 0.015)

    g = _fit_grid(d, area)
    if legend_rect is not None:
        # pegar la leyenda a la tabla real (no al área disponible)
        if d.legend_position == "bottom":
            top = g.row_y(10 if not g.inline else 7) + g.h + g.h * 0.25
            legend_rect = QRectF(g.col_x(1), top, g.col_x(g.ncols) + g.w - g.col_x(1),
                                 min(legend_rect.bottom() - top, g.h * 1.8))
        else:
            legend_rect = QRectF(g.col_x(g.ncols) + g.w + g.w * 0.45, g.row_y(1), legend_rect.width(),
                                 g.row_y(10 if not g.inline else 7) + g.h - g.row_y(1))

    _draw_table(ctx, g, colors)
    if legend_on:
        if d.legend_position == "inset":
            last = 12 if not g.inline else 26
            rr = g.span(3, 1, last, 3)
            gn_room = g.h * 0.36 if d.show_group_numbers else g.h * 0.12
            rr.setBottom(rr.bottom() - gn_room)
            rr.adjust(g.w * 0.25, 0, -g.w * 0.25, 0)
            _draw_legend(ctx, g, colors, rr)
        elif legend_rect is not None:
            _draw_legend(ctx, g, colors, legend_rect)
    painter.restore()


def _draw_table(ctx: _Ctx, g: _Grid, colors: _Colorizer) -> None:
    d, p = ctx.d, ctx.p
    els = repo.load()
    gray = mix(QColor(d.title_color), QColor(d.page_color), 0.5)
    pos = {e["z"]: element_pos(e, g.inline) for e in els}

    for e in els:
        c, r = pos[e["z"]]
        draw_cell(ctx, e, g.cell(c, r), colors)

    small = g.h * 0.13
    # Números de grupo: encima del elemento más alto de cada columna
    if d.show_group_numbers:
        top_of: dict[int, tuple[int, int]] = {}
        for e in els:
            c, r = pos[e["z"]]
            if e.get("group") and e["ypos"] <= 7 and (c not in top_of or r < top_of[c][0]):
                top_of[c] = (r, e["group"])
        for c, (r, grp) in top_of.items():
            y = g.row_y(r) - g.h * 0.3 - (g.sp if r > 1 else 0) * 0.3
            ctx.text(QRectF(g.col_x(c), y, g.w, g.h * 0.28), str(grp), small, gray,
                     Qt.AlignmentFlag.AlignCenter, bold=True)
    if d.show_period_numbers:
        pw = g.w * 0.3
        for r in range(1, 8):
            rr = QRectF(g.x0 - pw - g.w * 0.06, g.row_y(r), pw, g.h)
            ctx.text(rr, str(r), small, gray, Qt.AlignmentFlag.AlignCenter, bold=True)

    if not g.inline:
        lab = g.h * 0.12
        for row, text in ((9, "Lantánidos"), (10, "Actínidos")):
            rr = QRectF(g.col_x(1), g.row_y(row), g.col_x(3) - g.sp - g.col_x(1) - g.w * 0.12, g.h)
            ctx.text(rr, text, lab, gray, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                     italic=True)
        if d.show_placeholders:
            for row, cat, txt, rng in ((6, "lanthanide", "La–Lu", "57–71"),
                                       (7, "actinide", "Ac–Lr", "89–103")):
                rect = g.cell(3, row)
                base = colors.base({"category": cat}) if d.color_mode == "category" else None
                fill, border, bw, tcol = colors.style(base)
                fill = (mix(fill, QColor(d.page_color), 0.45) if base is not None
                        else mix(QColor(d.title_color), QColor(d.page_color), 0.93))
                tcol = auto_text_color(fill) if d.text_auto else tcol
                path = QPainterPath()
                rad = d.corner_radius * g.w
                path.addRoundedRect(rect.adjusted(bw / 2, bw / 2, -bw / 2, -bw / 2), rad, rad)
                pen = QPen(border if border is not None else gray, bw)
                pen.setStyle(Qt.PenStyle.DashLine)
                p.setPen(pen)
                p.setBrush(fill)
                p.drawPath(path)
                ctx.text(QRectF(rect.left(), rect.top() + g.h * 0.28, g.w, g.h * 0.22), rng, g.h * 0.15,
                         tcol, Qt.AlignmentFlag.AlignCenter, bold=True)
                ctx.text(QRectF(rect.left(), rect.top() + g.h * 0.52, g.w, g.h * 0.2), txt, g.h * 0.13,
                         tcol, Qt.AlignmentFlag.AlignCenter)


# =========================================================================== leyenda
def _legend_items(ctx: _Ctx, colors: _Colorizer) -> list[tuple[str, QColor | None]]:
    d = ctx.d
    if d.color_mode == "category":
        return [(label, QColor(d.category_colors.get(k, "#9e9e9e"))) for k, label in CATEGORIES.items()]
    if d.color_mode == "block":
        return [(BLOCK_LABELS[k], QColor(d.block_colors.get(k, "#9e9e9e"))) for k in "spdf"]
    if d.color_mode == "phase":
        return [(k, QColor(v)) for k, v in d.phase_colors.items()]
    return []


def _draw_legend(ctx: _Ctx, g: _Grid, colors: _Colorizer, rect: QRectF) -> None:
    d = ctx.d
    horizontal = rect.width() > rect.height() * 1.6
    has_swatches = d.color_mode != "none"
    sample_rect = swatch_rect = None
    if d.show_sample and has_swatches:
        if horizontal:
            sw = min(rect.width() * 0.6, _sample_width(ctx, g, rect.height()))
            sample_rect = QRectF(rect.left(), rect.top(), sw, rect.height())
            swatch_rect = QRectF(sample_rect.right() + g.w * 0.4, rect.top(),
                                 rect.right() - sample_rect.right() - g.w * 0.4, rect.height())
        else:
            sh = min(rect.height() * 0.45, g.h * 2.6)
            sample_rect = QRectF(rect.left(), rect.top(), rect.width(), sh)
            swatch_rect = QRectF(rect.left(), sample_rect.bottom() + g.h * 0.4, rect.width(),
                                 rect.height() - sh - g.h * 0.4)
    elif d.show_sample:
        sample_rect = rect
    elif has_swatches:
        swatch_rect = rect
    if sample_rect is not None:
        _draw_sample(ctx, g, colors, sample_rect)
    if swatch_rect is not None and swatch_rect.width() > 0 and swatch_rect.height() > 0:
        if d.color_mode == "heatmap":
            _draw_gradient_legend(ctx, g, colors, swatch_rect)
        else:
            _draw_swatches(ctx, g, colors, swatch_rect)


_SAMPLE_MAX_LINES = 7


def _sample_slots(d: TableDesign) -> list[tuple[str, str]]:
    out = []
    for name, slot in (("tl", d.tl), ("center", d.center), ("tr", d.tr), ("under", d.under)):
        if slot.prop:
            out.append((name, slot_label(slot.prop, slot.unit)))
    shown = [(i, s) for i, s in enumerate(d.lines) if s.prop]
    if len(shown) > _SAMPLE_MAX_LINES:   # con muchas líneas las llamadas no entran: se resume
        first = shown[: _SAMPLE_MAX_LINES - 1]
        rest = len(shown) - len(first)
        out += [(f"line{i}", slot_label(s.prop, s.unit)) for i, s in first]
        out.append((f"line{shown[len(first)][0]}", f"+ {rest} datos más"))
        return out
    out += [(f"line{i}", slot_label(s.prop, s.unit)) for i, s in shown]
    return out


def _sample_width(ctx: _Ctx, g: _Grid, height: float) -> float:
    cell_w = height / ctx.d.cell_aspect
    fm = ctx.metrics(ctx.font(g.h * 0.118))
    natural = max([fm.horizontalAdvance(t) for _, t in _sample_slots(ctx.d)], default=g.w)
    return cell_w + 2 * min(max(g.w * 1.2, natural + g.w * 0.35), g.w * 2.8)


def _draw_sample(ctx: _Ctx, g: _Grid, colors: _Colorizer, rect: QRectF) -> None:
    d, p = ctx.d, ctx.p
    el = repo.by_z(min(118, max(1, int(d.sample_z))))
    labels = _sample_slots(d)
    left_names = {"tl", "center"}
    lab_size = g.h * 0.118
    fm = ctx.metrics(ctx.font(lab_size))
    natural = max([fm.horizontalAdvance(t) for _, t in labels], default=g.w)
    label_w = min(max(g.w * 1.2, natural + g.w * 0.35), g.w * 2.8, rect.width() * 0.34)
    cell_h = min(rect.height(), (rect.width() - 2 * label_w) * d.cell_aspect)
    if cell_h < g.h * 1.2:   # muy angosto: sin etiquetas a la izquierda
        left_names = set()
        cell_h = min(rect.height(), (rect.width() - label_w) * d.cell_aspect)
    cell_w = cell_h / d.cell_aspect
    has_left = bool(left_names & {n for n, _ in labels})
    total = cell_w + label_w * (2 if has_left else 1) + g.w * 0.3
    x = rect.left() + max(0.0, (rect.width() - total) / 2) + (label_w if has_left else 0)
    cell = QRectF(x, rect.top() + (rect.height() - cell_h) / 2, cell_w, cell_h)
    anchors = draw_cell(ctx, el, cell, colors)
    line_c = mix(QColor(d.title_color), QColor(d.page_color), 0.35)
    text_c = mix(QColor(d.title_color), QColor(d.page_color), 0.15)
    pen = QPen(line_c, g.w * 0.012)
    gap = g.w * 0.12
    used_y: dict[str, list[float]] = {"l": [], "r": []}
    for name, label in labels:
        a = anchors.get(name)
        if a is None:
            continue
        side = "l" if name in left_names else "r"
        y = a.y()
        for prev in used_y[side]:   # evitar etiquetas encimadas
            if abs(prev - y) < lab_size * 1.15:
                y = prev + lab_size * 1.15
        used_y[side].append(y)
        half = (anchors.get(name + "_w", QPointF(0, 0)).x()) / 2
        if name in ("tl", "tr"):
            half = 0
        if side == "l":
            start = QPointF((a.x() - half - g.w * 0.03) if name == "center" else cell.left() + g.w * 0.02, a.y())
            end_x = cell.left() - gap
            tr = QRectF(cell.left() - gap - label_w, y - lab_size, label_w - g.w * 0.08, lab_size * 2)
            align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            text_x = end_x - g.w * 0.06
        else:
            start = QPointF(cell.right() - g.w * 0.02 if name == "tr" else min(a.x() + half + g.w * 0.03,
                                                                                cell.right()), a.y())
            end_x = cell.right() + gap
            tr = QRectF(end_x + g.w * 0.06, y - lab_size, label_w - g.w * 0.08, lab_size * 2)
            align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            text_x = end_x
        p.setPen(pen)
        dot = g.w * 0.022
        p.setBrush(line_c)
        p.drawEllipse(start, dot, dot)
        mid = QPointF(end_x - (gap * 0.45 if side == "r" else -gap * 0.45), y)
        p.drawPolyline([start, QPointF(mid.x(), a.y()), QPointF(mid.x(), y), QPointF(text_x, y)])
        ctx.text(tr, label, lab_size, text_c, align, min_ratio=0.6)


def _draw_swatches(ctx: _Ctx, g: _Grid, colors: _Colorizer, rect: QRectF) -> None:
    items = _legend_items(ctx, colors)
    if not items:
        return
    d, p = ctx.d, ctx.p
    n = len(items)
    item_h = g.h * 0.3
    rows = max(1, min(n, int(rect.height() // item_h)))
    cols = math.ceil(n / rows)
    rows = math.ceil(n / cols)
    col_w = rect.width() / cols
    item_h = min(item_h * 1.25, rect.height() / rows)
    top = rect.top() + (rect.height() - rows * item_h) / 2
    sw = min(item_h * 0.72, g.w * 0.28)
    text_c = mix(QColor(d.title_color), QColor(d.page_color), 0.1)
    for i, (label, base) in enumerate(items):
        c, r = divmod(i, rows)
        x = rect.left() + c * col_w
        y = top + r * item_h
        fill, border, bw, _ = colors.style(base)
        box = QRectF(x, y + (item_h - sw) / 2, sw, sw)
        rad = d.corner_radius * sw * 1.2
        p.setPen(QPen(border, min(bw, sw * 0.12)) if border is not None else Qt.PenStyle.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(box.adjusted(bw / 4, bw / 4, -bw / 4, -bw / 4), rad, rad)
        ctx.text(QRectF(box.right() + sw * 0.45, y, col_w - sw * 1.6, item_h), label, g.h * 0.115,
                 text_c, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, min_ratio=0.7)


def _draw_gradient_legend(ctx: _Ctx, g: _Grid, colors: _Colorizer, rect: QRectF) -> None:
    d, p = ctx.d, ctx.p
    prop = PROP_BY_KEY.get(d.heat_prop)
    if prop is None:
        return
    text_c = mix(QColor(d.title_color), QColor(d.page_color), 0.1)
    lab = g.h * 0.12
    title = prop.label + (f" ({prop.unit})" if prop.unit else "")
    if d.heat_log:
        title += " · escala logarítmica"
    bar_h = min(g.h * 0.24, rect.height() * 0.22)
    block_h = lab * 1.5 + bar_h + lab * 1.6 + lab * 1.6
    top = rect.top() + max(0.0, (rect.height() - block_h) / 2)
    ctx.text(QRectF(rect.left(), top, rect.width(), lab * 1.4), title, lab * 1.05, text_c,
             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, bold=True)
    bar = QRectF(rect.left(), top + lab * 1.6, rect.width(), bar_h)
    grad = QLinearGradient(bar.topLeft(), bar.topRight())
    steps = 24
    for i in range(steps + 1):
        t = i / steps
        grad.setColorAt(t, gradient_color(colors.heat, t))
    p.setPen(QPen(mix(text_c, QColor(d.page_color), 0.6), g.w * 0.01))
    p.setBrush(QBrush(grad))
    rad = min(bar_h / 2, d.corner_radius * g.w)
    p.drawRoundedRect(bar, rad, rad)
    if colors.range is not None:
        lo, hi = colors.range
        ticks = [(0.0, lo), (1.0, hi)]
        if d.heat_log and lo > 0:
            ticks.insert(1, (0.5, 10 ** ((math.log10(lo) + math.log10(hi)) / 2)))
        else:
            ticks.insert(1, (0.5, (lo + hi) / 2))
        for t, v in ticks:
            x = bar.left() + t * bar.width()
            p.drawLine(QPointF(x, bar.bottom()), QPointF(x, bar.bottom() + lab * 0.35))
            align = (Qt.AlignmentFlag.AlignLeft if t == 0 else Qt.AlignmentFlag.AlignRight if t == 1
                     else Qt.AlignmentFlag.AlignHCenter)
            tw = rect.width() * 0.32
            rx = x if t == 0 else x - tw if t == 1 else x - tw / 2
            ctx.text(QRectF(rx, bar.bottom() + lab * 0.4, tw, lab * 1.3),
                     repo.format_value(d.heat_prop, round(v, 6) if not isinstance(v, int) else v,
                                       with_unit=False),
                     lab, text_c, align | Qt.AlignmentFlag.AlignVCenter)
    # "sin dato"
    y = bar.bottom() + lab * 1.9
    sw = lab * 1.1
    box = QRectF(rect.left(), y + (lab * 1.4 - sw) / 2, sw, sw)
    mpen = QPen(QColor(d.missing_color).darker(150), g.w * 0.012)
    mpen.setStyle(Qt.PenStyle.DashLine)
    p.setPen(mpen)
    p.setBrush(QColor(d.missing_color))
    p.drawRoundedRect(box, sw * 0.2, sw * 0.2)
    ctx.text(QRectF(box.right() + sw * 0.5, y, rect.width() * 0.6, lab * 1.4), "Sin dato", lab * 0.95,
             text_c, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


# =========================================================================== salidas
def render_image(design: TableDesign, dpi: int = 300) -> QImage:
    """Hoja completa como QImage a `dpi`."""
    wmm, hmm = design.page_mm()
    w = max(1, round(wmm / 25.4 * dpi))
    h = max(1, round(hmm / 25.4 * dpi))
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    dpm = round(dpi / 0.0254)
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)
    img.fill(QColor(design.page_color))
    painter = QPainter(img)
    render(design, painter, QRectF(0, 0, w, h))
    painter.end()
    return img


def export_png(design: TableDesign, path: str, dpi: int = 300) -> bool:
    return render_image(design, dpi).save(path, "PNG")


def export_pdf(design: TableDesign, path: str) -> bool:
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter

    writer = QPdfWriter(path)
    writer.setResolution(1200)
    writer.setCreator("Mendeleev")
    writer.setTitle(design.title or design.name)
    wmm, hmm = design.page_mm()
    size = QPageSize(QSizeF(min(wmm, hmm), max(wmm, hmm)), QPageSize.Unit.Millimeter, design.page_size)
    orient = QPageLayout.Orientation.Landscape if design.landscape else QPageLayout.Orientation.Portrait
    writer.setPageLayout(QPageLayout(size, orient, QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter))
    painter = QPainter(writer)
    if not painter.isActive():
        return False
    render(design, painter, QRectF(0, 0, writer.width(), writer.height()))
    painter.end()
    return True


def svg_available() -> bool:
    try:
        from PySide6.QtSvg import QSvgGenerator  # noqa: F401
        return True
    except ImportError:
        return False


def export_svg(design: TableDesign, path: str) -> bool:
    from PySide6.QtCore import QSize
    from PySide6.QtSvg import QSvgGenerator

    wmm, hmm = design.page_mm()
    dpi = 96
    w, h = round(wmm / 25.4 * dpi), round(hmm / 25.4 * dpi)
    gen = QSvgGenerator()
    gen.setFileName(path)
    gen.setSize(QSize(w, h))
    gen.setViewBox(QRectF(0, 0, w, h))
    gen.setResolution(dpi)
    gen.setTitle(design.title or design.name)
    gen.setDescription("Generado con Mendeleev")
    painter = QPainter(gen)
    render(design, painter, QRectF(0, 0, w, h))
    painter.end()
    return True
