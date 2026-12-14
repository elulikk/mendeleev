"""Tabla periódica interactiva, pintada entera con QPainter en un solo widget.

La capa estática (casillas, cabeceras, leyenda) se cachea en un QPixmap y solo
se regenera al cambiar tamaño, modo, propiedad o tema. Hover, selección,
comparación y atenuado se dibujan encima en cada frame: barato y fluido.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, QSizeF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..core import repository as repo
from ..core import standing
from ..core import temperature as temp
from ..core.schema import CATEGORIES, PROP_BY_KEY
from . import lamina
from . import theme as th

# Filas visuales: 1-7 normales, 9 y 10 (lantánidos/actínidos) tras un espacio.
GAP_ROWS = 0.38       # espacio entre el período 7 y la fila de lantánidos
LEFT_MARGIN = 0.42    # columna de números de período (en casillas)
TOP_MARGIN = 0.10
LEGEND_STRIP = 0.95   # alto de la franja de la leyenda debajo de los actínidos (en casillas)

CATEGORY_ORDER = tuple(CATEGORIES)
LINE_ASPECT = 0.14    # alto extra de la casilla por cada dato más allá del primero
MAX_ASPECT = 2.3


def _row_offset(ypos: int) -> float:
    """Fila visual (desde 0) para un ypos del dataset."""
    if ypos <= 7:
        return ypos - 1
    return ypos - 2 + GAP_ROWS  # 9 -> 7+gap, 10 -> 8+gap


class PeriodicTable(QWidget):
    elementSelected = Signal(int)       # clic / teclado
    compareToggled = Signal(int)        # Ctrl+clic / espacio
    hoverChanged = Signal(int)          # 0 = ninguno
    elementActivated = Signal(int)      # doble clic (abre la vista 3D)
    elementClicked = Signal(int)        # clic simple sobre una casilla (aunque ya estuviera elegida)
    backgroundClicked = Signal()        # clic en una zona sin casilla

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(560, 340)
        self.drag_enabled = False      # con el laboratorio abierto, las casillas se arrastran hacia él
        self._press: tuple[QPointF, int] | None = None

        self._els = repo.load()
        self._mode = "category"            # "category" | "heat" | "temp"
        self._heat_key = "electronegativity"
        self._log = False
        self._range: tuple[float, float] | None = None
        self._cell_keys: tuple[str, ...] = ("auto",)   # datos que se ven en la casilla (ver set_cell_keys)
        self._asp_want = 1.0                           # alto / ancho que piden los datos
        self._asp = 1.0                                # el que se usa de verdad (depende de la ventana)
        self._selected = 0
        self._compare: list[int] = []
        self._hover = 0
        self._explain_cache: tuple[tuple, QPixmap] | None = None
        self._hl: tuple[str, object] | None = None   # ("group"|"period"|"category", valor)
        self._hl_set: frozenset[int] = frozenset()
        self._dim = 0.0
        self._span: tuple[float, float] | None = None   # tramo elegido en la barra del mapa de calor (0 a 1)
        self._span_anchor: float | None = None          # punta fija mientras se arrastra
        self._span_press: tuple[float, bool] | None = None   # (x donde se apretó, ¿ya se arrastró?)
        self._cache: QPixmap | None = None
        self._temp_k = 298.15
        self._states: dict[int, str] = temp.states_at(self._temp_k)

        self._rects: dict[int, QRectF] = {}
        self._hit_extra: list[tuple[QRectF, tuple[str, object]]] = []  # cabeceras, leyenda, placeholders
        self._s = 40.0
        self._legend_rect = QRectF()
        self._grad_rect = QRectF()
        self._explain_rect = QRectF()
        self._show_legend = True     # leyenda de colores arriba al centro
        self._show_explain = True    # casilla explicada (solo con la lámina)
        self._legend_below = True    # leyenda en su franja, abajo (si no, en el hueco de arriba)
        self._title_rect = QRectF()  # título de la leyenda de estado / mapa de calor
        self._title_align = Qt.AlignLeft | Qt.AlignVCenter
        self._missing_pt = QPointF() # muestra de «sin dato» del mapa de calor

        self._anim = QVariantAnimation(self, duration=160, easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_dim)
        th.manager().changed.connect(lambda _t: self.invalidate())
        self._resizing = False
        self._resize_timer = QTimer(self, singleShot=True, interval=80, timeout=self._end_resize)

    # ---------------------------------------------------------------- API
    def sizeHint(self) -> QSize:
        return QSize(1000, 600)

    def set_mode(self, mode: str) -> None:
        if mode != self._mode:
            self.clear_span()
            self._mode = mode
            if self._rects:
                self._layout()  # los blancos de hover dependen del modo
            self.invalidate()

    def set_temperature(self, t_k: float) -> None:
        """Cambia la temperatura (K). Solo repinta la tabla si algún elemento cambió de estado."""
        self._temp_k = t_k
        new = temp.states_at(t_k)
        if new == self._states:
            return
        self._states = new
        if self._hl and self._hl[0] == "phase":
            self._hl_set = frozenset(z for z, s in new.items() if s == self._hl[1])
        if self._mode == "temp":
            self.invalidate()

    def states(self) -> dict[int, str]:
        return self._states

    def mode(self) -> str:
        return self._mode

    def set_heat_key(self, key: str, log: bool | None = None) -> None:
        self.clear_span()
        self._heat_key = key
        self._range = repo.numeric_range(key)
        if log is None:
            log = self.suggest_log(key)
        self._log = log
        self.invalidate()

    def heat_key(self) -> str:
        return self._heat_key

    def set_log(self, on: bool) -> None:
        self.clear_span()
        self._log = on
        self.invalidate()

    @staticmethod
    def suggest_log(key: str) -> bool:
        return standing.suggest_log(key)

    def set_value_key(self, key: str) -> None:
        self.set_cell_keys([key])

    def set_cell_keys(self, keys) -> None:
        """Datos de la casilla, en orden. «auto» = el dato según el modo; vacío = ninguno."""
        keys = tuple(k for k in keys if k and k != "none")
        if keys != self._cell_keys:
            self._cell_keys = keys
            self._asp_want = lamina.ASPECT if self.is_lamina() else self._aspect_for(len(keys))
            if self._rects:
                self._layout()
            self.invalidate()

    def cell_keys(self) -> tuple[str, ...]:
        return self._cell_keys

    def set_overlays(self, *, legend: bool | None = None, explain: bool | None = None,
                     below: bool | None = None) -> None:
        """Muestra u oculta la leyenda y la casilla explicada, y elige dónde va la leyenda."""
        if below is not None:
            self._legend_below = below
        if legend is not None:
            self._show_legend = legend
            if not legend:
                self.clear_span()    # sin barra a la vista no habría cómo sacar el filtro
        if explain is not None:
            self._show_explain = explain
        if self._rects:
            self._layout()
        self.invalidate()

    def overlays(self) -> tuple[bool, bool]:
        return self._show_legend, self._show_explain

    def _strip_units(self) -> float:
        return LEGEND_STRIP if self._show_legend and self._legend_below else 0.0

    def is_lamina(self) -> bool:
        """Casilla con la disposición de las láminas escolares (ver ui/lamina.py)."""
        return "lamina" in self._cell_keys

    @staticmethod
    def _aspect_for(n: int) -> float:
        """Más datos → casilla más alta (hasta un tope); pasado el tope, las líneas se achican."""
        return min(MAX_ASPECT, 1.0 + LINE_ASPECT * max(0, n - 1))

    def select(self, z: int, *, emit: bool = True) -> None:
        if not 1 <= z <= len(self._els):
            return
        self._selected = z
        self.update()
        if emit:
            self.elementSelected.emit(z)

    def selected(self) -> int:
        return self._selected

    def cell_rect(self, z: int) -> QRectF:
        """Rectángulo de la casilla en coordenadas de la tabla (vacío si todavía no se dispuso)."""
        if not self._rects:
            self._layout()
        return QRectF(self._rects.get(z, QRectF()))

    def set_compare(self, zs: list[int]) -> None:
        self._compare = list(zs)
        self.update()

    def set_highlight(self, kind: str | None, value=None) -> None:
        new = (kind, value) if kind else None
        if new == self._hl:
            return
        self._hl = new
        if new:
            self._hl_set = frozenset(e["z"] for e in self._els if self._in_highlight(e, kind, value))
        self._anim.stop()
        self._anim.setStartValue(self._dim)
        self._anim.setEndValue(1.0 if new else 0.0)
        self._anim.start()

    def set_span(self, a: float, b: float) -> None:
        """Deja resaltados solo los elementos cuyo valor cae en ese tramo de la barra (0 a 1)."""
        a, b = sorted((max(0.0, min(1.0, a)), max(0.0, min(1.0, b))))
        self._span = (a, b)
        self.set_highlight("span", self._span)
        self.update()

    def clear_span(self) -> bool:
        """Saca el filtro de la barra. Devuelve si había uno."""
        had = self._span is not None
        self._span = self._span_anchor = self._span_press = None
        if had:
            self.set_highlight(None)
            self.update()
        return had

    def span(self) -> tuple[float, float] | None:
        return self._span

    def _rest_highlight(self) -> tuple:
        """Lo que queda resaltado cuando el mouse no está sobre una cabecera."""
        return ("span", self._span) if self._span else (None, None)

    def invalidate(self) -> None:
        self._cache = None
        self.update()

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _matches(e: dict, kind: str, value) -> bool:
        if kind == "category":
            return e.get("category") == value
        if kind == "group":
            return e.get("group") == value and e.get("ypos", 0) <= 7
        if kind == "period":
            return e.get("period") == value
        return False

    def _in_highlight(self, e: dict, kind: str, value) -> bool:
        if kind == "phase":
            return self._states.get(e["z"]) == value
        if kind == "span":
            t = self._norm(e.get(self._heat_key))
            return t is not None and value[0] - 1e-9 <= t <= value[1] + 1e-9
        return self._matches(e, kind, value)

    def _on_dim(self, v) -> None:
        self._dim = float(v)
        self.update()

    def _resolve_key(self, key: str) -> str:
        if key != "auto":
            return key
        if self._mode == "temp":
            return "_state"
        return self._heat_key if self._mode == "heat" else "atomic_weight"

    def _cell_texts(self, e: dict) -> list[str]:
        out = []
        for key in self._cell_keys:
            vkey = self._resolve_key(key)
            if vkey == "_state":
                st_ = self._states[e["z"]]
                out.append(temp.STATE_LABEL.get(st_, "sin dato").lower() if st_ != temp.UNKNOWN else "sin dato")
            else:
                out.append(repo.format_value(vkey, e.get(vkey), with_unit=False))
        return out

    def _norm(self, v) -> float | None:
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not self._range:
            return None
        lo, hi = self._range
        if self._log and lo > 0 and v > 0:
            lo, hi, v = math.log10(lo), math.log10(hi), math.log10(v)
        return 0.5 if hi == lo else (v - lo) / (hi - lo)

    def _fill(self, e: dict) -> QColor:
        if self._mode == "temp":
            return th.manager().phase_cell_color(self._states[e["z"]])
        if self._mode == "heat":
            t = self._norm(e.get(self._heat_key))
            return QColor(th.current().missing) if t is None else th.heat_color(t)
        return th.manager().cell_color(e.get("category"))

    # ------------------------------------------------------------- layout
    def resizeEvent(self, ev) -> None:
        # Mientras se arrastra el borde se reescala la última caché (barato) y la
        # nítida se regenera recién cuando el tamaño se queda quieto.
        self._layout()
        if self._cache is not None and self.isVisible():
            self._resizing = True
            self._resize_timer.start()
        else:
            self._cache = None
        super().resizeEvent(ev)

    def _end_resize(self) -> None:
        self._resizing = False
        self.invalidate()

    def _layout(self) -> None:
        w, h = self.width(), self.height()
        units_w = LEFT_MARGIN + 18 + 0.15
        # La casilla crece en alto según los datos, pero sin achicar la tabla a menos de
        # ~80 % de lo que daría con casillas cuadradas (si no, no se lee nada).
        rows = 7 + GAP_ROWS + 2
        strip = self._strip_units()
        s_sq = min((w - 24) / units_w, (h - 20) / (TOP_MARGIN + rows + strip + 0.1))
        asp_max = ((h - 20) / (0.8 * s_sq) - TOP_MARGIN - strip - 0.1) / rows
        asp = self._asp = max(1.0, min(self._asp_want, asp_max))
        units_h = TOP_MARGIN + rows * asp + strip + 0.1
        s = max(8.0, min((w - 24) / units_w, (h - 20) / units_h))
        self._s = s
        sy = s * asp          # alto de una fila de casillas
        ox = (w - units_w * s) / 2 + LEFT_MARGIN * s
        # centrada; si sobra mucho alto (panel angosto, p. ej. comparando) sube hacia arriba en vez de flotar
        free = h - units_h * s
        oy = (free / 2 if free <= 4 * s else 2 * s + (free - 4 * s) * 0.2) + TOP_MARGIN * s
        gap = max(1.5, s * 0.06)
        self._origin = QPointF(ox, oy)

        def cell(col: float, row: float) -> QRectF:
            return QRectF(ox + (col - 1) * s + gap / 2, oy + row * sy + gap / 2, s - gap, sy - gap)

        self._cell = cell
        self._rects = {e["z"]: cell(e["xpos"], _row_offset(e["ypos"])) for e in self._els}

        extra: list[tuple[QRectF, tuple[str, object]]] = []
        # números de grupo sobre la casilla más alta de cada columna
        self._group_hdr: list[tuple[QRectF, int]] = []
        for g in range(1, 19):
            top = min((_row_offset(e["ypos"]) for e in self._els if e["xpos"] == g and e["ypos"] <= 7), default=0)
            r = QRectF(ox + (g - 1) * s, oy + top * sy - s * 0.30, s, s * 0.28)
            self._group_hdr.append((r, g))
            extra.append((r, ("group", g)))
        self._period_hdr: list[tuple[QRectF, int]] = []
        for p in range(1, 8):
            r = QRectF(ox - LEFT_MARGIN * s, oy + (p - 1) * sy, LEFT_MARGIN * s * 0.9, sy)
            self._period_hdr.append((r, p))
            extra.append((r, ("period", p)))
        # casillas de referencia La–Lu / Ac–Lr en el grupo 3
        self._placeholders = [(cell(3, 5), "lanthanide", "57–71"), (cell(3, 6), "actinide", "89–103")]
        for r, cat, _ in self._placeholders:
            extra.append((r, ("category", cat)))
        # etiquetas de las filas f
        self._frow_labels = [
            (QRectF(ox, oy + _row_offset(9) * sy, 2 * s - gap, sy), "lanthanide", "Lantánidos"),
            (QRectF(ox, oy + _row_offset(10) * sy, 2 * s - gap, sy), "actinide", "Actínidos"),
        ]
        for r, cat, _ in self._frow_labels:
            extra.append((r, ("category", cat)))

        # zona libre arriba al centro (columnas 3-12, filas 1-3) = leyenda
        lr = QRectF(ox + 2 * s + s * 0.15, oy + s * 0.05, 10 * s - s * 0.3, 2.62 * sy)
        self._explain_rect = QRectF()
        cols, rows = 3, 4
        # con la tabla chica (p. ej. comparando) los rótulos de la casilla explicada no se leen: no va
        explain = self.is_lamina() and self._show_explain and s >= 44
        below = strip > 0
        if explain and (below or not self._show_legend):
            self._explain_rect = QRectF(lr)    # sola, ocupa toda la zona
        elif explain:
            # a la izquierda, la casilla explicada; la leyenda se corre a la derecha
            ew = lr.width() * 0.60
            self._explain_rect = QRectF(lr.left(), lr.top(), ew, lr.height())
            lr = QRectF(lr.left() + ew + s * 0.1, lr.top(), lr.width() - ew - s * 0.1, lr.height())
            cols, rows = 2, 6
        if below:
            # franja propia debajo de los actínidos, a todo el ancho de la tabla
            top = oy + (_row_offset(10) + 1) * sy + s * 0.12
            lr = QRectF(ox, top, 18 * s, strip * s - s * 0.12)
            cols, rows = 6, 2
        self._legend_rect = lr
        self._chips: list[tuple[QRectF, str]] = []
        cw, ch = lr.width() / cols, min(lr.height() / (rows + 0.2), s * 0.55)
        y0 = lr.top() + (lr.height() - ch * rows) / 2
        if below:   # en la franja van fila por fila (en el hueco, columna por columna)
            rows_first = True
        else:
            rows_first = False
        for i, cat in enumerate(CATEGORY_ORDER if self._show_legend else ()):
            c, r = (i % cols, i // cols) if rows_first else (i // rows, i % rows)
            rect = QRectF(lr.left() + c * cw, y0 + r * ch, cw - s * 0.1, ch - s * 0.06)
            self._chips.append((rect, cat))
            if self._mode == "category":
                extra.append((rect, ("category", cat)))
        self._phase_chips: list[tuple[QRectF, str]] = []
        if below:
            # título a la izquierda; a la derecha la barra de colores o las muestras de estado
            tw = 6 * s
            self._title_rect = QRectF(lr.left(), lr.top(), tw - s * 0.2, lr.height() * 0.55)
            self._title_align = Qt.AlignLeft | Qt.AlignVCenter
            right = QRectF(lr.left() + tw, lr.top(), lr.width() - tw, lr.height())
            self._grad_rect = QRectF(right.left() + s * 0.2, right.top() + right.height() * 0.22,
                                     right.width() - s * 0.4, max(6.0, s * 0.26))
            self._missing_pt = QPointF(lr.left(), lr.top() + lr.height() * 0.62)
            n_pc, pw = 4, right.width() / 4
            ph = min(s * 0.5, right.height() * 0.6)
            px0, py = right.left(), right.center().y() - ph / 2
        else:
            self._grad_rect = QRectF(lr.left() + s * 0.2, lr.top() + lr.height() * 0.42,
                                     lr.width() - s * 0.4, max(6.0, s * 0.30))
            gr = self._grad_rect
            self._title_rect = QRectF(gr.left(), lr.top(), gr.width(), gr.top() - lr.top() - 4)
            self._title_align = Qt.AlignLeft | Qt.AlignBottom
            self._missing_pt = QPointF()   # centrada debajo de la barra (se calcula al pintar)
            n_pc = 2 if cols == 2 else 4     # leyenda angosta al lado de la casilla explicada
            pw = lr.width() / n_pc
            ph = min(s * 0.5, lr.height() * 0.2)
            px0, py = lr.left(), lr.top() + lr.height() * 0.42
        for i, key in enumerate((temp.SOLID, temp.LIQUID, temp.GAS, temp.UNKNOWN) if self._show_legend else ()):
            rect = QRectF(px0 + (i % n_pc) * pw, py + (i // n_pc) * ph * 1.15, pw - s * 0.1, ph)
            self._phase_chips.append((rect, key))
            if self._mode == "temp" and key != temp.UNKNOWN:
                extra.append((rect, ("phase", key)))
        self._hit_extra = extra

    # ------------------------------------------------------------- pintar
    def _fonts(self, s: float) -> dict[str, QFont]:
        base = self.font().family()

        def f(px: float, weight=QFont.Normal) -> QFont:
            font = QFont(base)
            font.setPixelSize(max(6, round(px)))
            font.setWeight(weight)
            return font

        return {
            "z": f(s * 0.17, QFont.DemiBold),
            "sym": f(s * 0.38, QFont.Bold),
            "name": f(s * 0.15),
            "val": f(s * 0.14, QFont.DemiBold),
            "hdr": f(s * 0.2, QFont.DemiBold),
            "legend": f(max(9, s * 0.2)),
            "title": f(max(10, s * 0.26), QFont.DemiBold),
        }

    def _line_font(self, lh: float) -> QFont | None:
        """Fuente para líneas muy apretadas; None si ya no se podría leer ni impreso."""
        px = round(lh * 0.78)
        if px < 3:
            return None
        key = px
        cache = self.__dict__.setdefault("_line_fonts", {})
        if key not in cache:
            f = QFont(self.font().family())
            f.setPixelSize(px)
            f.setWeight(QFont.DemiBold)
            cache[key] = f
        return cache[key]

    def _build_cache(self) -> QPixmap:
        if not self._rects:
            self._layout()
        dpr = self.devicePixelRatioF()
        pm = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        t = th.current()
        # con pergamino el fondo lo pinta el panel (textura), la tabla va encima transparente
        pm.fill(Qt.transparent if t.paper else QColor(t.window))
        p = QPainter(pm)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        s = self._s
        F = self._fonts(s)
        self._layout_fonts = F
        radius = s * 0.11
        show_small = s >= 46 or (self._asp > 1.2 and s >= 34)
        lamina_on = self.is_lamina()
        lamina_level = lamina.level_for(s)   # cuánto detalle entra legible en la casilla
        self._lamina_level = lamina_level
        family = self.font().family()

        # cabeceras
        p.setFont(F["hdr"])
        p.setPen(QColor(t.text_faint))
        for r, g in self._group_hdr:
            p.drawText(r, Qt.AlignCenter, str(g))
        for r, per in self._period_hdr:
            p.drawText(r, Qt.AlignRight | Qt.AlignVCenter, f"{per}  ")

        # casillas
        for e in self._els:
            r = self._rects[e["z"]]
            bg = self._fill(e)
            p.setPen(Qt.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(r, radius, radius)
            if self._mode == "temp":
                missing = self._states[e["z"]] == temp.UNKNOWN
            else:
                missing = self._mode == "heat" and self._norm(e.get(self._heat_key)) is None
            if self._mode in ("heat", "temp"):
                fg = QColor(t.text_faint) if missing else th.readable_text(bg)
            else:
                fg = QColor(t.cell_text)
            # brillo sutil arriba
            if not missing:
                hi = QLinearGradient(r.topLeft(), r.bottomLeft())
                hi.setColorAt(0, QColor(255, 255, 255, 26))
                hi.setColorAt(0.5, QColor(255, 255, 255, 0))
                p.setBrush(hi)
                p.drawRoundedRect(r, radius, radius)
            if t.paper:   # trazo a pluma alrededor de la casilla
                ink = QColor(bg.darker(165))
                ink.setAlpha(170)
                p.setPen(QPen(ink, max(0.8, s * 0.018)))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
            if lamina_on:
                lamina.paint_cell(p, r, e, fg, family, level=lamina_level)
                continue
            pad = s * 0.07
            inner = r.adjusted(pad, pad * 0.6, -pad, -pad * 0.6)
            p.setPen(fg)
            p.setFont(F["z"])
            p.drawText(inner, Qt.AlignLeft | Qt.AlignTop, str(e["z"]))
            p.setFont(F["sym"])
            h0 = s  # alto de la zona fija (Z, símbolo, nombre), igual al de una casilla cuadrada
            sym_rect = QRectF(r.left(), r.top() + h0 * (0.14 if show_small else 0.18), r.width(), h0 * 0.46)
            p.drawText(sym_rect, Qt.AlignCenter, e["symbol"])
            if show_small:
                p.setFont(F["name"])
                fm = QFontMetricsF(F["name"])
                nr = QRectF(inner.left(), r.top() + h0 * 0.58, inner.width(), h0 * 0.2)
                p.drawText(nr, Qt.AlignHCenter | Qt.AlignVCenter, fm.elidedText(e["name"], Qt.ElideRight, nr.width()))
                texts = self._cell_texts(e)
                if texts:
                    c = QColor(fg)
                    c.setAlphaF(0.78)
                    p.setPen(c)
                    # las líneas se reparten lo que queda debajo del nombre
                    top = r.top() + s * 0.76
                    area = max(1.0, r.bottom() - s * 0.05 - top)
                    lh = area / len(texts)
                    vf = F["val"] if lh >= s * 0.17 else self._line_font(lh)
                    if vf is not None:
                        p.setFont(vf)
                        fm = QFontMetricsF(vf)
                        for i, txt in enumerate(texts):
                            vr = QRectF(inner.left(), top + i * lh, inner.width(), lh)
                            p.drawText(vr, Qt.AlignHCenter | Qt.AlignVCenter,
                                       fm.elidedText(txt, Qt.ElideRight, vr.width()))

        # referencias La–Lu / Ac–Lr
        for r, cat, label in self._placeholders:
            col = th.manager().category_color(cat) if self._mode == "category" else QColor(t.text_faint)
            pen = QPen(col, max(1.0, s * 0.025), Qt.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), radius, radius)
            p.setFont(F["name"] if show_small else F["z"])
            p.setPen(QColor(t.text_muted))
            p.drawText(r, Qt.AlignCenter, label)
        p.setFont(F["hdr"])
        for r, cat, label in self._frow_labels:
            p.setPen(QColor(t.text_faint))
            p.drawText(r.adjusted(0, 0, -s * 0.15, 0), Qt.AlignRight | Qt.AlignVCenter, label)

        # leyenda
        if not self._show_legend:
            pass
        elif self._mode == "category":
            self._paint_category_legend(p, F)
        elif self._mode == "temp":
            self._paint_phase_legend(p, F)
        else:
            self._paint_heat_legend(p, F)
        p.end()
        return pm

    def _paint_category_legend(self, p: QPainter, F: dict) -> None:
        t = th.current()
        font = F["legend"]
        if not self._explain_rect.isEmpty() and self._chips:
            # leyenda angosta (al lado de la casilla explicada): una sola letra para todas, que entre entera
            fm = QFontMetricsF(font)
            rect0 = self._chips[0][0]
            sw = min(rect0.height() * 0.62, self._s * 0.3)
            room = rect0.width() - sw * 1.5 - 4
            need = max(fm.horizontalAdvance(n) for n in CATEGORIES.values())
            if need > room > 0:
                font = QFont(font)
                font.setPixelSize(max(8, int(font.pixelSize() * room / need)))
        p.setFont(font)
        fm = QFontMetricsF(font)
        for rect, cat in self._chips:
            sw = min(rect.height() * 0.62, self._s * 0.3)
            sq = QRectF(rect.left() + 4, rect.center().y() - sw / 2, sw, sw)
            p.setPen(Qt.NoPen)
            p.setBrush(th.manager().category_color(cat))
            p.drawRoundedRect(sq, sw * 0.28, sw * 0.28)
            p.setPen(QColor(t.text_muted))
            tr = QRectF(sq.right() + sw * 0.5, rect.top(), rect.right() - sq.right() - sw * 0.5, rect.height())
            name = CATEGORIES[cat]
            p.drawText(tr, Qt.AlignVCenter | Qt.AlignLeft, fm.elidedText(name, Qt.ElideRight, tr.width()))

    def _paint_phase_legend(self, p: QPainter, F: dict) -> None:
        t = th.current()
        counts = temp.counts(self._states)
        lr = self._legend_rect
        p.setFont(F["title"])
        p.setPen(QColor(t.text))
        k = self._temp_k
        c = repo.format_value("melting_point", temp.to_celsius(k), with_unit=False)
        title = f"Estado a {c} °C  ·  {f'{round(k):,}'.replace(',', '.')} K"
        tr = (QRectF(self._title_rect.left(), lr.top(), self._title_rect.width(), lr.height()) if self._legend_below
              else QRectF(lr.left(), lr.top() + self._s * 0.1, lr.width(), self._s * 0.5))
        p.drawText(tr, Qt.AlignLeft | Qt.AlignVCenter, title)
        p.setFont(F["legend"])
        for rect, key in self._phase_chips:
            sw = min(rect.height() * 0.5, self._s * 0.34)
            sq = QRectF(rect.left(), rect.center().y() - sw / 2, sw, sw)
            p.setPen(Qt.NoPen)
            p.setBrush(th.manager().phase_cell_color(key))
            p.drawRoundedRect(sq, sw * 0.28, sw * 0.28)
            label = temp.STATE_LABEL_PL.get(key, "sin dato")
            tr = QRectF(sq.right() + sw * 0.5, rect.top(), rect.right() - sq.right() - sw * 0.5, rect.height())
            p.setPen(QColor(t.text))
            p.drawText(tr, Qt.AlignVCenter | Qt.AlignLeft, f"{counts[key]} {label}")

    def _paint_heat_legend(self, p: QPainter, F: dict) -> None:
        t = th.current()
        gr = self._grad_rect
        prop = PROP_BY_KEY.get(self._heat_key)
        title = prop.label if prop else self._heat_key
        if prop and prop.unit:
            title += f"  ({prop.unit})"
        if self._log:
            title += "  · escala logarítmica"
        p.setFont(F["title"])
        p.setPen(QColor(t.text))
        fm = QFontMetricsF(F["title"])
        p.drawText(self._title_rect, self._title_align,
                   fm.elidedText(title, Qt.ElideRight, self._title_rect.width()))
        g = QLinearGradient(gr.topLeft(), gr.topRight())
        for pos, col in th.HEAT_STOPS:
            g.setColorAt(pos, col)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(gr, gr.height() / 2, gr.height() / 2)
        p.setFont(F["legend"])
        p.setPen(QColor(t.text_muted))
        lab = QRectF(gr.left(), gr.bottom() + 3, gr.width(), self._s * 0.34)
        if self._range:
            lo, hi = self._range
            p.drawText(lab, Qt.AlignLeft | Qt.AlignTop, repo.format_value(self._heat_key, lo))
            p.drawText(lab, Qt.AlignRight | Qt.AlignTop, repo.format_value(self._heat_key, hi))
        # muestra de "sin dato"
        n_missing = sum(1 for e in self._els if self._norm(e.get(self._heat_key)) is None)
        sw = self._s * 0.24
        if self._missing_pt.isNull():
            sq = QRectF(gr.center().x() - sw * 2.6, lab.bottom() + sw * 0.25, sw, sw)
        else:
            sq = QRectF(self._missing_pt.x(), self._missing_pt.y(), sw, sw)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t.missing))
        p.drawRoundedRect(sq, 3, 3)
        p.setPen(QColor(t.text_faint))
        p.drawText(QRectF(sq.right() + 6, sq.top() - 4, gr.width() / 2, sw + 8), Qt.AlignVCenter | Qt.AlignLeft,
                   f"Sin dato ({n_missing})")

    def paintEvent(self, ev) -> None:
        if self._resizing and self._cache is not None:
            p = QPainter(self)
            if not th.current().paper:
                p.fillRect(self.rect(), QColor(th.current().window))
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            dpr = self._cache.devicePixelRatio()
            src = QSizeF(self._cache.width() / dpr, self._cache.height() / dpr)
            k = min(self.width() / src.width(), self.height() / src.height())
            tw, th_ = src.width() * k, src.height() * k
            p.drawPixmap(QRectF((self.width() - tw) / 2, (self.height() - th_) / 2, tw, th_), self._cache,
                         QRectF(0, 0, self._cache.width(), self._cache.height()))
            p.end()
            return
        if self._cache is None or self._cache.size() != self.size() * self.devicePixelRatioF():
            self._layout()
            self._cache = self._build_cache()
        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache)
        p.setRenderHint(QPainter.Antialiasing)
        if self.is_lamina() and not self._explain_rect.isEmpty():
            self._paint_explained(p)
        t = th.current()
        s = self._s
        radius = s * 0.11

        # atenuado de lo que no está resaltado
        if self._dim > 0.001 and self._hl:
            veil = QColor(t.window)
            veil.setAlphaF(0.72 * self._dim)
            p.setPen(Qt.NoPen)
            p.setBrush(veil)
            for z, r in self._rects.items():
                if z not in self._hl_set:
                    p.drawRoundedRect(r.adjusted(-0.5, -0.5, 0.5, 0.5), radius, radius)
            ring = QColor(t.text)
            ring.setAlphaF(0.55 * self._dim)
            p.setPen(QPen(ring, 1.2))
            p.setBrush(Qt.NoBrush)
            for z in self._hl_set:
                p.drawRoundedRect(self._rects[z], radius, radius)
            # chip de leyenda activo
            kind, val = self._hl
            if kind == "category" and self._mode == "category":
                for rect, cat in self._chips:
                    if cat == val:
                        p.setPen(QPen(QColor(t.accent), 1.5))
                        p.drawRoundedRect(rect, 6, 6)

        if self._mode == "heat" and self._show_legend and self._range:
            self._paint_span(p)

        # hover: levanta la casilla con borde claro
        if self._hover and self._hover in self._rects:
            r = self._rects[self._hover]
            glow = QColor(255, 255, 255, 34 if t.dark else 60)
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawRoundedRect(r, radius, radius)
            p.setPen(QPen(QColor(t.text), max(1.2, s * 0.03)))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
            if self._mode == "heat":
                self._paint_heat_marker(p, self._hover)
        if self._mode == "heat" and self._selected and self._selected != self._hover:
            self._paint_heat_marker(p, self._selected, faint=True)

        # comparación: borde y número
        badge_font = QFont(self.font().family())
        badge_font.setPixelSize(max(8, round(s * 0.16)))
        badge_font.setWeight(QFont.Bold)
        for i, z in enumerate(self._compare):
            r = self._rects.get(z)
            if not r:
                continue
            p.setPen(QPen(QColor(t.accent), max(2.0, s * 0.05)))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), radius, radius)
            d = s * 0.27
            br = QRectF(r.right() - d * 0.85, r.top() - d * 0.15, d, d)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent))
            p.drawEllipse(br)
            p.setPen(QColor(t.accent_text))
            p.setFont(badge_font)
            p.drawText(br, Qt.AlignCenter, str(i + 1))

        # selección: anillo doble (acento + separación)
        if self._selected in self._rects and not self._compare:
            r = self._rects[self._selected]
            w = max(2.0, s * 0.055)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(t.window), w * 2.2))
            p.drawRoundedRect(r.adjusted(-w, -w, w, w), radius + w, radius + w)
            p.setPen(QPen(QColor(t.accent), w))
            p.drawRoundedRect(r.adjusted(-w, -w, w, w), radius + w, radius + w)
        p.end()

    def _paint_explained(self, p: QPainter) -> None:
        """Casilla grande con flechas: el elemento bajo el mouse, o el elegido (Berilio si no hay)."""
        z = self._hover or self._selected or 4
        er = self._explain_rect
        dpr = self.devicePixelRatioF()
        level = getattr(self, "_lamina_level", lamina.FULL)
        key = (z, er.width(), er.height(), dpr, self._mode, id(self._cache), level)
        if self._explain_cache is None or self._explain_cache[0] != key:
            pm = QPixmap(round(er.width() * dpr), round(er.height() * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
            e = self._els[z - 1]
            t = th.current()
            bg = self._fill(e)
            fg = th.readable_text(bg) if self._mode in ("heat", "temp") else QColor(t.cell_text)
            lamina.paint_explained(q, QRectF(0, 0, er.width(), er.height()), e, bg, QColor(bg.darker(165)),
                                   fg, QColor(t.text_muted), self.font().family(), level=level)
            q.end()
            self._explain_cache = (key, pm)
        p.drawPixmap(er.topLeft(), self._explain_cache[1])

    def _span_text(self) -> str:
        a, b = (standing.value_at(self._heat_key, t, self._log) for t in self._span)
        if all(isinstance(v, int) for v in self._range):   # años, cantidades: sin decimales
            a, b = math.ceil(a - 1e-6), math.floor(b + 1e-6)
        n = sum(1 for e in self._els if self._in_highlight(e, "span", self._span))
        lo = repo.format_value(self._heat_key, a, with_unit=False)
        return f"{lo} a {repo.format_value(self._heat_key, b)}  ·  {n} elemento{'' if n == 1 else 's'}"

    def _paint_span(self, p: QPainter) -> None:
        """Tramo elegido sobre la barra y, debajo, qué abarca (o la pista de cómo se usa)."""
        t = th.current()
        gr = self._grad_rect
        font = self._layout_fonts["legend"]
        fm = QFontMetricsF(font)
        ends = [fm.horizontalAdvance(repo.format_value(self._heat_key, v)) for v in self._range]
        room = QRectF(gr.left() + ends[0] + 10, gr.bottom() + 3, gr.width() - sum(ends) - 20, self._s * 0.34)
        p.setFont(font)
        if self._span is None:
            hint = "Arrastrá sobre la barra para ver solo ese rango"
            if fm.horizontalAdvance(hint) <= room.width():
                p.setPen(QColor(t.text_faint))
                p.drawText(room, Qt.AlignHCenter | Qt.AlignTop, hint)
            return
        x0, x1 = (gr.left() + v * gr.width() for v in self._span)
        veil = QColor(t.window)
        veil.setAlphaF(0.78)
        p.setPen(Qt.NoPen)
        p.setBrush(veil)
        p.drawRect(QRectF(gr.left(), gr.top(), x0 - gr.left(), gr.height()))
        p.drawRect(QRectF(x1, gr.top(), gr.right() - x1, gr.height()))
        p.setBrush(QColor(t.text))
        for x in (x0, x1):     # manijas
            p.drawRoundedRect(QRectF(x - 2, gr.top() - 3, 4, gr.height() + 6), 2, 2)
        text = self._span_text()
        if fm.horizontalAdvance(text) > room.width():
            text = text.rsplit("  ·  ", 1)[1]     # leyenda angosta: al menos cuántos son
        if fm.horizontalAdvance(text) <= room.width():
            p.setPen(QColor(t.text))
            p.drawText(room, Qt.AlignHCenter | Qt.AlignTop, text)

    def _paint_heat_marker(self, p: QPainter, z: int, faint: bool = False) -> None:
        t = self._norm(self._els[z - 1].get(self._heat_key))
        if t is None or not self._show_legend:
            return
        gr = self._grad_rect
        x = gr.left() + t * gr.width()
        h = gr.height() * 0.55
        tri = QPolygonF([QPointF(x, gr.top() - 2), QPointF(x - h * 0.7, gr.top() - 2 - h), QPointF(x + h * 0.7, gr.top() - 2 - h)])
        col = QColor(th.current().text)
        if faint:
            col.setAlphaF(0.45)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawPolygon(tri)
        p.setPen(QPen(col, 1.5))
        p.drawLine(QPointF(x, gr.top()), QPointF(x, gr.bottom()))

    # ------------------------------------------------------------ eventos
    def _hit(self, pos: QPointF) -> int:
        for z, r in self._rects.items():
            if r.contains(pos):
                return z
        return 0

    def _hit_extra_at(self, pos: QPointF):
        for r, what in self._hit_extra:
            if r.contains(pos):
                return what
        return None

    def _on_bar(self, pos: QPointF) -> bool:
        return (self._mode == "heat" and self._show_legend and self._range is not None
                and self._grad_rect.adjusted(-6, -6, 6, 6).contains(pos))

    def _bar_t(self, x: float) -> float:
        gr = self._grad_rect
        return max(0.0, min(1.0, (x - gr.left()) / max(1.0, gr.width())))

    def _press_bar(self, x: float) -> None:
        """Empieza un tramo nuevo, o agarra la manija que esté cerca para correrla."""
        gr = self._grad_rect
        self._span_anchor = self._bar_t(x)
        self._span_press = (x, False)
        if self._span:
            a, b = self._span
            da, db = (abs(gr.left() + v * gr.width() - x) for v in (a, b))
            if min(da, db) <= 7:
                self._span_anchor = b if da < db else a

    def _drag_bar(self, x: float) -> None:
        x0, moved = self._span_press
        if not moved and abs(x - x0) < 4:
            return
        self._span_press = (x0, True)
        self.set_span(self._span_anchor, self._bar_t(x))

    def mouseMoveEvent(self, ev) -> None:
        pos = ev.position()
        if self._span_press is not None and ev.buttons() & Qt.LeftButton:
            self._drag_bar(pos.x())
            return
        if self._press is not None and ev.buttons() & Qt.LeftButton and self.drag_enabled:
            from PySide6.QtWidgets import QApplication

            if (pos - self._press[0]).manhattanLength() >= QApplication.startDragDistance():
                z = self._press[1]
                self._press = None
                self._start_drag(z)
                return
        z = self._hit(pos)
        if z != self._hover:
            self._hover = z
            self.hoverChanged.emit(z)
            self.update()
        extra = None if z else self._hit_extra_at(pos)
        if self._on_bar(pos):
            self.setCursor(Qt.SizeHorCursor)
        else:
            self.setCursor(Qt.PointingHandCursor if (z or extra) else Qt.ArrowCursor)
        self.set_highlight(*(extra or self._rest_highlight()))

    def leaveEvent(self, ev) -> None:
        if self._hover:
            self._hover = 0
            self.hoverChanged.emit(0)
        self.set_highlight(*self._rest_highlight())
        self.update()

    def mousePressEvent(self, ev) -> None:
        if ev.button() != Qt.LeftButton:
            return
        if self._on_bar(ev.position()):
            self._press_bar(ev.position().x())
            return
        z = self._hit(ev.position())
        if not z:
            if not self._hit_extra_at(ev.position()):
                self.backgroundClicked.emit()
            return
        self._press = (ev.position(), z)
        if ev.modifiers() & Qt.ControlModifier:
            self.compareToggled.emit(z)
        else:
            self.select(z)
            self.elementClicked.emit(z)

    def mouseReleaseEvent(self, ev) -> None:
        self._press = None
        if self._span_press is not None and ev.button() == Qt.LeftButton:
            moved = self._span_press[1]
            self._span_press = self._span_anchor = None
            if not moved:
                self.clear_span()     # un clic suelto en la barra saca el filtro
        super().mouseReleaseEvent(ev)

    def _start_drag(self, z: int) -> None:
        """Arrastra la casilla (al laboratorio): lleva el número atómico y una imagen de la casilla."""
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDrag

        r = self._rects.get(z)
        if r is None:
            return
        mime = QMimeData()
        mime.setData("application/x-mendeleev-z", str(z).encode())
        mime.setText(repo.by_z(z)["symbol"])
        drag = QDrag(self)
        drag.setMimeData(mime)
        pm = self.grab(r.toAlignedRect())
        drag.setPixmap(pm)
        drag.setHotSpot(pm.rect().center())
        drag.exec(Qt.CopyAction)

    def mouseDoubleClickEvent(self, ev) -> None:
        # El primer clic del doble ya seleccionó el elemento; acá sólo se avisa la activación.
        if ev.button() != Qt.LeftButton or ev.modifiers() & Qt.ControlModifier:
            self.mousePressEvent(ev)    # Ctrl+clic rápido sigue alternando la comparación, como antes
            return
        z = self._hit(ev.position())
        if z:
            self.elementActivated.emit(z)

    def keyPressEvent(self, ev) -> None:
        dirs = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}
        if ev.key() in dirs:
            self.select(self._neighbor(self._selected or 1, *dirs[ev.key()]))
            return
        if ev.key() == Qt.Key_Space and self._selected:
            self.compareToggled.emit(self._selected)
            return
        if ev.key() == Qt.Key_Home:
            self.select(1)
            return
        if ev.key() == Qt.Key_End:
            self.select(len(self._els))
            return
        super().keyPressEvent(ev)

    def _neighbor(self, z: int, dx: int, dy: int) -> int:
        if not self._rects:
            self._layout()
        c = self._rects[z].center()
        best, best_score = z, float("inf")
        for oz, r in self._rects.items():
            if oz == z:
                continue
            d = r.center() - c
            primary = d.x() * dx + d.y() * dy
            if primary <= 1:
                continue
            secondary = abs(d.y()) if dx else abs(d.x())
            score = primary + secondary * 3
            if score < best_score:
                best, best_score = oz, score
        return best

    def focusInEvent(self, ev) -> None:
        self.update()
        super().focusInEvent(ev)

    def grab_clean(self) -> QPixmap:
        """Captura sin hover (para capturas y exportes rápidos)."""
        hv, self._hover = self._hover, 0
        pm = self.grab()
        self._hover = hv
        return pm
