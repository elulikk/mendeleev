"""Diálogo "Exportar tabla": vista previa en vivo + panel de diseño."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog,
    QFontComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QListWidget, QListWidgetItem, QMenu, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget,
)

from .. import identity
from ..core import repository as repo
from ..core.schema import CATEGORIES, GROUPS, PROP_BY_KEY, PROPERTIES, Kind
from ..ui import theme as th
from . import renderer
from .design import (
    BLOCK_LABELS, CATEGORY_PALETTES, COLOR_MODES, FILL_STYLES, HEAT_GRADIENTS, LEGEND_POSITIONS,
    LINE_PRESETS, MAX_LINES, PAGE_SIZES_MM, PRESETS, SLOT_NAMES, Slot, TableDesign, line_preset,
    preset,
)

SETTINGS_KEY = "export/ultimo_diseno"
DIR_KEY = "export/ultima_carpeta"

QSS = """
QDialog#ExportDialog { background: #14181e; }
QWidget { color: #e4e8ee; font-size: 10pt; }
QScrollArea#Panel, QWidget#PanelInner { background: #1b2027; border: none; }
QScrollArea#Preview { background: #0f1216; border: none; }
QWidget#PreviewCanvas { background: #0f1216; }
QToolButton#SectionHeader { background: #232a33; border: none; border-radius: 6px; padding: 8px 10px;
    font-weight: 600; font-size: 10.5pt; text-align: left; color: #f1f4f8; }
QToolButton#SectionHeader:hover { background: #2a323d; }
QLabel#Muted { color: #8d98a6; }
QLabel#Status { color: #8fd3c6; }
QLabel#Hint { color: #8d98a6; font-size: 9pt; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QFontComboBox {
    background: #11151a; border: 1px solid #2f3843; border-radius: 5px; padding: 4px 6px; min-height: 20px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border-color: #4c8dff; }
QComboBox QAbstractItemView { background: #1b2027; selection-background-color: #2f5fb3; }
QPushButton { background: #262e38; border: 1px solid #333d49; border-radius: 6px; padding: 6px 12px; }
QPushButton:hover { background: #2e3844; }
QPushButton#Primary { background: #2f6fe4; border-color: #2f6fe4; color: white; font-weight: 600; }
QPushButton#Primary:hover { background: #3d7cf0; }
QToolButton { background: #262e38; border: 1px solid #333d49; border-radius: 5px; padding: 4px 8px; }
QToolButton:checked { background: #2f5fb3; border-color: #2f6fe4; }
QToolButton#Swatch { padding: 0; }
QCheckBox { spacing: 6px; }
QFrame#BottomBar { background: #1b2027; border-top: 1px solid #262e38; }
QSplitter::handle { background: #262e38; width: 1px; }
"""


# =========================================================================== widgets
class ColorButton(QToolButton):
    colorChanged = Signal(str)

    def __init__(self, color: str = "#ffffff", parent=None):
        super().__init__(parent)
        self.setObjectName("Swatch")
        self.setFixedSize(QSize(34, 22))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._color = color
        self.clicked.connect(self._pick)
        self.set_color(color)

    def color(self) -> str:
        return self._color

    def set_color(self, color: str) -> None:
        self._color = QColor(color).name()
        self.setStyleSheet(f"QToolButton#Swatch {{ background: {self._color}; border: 1px solid #55606d;"
                           f" border-radius: 5px; }}")
        self.setToolTip(self._color.upper())

    def _pick(self) -> None:
        c = QColorDialog.getColor(QColor(self._color), self, "Elegí un color")
        if c.isValid():
            self.set_color(c.name())
            self.colorChanged.emit(self._color)


class Section(QWidget):
    """Sección plegable del panel de controles."""

    def __init__(self, title: str, expanded: bool = True, parent=None):
        super().__init__(parent)
        self.header = QToolButton()
        self.header.setObjectName("SectionHeader")
        self.header.setText(title)
        self.header.setCheckable(True)
        self.header.setChecked(expanded)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.body = QWidget()
        self.form = QFormLayout(self.body)
        self.form.setContentsMargins(6, 8, 4, 10)
        self.form.setHorizontalSpacing(10)
        self.form.setVerticalSpacing(7)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 4)
        lay.setSpacing(2)
        lay.addWidget(self.header)
        lay.addWidget(self.body)
        self.header.toggled.connect(self._toggle)
        self._toggle(expanded)

    def _toggle(self, on: bool) -> None:
        self.header.setArrowType(Qt.ArrowType.DownArrow if on else Qt.ArrowType.RightArrow)
        self.body.setVisible(on)


class PreviewCanvas(QWidget):
    zoomRequested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PreviewCanvas")
        self.image: QImage | None = None
        self.page_px = QSize(400, 300)

    def set_page_size(self, size: QSize) -> None:
        self.page_px = size
        self.setMinimumSize(size + QSize(48, 48))
        self.resize(self.minimumSize().expandedTo(self.size()))
        self.update()

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0f1216"))
        w, h = self.page_px.width(), self.page_px.height()
        x = max(24, (self.width() - w) // 2)
        y = max(24, (self.height() - h) // 2)
        for i, a in ((6, 18), (3, 30), (1, 45)):    # sombra suave
            p.fillRect(x - i + 3, y - i + 5, w + 2 * i, h + 2 * i, QColor(0, 0, 0, a))
        if self.image is not None:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(QRectF(x, y, w, h), self.image)
        else:
            p.fillRect(x, y, w, h, QColor("#ffffff"))
        p.end()

    def wheelEvent(self, ev) -> None:
        if ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoomRequested.emit(1 if ev.angleDelta().y() > 0 else -1)
            ev.accept()
        else:
            super().wheelEvent(ev)


def _prop_combo(numeric_only: bool = False, allow_empty: bool = True) -> QComboBox:
    cb = QComboBox()
    cb.setMaxVisibleItems(24)
    if allow_empty:
        cb.addItem("— Nada —", "")
    for gkey, glabel in GROUPS.items():
        props = [p for p in PROPERTIES if p.group == gkey and (not numeric_only or p.kind is Kind.NUM)]
        if not props:
            continue
        cb.insertSeparator(cb.count())
        cb.addItem(glabel.upper(), None)
        item = cb.model().item(cb.count() - 1)
        item.setEnabled(False)
        for p in props:
            cb.addItem(f"   {p.label}" + (f"  ({p.unit})" if p.unit else ""), p.key)
    return cb


def _set_combo(cb: QComboBox, data) -> None:
    i = cb.findData(data)
    if i >= 0:
        cb.setCurrentIndex(i)


# =========================================================================== diálogo
class ExportDialog(QDialog):
    def __init__(self, parent=None, design: TableDesign | None = None):
        super().__init__(parent)
        self.setObjectName("ExportDialog")
        self.setWindowTitle("Exportar tabla periódica")
        self.setWindowIcon(identity.app_icon())
        self.setStyleSheet(th.qss(QSS))
        self.resize(1560, 940)
        self.settings = identity.settings()
        self.design = design or self._load_last() or preset("Clásica A4")
        self._syncers: list = []
        self._loading = False
        self.zoom = 1.0
        self.fit = True

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(140)
        self._timer.timeout.connect(self._render_preview)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._build_preview())
        split.addWidget(self._build_panel())
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        split.setSizes([1000, 520])
        root.addWidget(split, 1)
        root.addWidget(self._build_bottom())

        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save_design)
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self._open_design)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self._export_pdf)
        QShortcut(QKeySequence("Ctrl+0"), self, activated=self._zoom_fit)
        QShortcut(QKeySequence.StandardKey.ZoomIn, self, activated=lambda: self._zoom_step(1))
        QShortcut(QKeySequence.StandardKey.ZoomOut, self, activated=lambda: self._zoom_step(-1))

        self._sync_ui()
        QTimer.singleShot(0, self._render_preview)

    # ------------------------------------------------------------------ vista previa
    def _build_preview(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("BottomBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 6, 12, 6)
        title = QLabel("Vista previa")
        title.setStyleSheet("font-weight: 600;")
        self.page_label = QLabel()
        self.page_label.setObjectName("Muted")
        bl.addWidget(title)
        bl.addSpacing(10)
        bl.addWidget(self.page_label)
        bl.addStretch(1)
        for text, tip, fn in (("−", "Alejar (Ctrl −)", lambda: self._zoom_step(-1)),
                              ("+", "Acercar (Ctrl +)", lambda: self._zoom_step(1))):
            b = QToolButton(text=text)
            b.setToolTip(tip)
            b.setFixedWidth(30)
            b.clicked.connect(fn)
            bl.addWidget(b)
        self.zoom_label = QLabel("100 %")
        self.zoom_label.setMinimumWidth(52)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bl.insertWidget(bl.count() - 1, self.zoom_label)
        fit = QToolButton(text="Ajustar")
        fit.setToolTip("Ajustar a la ventana (Ctrl 0)")
        fit.clicked.connect(self._zoom_fit)
        one = QToolButton(text="100 %")
        one.setToolTip("Tamaño real")
        one.clicked.connect(lambda: self._set_zoom(1.0))
        bl.addWidget(fit)
        bl.addWidget(one)
        lay.addWidget(bar)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("Preview")
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas = PreviewCanvas()
        self.canvas.zoomRequested.connect(self._zoom_step)
        self.scroll.setWidget(self.canvas)
        lay.addWidget(self.scroll, 1)
        return box

    def _page_px(self, zoom: float) -> QSize:
        wmm, hmm = self.design.page_mm()
        return QSize(round(wmm / 25.4 * 96 * zoom), round(hmm / 25.4 * 96 * zoom))

    def _fit_zoom(self) -> float:
        vp = self.scroll.viewport().size()
        base = self._page_px(1.0)
        return max(0.1, min((vp.width() - 48) / base.width(), (vp.height() - 48) / base.height()))

    def _set_zoom(self, z: float, fit: bool = False) -> None:
        self.fit = fit
        self.zoom = min(4.0, max(0.15, z))
        self._schedule(0)

    def _zoom_step(self, direction: int) -> None:
        z = self._fit_zoom() if self.fit else self.zoom
        self._set_zoom(z * (1.2 if direction > 0 else 1 / 1.2))

    def _zoom_fit(self) -> None:
        self._set_zoom(self._fit_zoom(), fit=True)

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        if self.fit:
            self._schedule(80)

    def _schedule(self, ms: int | None = None) -> None:
        self._timer.start(self._timer.interval() if ms is None else ms)

    def _render_preview(self) -> None:
        if self.fit:
            self.zoom = self._fit_zoom()
        size = self._page_px(self.zoom)
        dpr = self.devicePixelRatioF()
        w, h = min(7000, round(size.width() * dpr)), min(7000, round(size.height() * dpr))
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.setDotsPerMeterX(round(96 / 0.0254))
        img.setDotsPerMeterY(round(96 / 0.0254))
        img.fill(QColor(self.design.page_color))
        p = QPainter(img)
        renderer.render(self.design, p, QRectF(0, 0, w, h))
        p.end()
        self.canvas.image = img
        self.canvas.set_page_size(size)
        self.zoom_label.setText(f"{round(self.zoom * 100)} %")
        wmm, hmm = self.design.page_mm()
        orient = "horizontal" if self.design.landscape else "vertical"
        self.page_label.setText(f"{self.design.page_size} {orient} · {wmm:g} × {hmm:g} mm".replace(".", ","))

    # ------------------------------------------------------------------ panel
    def _build_panel(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setObjectName("Panel")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(500)
        inner = QWidget()
        inner.setObjectName("PanelInner")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(6)

        top = QHBoxLayout()
        lbl = QLabel("Diseño base")
        lbl.setObjectName("Muted")
        self.preset_combo = QComboBox()
        self.preset_combo.addItem("Elegí un diseño incluido…", None)
        for name in PRESETS:
            self.preset_combo.addItem(name, name)
        self.preset_combo.activated.connect(self._apply_preset)
        top.addWidget(lbl)
        top.addWidget(self.preset_combo, 1)
        lay.addLayout(top)

        lay.addWidget(self._section_sheet())
        lay.addWidget(self._section_cell())
        lay.addWidget(self._section_color())
        lay.addWidget(self._section_legend())
        lay.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    # -- bindings genéricos ---------------------------------------------------
    def _get(self, path: str):
        obj = self.design
        for part in path.split("."):
            obj = obj[int(part)] if part.isdigit() else (obj[part] if isinstance(obj, dict) else getattr(obj, part))
        return obj

    def _set(self, path: str, value) -> None:
        if self._loading:
            return
        parts = path.split(".")
        obj = self.design
        for part in parts[:-1]:
            obj = obj[int(part)] if part.isdigit() else (obj[part] if isinstance(obj, dict) else getattr(obj, part))
        last = parts[-1]
        if isinstance(obj, list):
            obj[int(last)] = value
        elif isinstance(obj, dict):
            obj[last] = value
        else:
            setattr(obj, last, value)
        if path.startswith("category_colors."):
            self.design.palette_name = "Personalizada"
            self._loading = True
            _set_combo(self.palette_combo, "Personalizada")
            self._loading = False
        self._changed()

    def _changed(self) -> None:
        self._schedule()

    def _bind_spin(self, path, lo, hi, step=1.0, decimals=0, suffix="", factor=1.0):
        sb = QDoubleSpinBox() if decimals else QSpinBox()
        if decimals:
            sb.setDecimals(decimals)
        sb.setRange(lo, hi)
        sb.setSingleStep(step)
        if suffix:
            sb.setSuffix(suffix)
        sb.valueChanged.connect(lambda v: self._set(path, v / factor))
        self._syncers.append(lambda: sb.setValue(type(sb.value())(round(self._get(path) * factor, 4))))
        return sb

    def _bind_check(self, path, text=""):
        cb = QCheckBox(text)
        cb.toggled.connect(lambda v: self._set(path, v))
        self._syncers.append(lambda: cb.setChecked(bool(self._get(path))))
        return cb

    def _bind_line(self, path, placeholder=""):
        le = QLineEdit()
        le.setPlaceholderText(placeholder)
        le.textChanged.connect(lambda v: self._set(path, v))
        self._syncers.append(lambda: le.setText(self._get(path)))
        return le

    def _bind_combo(self, path, items: dict | QComboBox):
        if isinstance(items, QComboBox):
            cb = items
        else:
            cb = QComboBox()
            for k, v in items.items():
                cb.addItem(v, k)
        cb.currentIndexChanged.connect(lambda _i: cb.currentData() is not None and self._set(path, cb.currentData()))
        self._syncers.append(lambda: _set_combo(cb, self._get(path)))
        return cb

    def _bind_color(self, path):
        btn = ColorButton()
        btn.colorChanged.connect(lambda c: self._set(path, c))
        self._syncers.append(lambda: btn.set_color(self._get(path)))
        return btn

    def _sync_ui(self) -> None:
        self._loading = True
        try:
            for s in self._syncers:
                s()
            self._update_visibility()
        finally:
            self._loading = False

    def _hbox(self, *widgets, stretch_last=False) -> QWidget:
        w = QWidget()
        l = QHBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(6)
        for x in widgets:
            l.addWidget(x) if not isinstance(x, int) else l.addSpacing(x)
        if not stretch_last:
            l.addStretch(1)
        return w

    # -- secciones -------------------------------------------------------------
    def _section_sheet(self) -> Section:
        s = Section("Hoja")
        f = s.form
        size = self._bind_combo("page_size", {k: k for k in PAGE_SIZES_MM})
        orient = QComboBox()
        orient.addItem("Horizontal", True)
        orient.addItem("Vertical", False)
        orient.currentIndexChanged.connect(lambda _i: self._set("landscape", orient.currentData()))
        self._syncers.append(lambda: _set_combo(orient, self.design.landscape))
        f.addRow("Tamaño", self._hbox(size, orient))
        f.addRow("Márgenes", self._bind_spin("margin_mm", 0, 40, 1, 1, " mm"))
        f.addRow("Título", self._bind_line("title", "Sin título"))
        f.addRow("Subtítulo", self._bind_line("subtitle", "Opcional"))
        f.addRow("Pie", self._bind_line("footer", "Opcional: fuente, autor, fecha…"))
        f.addRow("Bloque f", self._bind_combo("f_block", {"below": "Debajo de la tabla (18 columnas)",
                                                          "inline": "Integrado (32 columnas)"}))
        f.addRow("", self._bind_check("show_group_numbers", "Números de grupo"))
        f.addRow("", self._bind_check("show_period_numbers", "Números de período"))
        f.addRow("", self._bind_check("show_placeholders", "Casillas de referencia 57–71 y 89–103"))
        f.addRow("Fondo y títulos", self._hbox(self._bind_color("page_color"), self._bind_color("title_color")))
        f.addRow("", self._bind_check("ornament", "Marco ornamental (filigrana a pluma, del color de los títulos)"))
        return s

    def _slot_row(self, path: str) -> QWidget:
        combo = self._bind_combo(f"{path}.prop", _prop_combo())
        unit = QToolButton(text="u")
        unit.setCheckable(True)
        unit.setToolTip("Mostrar la unidad")
        unit.toggled.connect(lambda v: self._set(f"{path}.unit", v))
        self._syncers.append(lambda: unit.setChecked(self._get(f"{path}.unit")))
        bold = QToolButton(text="N")
        bold.setCheckable(True)
        bold.setToolTip("Negrita")
        bold.setStyleSheet("font-weight: 800;")
        bold.toggled.connect(lambda v: self._set(f"{path}.bold", v))
        self._syncers.append(lambda: bold.setChecked(self._get(f"{path}.bold")))
        scale = self._bind_spin(f"{path}.scale", 40, 220, 5, 0, " %", factor=100)
        scale.setToolTip("Tamaño de letra relativo")
        scale.setFixedWidth(80)
        combo.setMinimumWidth(110)
        combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return self._hbox(combo, unit, bold, scale, stretch_last=True)

    def _section_cell(self) -> Section:
        s = Section("Casilla")
        f = s.form
        hint = QLabel("Cada ranura muestra la propiedad que quieras. «u»: unidad · «N»: negrita · %: tamaño.")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        f.addRow(hint)
        for key, label in SLOT_NAMES.items():
            f.addRow(label, self._slot_row(key))
        f.addRow(self._lines_editor())
        f.addRow("Estilo", self._bind_combo("fill_style", FILL_STYLES))
        f.addRow("Esquinas", self._bind_spin("corner_radius", 0, 30, 1, 0, " %", factor=100))
        border_mode = self._bind_combo("border_mode", {"auto": "Automático", "color": "Color fijo",
                                                       "none": "Sin borde"})
        f.addRow("Borde", self._hbox(border_mode, self._bind_color("border_color")))
        f.addRow("Grosor del borde", self._bind_spin("border_width_mm", 0, 2, 0.05, 2, " mm"))
        f.addRow("Separación", self._bind_spin("spacing", 0, 30, 1, 0, " %", factor=100))
        f.addRow("Proporción alto/ancho", self._bind_spin("cell_aspect", 0.8, 2.5, 0.05, 2))
        font = QFontComboBox()
        font.currentFontChanged.connect(lambda fnt: self._set("font_family", fnt.family()))
        self._syncers.append(lambda: font.setCurrentFont(self.design.font_family))
        f.addRow("Tipografía", font)
        return s

    # -- líneas de la casilla: lista reordenable ----------------------------------
    def _line_title(self, sl: Slot) -> str:
        prop = PROP_BY_KEY.get(sl.prop)
        return prop.label if prop else "— Nada —"

    def _lines_editor(self) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 4, 0, 4)
        v.setSpacing(6)
        head = QLabel("Líneas de datos (arrastrá para reordenar)")
        head.setObjectName("Muted")
        v.addWidget(head)

        self.lines_list = QListWidget()
        self.lines_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.lines_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.lines_list.setMinimumHeight(170)
        self.lines_list.setStyleSheet("QListWidget { background: #11151a; border: 1px solid #2f3843; "
                                      "border-radius: 5px; } QListWidget::item { padding: 3px 6px; } "
                                      "QListWidget::item:selected { background: #2f5fb3; }")
        self.lines_list.model().rowsMoved.connect(self._lines_moved)
        self.lines_list.currentRowChanged.connect(self._line_selected)
        v.addWidget(self.lines_list)

        btns = QHBoxLayout()
        btns.setSpacing(4)
        self.add_btn = QToolButton(text="＋ Agregar")
        self.add_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.add_btn)
        for gkey, glabel in GROUPS.items():
            sub = menu.addMenu(glabel)
            for p in PROPERTIES:
                if p.group == gkey:
                    sub.addAction(p.label + (f"  ({p.unit})" if p.unit else ""),
                                  lambda k=p.key: self._add_line(k))
        self.add_btn.setMenu(menu)
        btns.addWidget(self.add_btn)
        self.add_all_btn = QToolButton(text="＋ Todos…")
        self.add_all_btn.setToolTip("Agrega de una vez todas las propiedades de un grupo")
        self.add_all_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        m2 = QMenu(self.add_all_btn)
        for gkey, glabel in GROUPS.items():
            m2.addAction(glabel, lambda g=gkey: self._add_group(g))
        self.add_all_btn.setMenu(m2)
        btns.addWidget(self.add_all_btn)
        for text, tip, fn in (("▲", "Subir", lambda: self._move_line(-1)),
                              ("▼", "Bajar", lambda: self._move_line(1)),
                              ("Quitar", "Quitar la línea elegida", self._remove_line),
                              ("Vaciar", "Quitar todas las líneas", self._clear_lines)):
            b = QToolButton(text=text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, fn=fn: fn())
            btns.addWidget(b)
        btns.addStretch(1)
        v.addLayout(btns)

        # editor de la línea elegida
        self.line_combo = _prop_combo(allow_empty=False)
        self.line_combo.setMinimumWidth(110)
        self.line_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.line_unit = QToolButton(text="u")
        self.line_unit.setToolTip("Mostrar la unidad")
        self.line_label = QToolButton(text="Etiq.")
        self.line_label.setToolTip("Mostrar el nombre de la propiedad antes del valor")
        self.line_bold = QToolButton(text="N")
        self.line_bold.setToolTip("Negrita")
        self.line_bold.setStyleSheet("font-weight: 800;")
        for b in (self.line_unit, self.line_label, self.line_bold):
            b.setCheckable(True)
        self.line_scale = QSpinBox()
        self.line_scale.setRange(30, 300)
        self.line_scale.setSingleStep(5)
        self.line_scale.setSuffix(" %")
        self.line_scale.setFixedWidth(80)
        self.line_scale.setToolTip("Tamaño de letra relativo (con tamaño automático, peso en el reparto del alto)")
        self.line_editor = self._hbox(self.line_combo, self.line_unit, self.line_label, self.line_bold,
                                      self.line_scale, stretch_last=True)
        v.addWidget(self.line_editor)
        self.line_combo.activated.connect(lambda _i: self._line_write("prop", self.line_combo.currentData()))
        self.line_unit.toggled.connect(lambda x: self._line_write("unit", x))
        self.line_label.toggled.connect(lambda x: self._line_write("label", x))
        self.line_bold.toggled.connect(lambda x: self._line_write("bold", x))
        self.line_scale.valueChanged.connect(lambda x: self._line_write("scale", x / 100))

        pre = QHBoxLayout()
        self.line_preset_combo = QComboBox()
        self.line_preset_combo.addItem("Rellenar con…", None)
        for name in LINE_PRESETS:
            self.line_preset_combo.addItem(name, name)
        self.line_preset_combo.activated.connect(self._apply_line_preset)
        pre.addWidget(self.line_preset_combo, 1)
        v.addLayout(pre)

        v.addWidget(self._bind_check("auto_size", "Tamaño automático: las líneas se reparten el alto de la casilla"))
        v.addWidget(self._bind_check("fit_text", "Ajustar texto a la casilla (achica en vez de recortar)"))
        self.lines_count = QLabel("")
        self.lines_count.setObjectName("Hint")
        v.addWidget(self.lines_count)
        self._syncers.append(self._refresh_lines_list)
        return box

    def _refresh_lines_list(self, select: int | None = None) -> None:
        cur = self.lines_list.currentRow() if select is None else select
        self.lines_list.blockSignals(True)
        self.lines_list.clear()
        for i, sl in enumerate(self.design.lines):
            it = QListWidgetItem(self._line_title(sl))
            it.setData(Qt.ItemDataRole.UserRole, i)   # índice original: sobrevive al arrastrar
            self.lines_list.addItem(it)
        self.lines_list.blockSignals(False)
        n = len(self.design.lines)
        if n:
            self.lines_list.setCurrentRow(min(max(cur, 0), n - 1))
        self._line_selected(self.lines_list.currentRow())
        self.lines_count.setText(f"{n} líneas" + (f" (máximo {MAX_LINES})" if n >= MAX_LINES else ""))

    def _line_selected(self, row: int) -> None:
        ok = 0 <= row < len(self.design.lines)
        self.line_editor.setEnabled(ok)
        if not ok:
            return
        sl = self.design.lines[row]
        was = self._loading
        self._loading = True
        _set_combo(self.line_combo, sl.prop)
        self.line_unit.setChecked(sl.unit)
        self.line_label.setChecked(sl.label)
        self.line_bold.setChecked(sl.bold)
        self.line_scale.setValue(round(sl.scale * 100))
        self._loading = was

    def _line_write(self, attr: str, value) -> None:
        row = self.lines_list.currentRow()
        if self._loading or not (0 <= row < len(self.design.lines)) or value is None:
            return
        setattr(self.design.lines[row], attr, value)
        if attr == "prop":
            self.lines_list.item(row).setText(self._line_title(self.design.lines[row]))
        self._changed()

    def _lines_moved(self, *_a) -> None:
        # el modelo ya reordenó los ítems: reconstruimos design.lines con el mismo orden
        QTimer.singleShot(0, self._sync_order_from_list)

    def _sync_order_from_list(self) -> None:
        order = [self.lines_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.lines_list.count())]
        if sorted(order) == list(range(len(self.design.lines))):
            self.design.lines = [self.design.lines[i] for i in order]
        cur = self.lines_list.currentRow()
        self._refresh_lines_list(select=cur)
        self._changed()

    def _add_line(self, key: str) -> None:
        if len(self.design.lines) >= MAX_LINES:
            return
        self.design.lines.append(Slot(key, unit=False))
        self._refresh_lines_list(select=len(self.design.lines) - 1)
        self._changed()

    def _add_group(self, gkey: str) -> None:
        have = {s.prop for s in self.design.lines}
        for p in PROPERTIES:
            if p.group == gkey and p.key not in have and len(self.design.lines) < MAX_LINES:
                self.design.lines.append(Slot(p.key, unit=False, label=True, scale=0.9))
        self._refresh_lines_list(select=len(self.design.lines) - 1)
        self._changed()

    def _remove_line(self) -> None:
        row = self.lines_list.currentRow()
        if 0 <= row < len(self.design.lines):
            del self.design.lines[row]
            self._refresh_lines_list(select=row)
            self._changed()

    def _clear_lines(self) -> None:
        self.design.lines.clear()
        self._refresh_lines_list()
        self._changed()

    def _move_line(self, delta: int) -> None:
        row = self.lines_list.currentRow()
        new = row + delta
        lines = self.design.lines
        if 0 <= row < len(lines) and 0 <= new < len(lines):
            lines[row], lines[new] = lines[new], lines[row]
            self._refresh_lines_list(select=new)
            self._changed()

    def _apply_line_preset(self, _i: int) -> None:
        name = self.line_preset_combo.currentData()
        if not name:
            return
        self.design.lines = line_preset(name)
        if name == "Ficha completa":
            self.design.auto_size = self.design.fit_text = True
        self._sync_ui()
        self._changed()
        self.line_preset_combo.setCurrentIndex(0)

    def _section_color(self) -> Section:
        s = Section("Color")
        f = s.form
        self.mode_combo = self._bind_combo("color_mode", COLOR_MODES)
        self.mode_combo.currentIndexChanged.connect(lambda _i: self._update_visibility())
        f.addRow("Colorear", self.mode_combo)
        self.color_stack = QStackedWidget()
        self.color_stack.addWidget(self._page_category())
        self.color_stack.addWidget(self._page_heat())
        self.color_stack.addWidget(self._page_dict("block_colors", BLOCK_LABELS))
        self.color_stack.addWidget(self._page_dict("phase_colors", {k: k for k in self.design.phase_colors}))
        none = QLabel("Casillas sin relleno: ideal para imprimir con poca tinta.")
        none.setObjectName("Hint")
        none.setWordWrap(True)
        self.color_stack.addWidget(none)
        f.addRow(self.color_stack)
        auto = self._bind_check("text_auto", "Color de texto automático (según contraste)")
        auto.toggled.connect(lambda _v: self._update_visibility())
        f.addRow("", auto)
        self.text_color_btn = self._bind_color("text_color")
        f.addRow("Texto fijo", self.text_color_btn)
        return s

    def _page_category(self) -> QWidget:
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(5)
        self.palette_combo = QComboBox()
        for name in CATEGORY_PALETTES:
            self.palette_combo.addItem(name, name)
        self.palette_combo.addItem("Personalizada", "Personalizada")
        self.palette_combo.currentIndexChanged.connect(self._apply_palette)
        self._syncers.append(lambda: _set_combo(self.palette_combo, self.design.palette_name))
        lbl = QLabel("Paleta")
        g.addWidget(lbl, 0, 0)
        g.addWidget(self.palette_combo, 0, 1, 1, 3)
        for i, (key, label) in enumerate(CATEGORIES.items()):
            r, c = divmod(i, 2)
            btn = self._bind_color(f"category_colors.{key}")
            name = QLabel(label)
            name.setObjectName("Muted")
            g.addWidget(btn, r + 1, c * 2)
            g.addWidget(name, r + 1, c * 2 + 1)
        return w

    def _apply_palette(self) -> None:
        name = self.palette_combo.currentData()
        if self._loading or name not in CATEGORY_PALETTES:
            return
        self.design.palette_name = name
        self.design.category_colors = dict(CATEGORY_PALETTES[name])
        self._sync_ui()
        self._changed()

    def _page_heat(self) -> QWidget:
        w = QWidget()
        f = QFormLayout(w)
        f.setContentsMargins(0, 0, 0, 0)
        f.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        f.addRow("Propiedad", self._bind_combo("heat_prop", _prop_combo(numeric_only=True, allow_empty=False)))
        grad = QComboBox()
        grad.addItem("Elegí un gradiente…", None)
        for name in HEAT_GRADIENTS:
            grad.addItem(name, name)

        def apply_grad(_i):
            name = grad.currentData()
            if name and not self._loading:
                self.design.heat_colors = list(HEAT_GRADIENTS[name])
                self._sync_ui()
                self._changed()
                grad.setCurrentIndex(0)
        grad.activated.connect(apply_grad)
        f.addRow("Gradiente", grad)
        self.heat_btns = [self._bind_color(f"heat_colors.{i}") for i in range(3)]
        three = self._bind_check("heat_three", "3 colores")
        three.toggled.connect(lambda _v: self._update_visibility())
        f.addRow("Colores", self._hbox(*self.heat_btns, 8, three))
        f.addRow("", self._bind_check("heat_log", "Escala logarítmica (para rangos enormes)"))
        f.addRow("Sin dato", self._bind_color("missing_color"))
        return w

    def _page_dict(self, attr: str, labels: dict) -> QWidget:
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        for i, (key, label) in enumerate(labels.items()):
            r, c = divmod(i, 2)
            g.addWidget(self._bind_color(f"{attr}.{key}"), r, c * 2)
            name = QLabel(label)
            name.setObjectName("Muted")
            g.addWidget(name, r, c * 2 + 1)
        return w

    def _section_legend(self) -> Section:
        s = Section("Leyenda")
        f = s.form
        f.addRow("", self._bind_check("show_legend", "Mostrar leyenda"))
        f.addRow("Posición", self._bind_combo("legend_position", LEGEND_POSITIONS))
        f.addRow("", self._bind_check("show_sample", "Casilla de ejemplo con la explicación"))
        el = QComboBox()
        el.setMaxVisibleItems(20)
        for e in repo.load():
            el.addItem(f"{e['z']} · {e['symbol']} · {e['name']}", e["z"])
        f.addRow("Elemento de ejemplo", self._bind_combo("sample_z", el))
        return s

    def _update_visibility(self) -> None:
        d = self.design
        order = ["category", "heatmap", "block", "phase", "none"]
        self.color_stack.setCurrentIndex(order.index(d.color_mode) if d.color_mode in order else 0)
        self.heat_btns[1].setVisible(d.heat_three)
        self.text_color_btn.setEnabled(not d.text_auto)

    # ------------------------------------------------------------------ barra inferior
    def _build_bottom(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("BottomBar")
        l = QHBoxLayout(bar)
        l.setContentsMargins(12, 8, 12, 8)
        l.setSpacing(8)
        for text, tip, fn in (("Abrir diseño…", "Ctrl O", self._open_design),
                              ("Guardar diseño…", "Ctrl S", self._save_design)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            l.addWidget(b)
        self.status = QLabel("")
        self.status.setObjectName("Status")
        l.addSpacing(12)
        l.addWidget(self.status, 1)
        copy = QPushButton("Copiar imagen")
        copy.clicked.connect(self._copy_image)
        l.addWidget(copy)
        if renderer.svg_available():
            svg = QPushButton("Exportar SVG")
            svg.clicked.connect(self._export_svg)
            l.addWidget(svg)
        self.dpi_combo = QComboBox()
        for dpi in (150, 300, 600):
            self.dpi_combo.addItem(f"{dpi} dpi", dpi)
        self.dpi_combo.setCurrentIndex(1)
        l.addWidget(self.dpi_combo)
        png = QPushButton("Exportar PNG")
        png.clicked.connect(self._export_png)
        l.addWidget(png)
        pdf = QPushButton("Exportar PDF")
        pdf.setObjectName("Primary")
        pdf.setToolTip("PDF vectorial (Ctrl E)")
        pdf.clicked.connect(self._export_pdf)
        l.addWidget(pdf)
        return bar

    # ------------------------------------------------------------------ acciones
    def _apply_preset(self, _i: int) -> None:
        name = self.preset_combo.currentData()
        if not name:
            return
        self.design = preset(name)
        self._sync_ui()
        self._changed()
        self.status.setText(f"Diseño «{name}» cargado.")
        self.preset_combo.setCurrentIndex(0)

    def _dir(self) -> str:
        return str(self.settings.value(DIR_KEY, str(Path.home() / "Documents")))

    def _remember_dir(self, path: str) -> None:
        self.settings.setValue(DIR_KEY, str(Path(path).parent))

    def _ask_path(self, ext: str, filt: str) -> str | None:
        base = (self.design.title or self.design.name or "tabla").strip()
        safe = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in base).strip() or "tabla"
        path, _ = QFileDialog.getSaveFileName(self, "Exportar", str(Path(self._dir()) / f"{safe}.{ext}"), filt)
        if not path:
            return None
        if not path.lower().endswith("." + ext):
            path += "." + ext
        self._remember_dir(path)
        return path

    def _done(self, ok: bool, path: str) -> None:
        if ok:
            self.status.setText(f"Listo: {path}")
            self._store_last()
        else:
            QMessageBox.warning(self, "No se pudo exportar", f"No se pudo escribir el archivo:\n{path}")

    def _export_pdf(self) -> None:
        if path := self._ask_path("pdf", "PDF (*.pdf)"):
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                self._done(renderer.export_pdf(self.design, path), path)
            finally:
                QApplication.restoreOverrideCursor()

    def _export_png(self) -> None:
        if path := self._ask_path("png", "Imagen PNG (*.png)"):
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                self._done(renderer.export_png(self.design, path, self.dpi_combo.currentData()), path)
            finally:
                QApplication.restoreOverrideCursor()

    def _export_svg(self) -> None:
        if path := self._ask_path("svg", "SVG (*.svg)"):
            self._done(renderer.export_svg(self.design, path), path)

    def _copy_image(self) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            img = renderer.render_image(self.design, 200)
            QGuiApplication.clipboard().setImage(img)
        finally:
            QApplication.restoreOverrideCursor()
        self.status.setText("Imagen copiada al portapapeles (200 dpi).")

    def _save_design(self) -> None:
        safe = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in self.design.name) or "diseño"
        path, _ = QFileDialog.getSaveFileName(self, "Guardar diseño", str(Path(self._dir()) / f"{safe}.json"),
                                              "Diseño de tabla (*.json)")
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        self.design.name = Path(path).stem
        self.design.save(path)
        self._remember_dir(path)
        self._store_last()
        self.status.setText(f"Diseño guardado: {path}")

    def _open_design(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Abrir diseño", self._dir(), "Diseño de tabla (*.json)")
        if not path:
            return
        try:
            self.design = TableDesign.load(path)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            QMessageBox.warning(self, "No se pudo abrir", f"El archivo no es un diseño válido.\n\n{exc}")
            return
        self._remember_dir(path)
        self._sync_ui()
        self._changed()
        self.status.setText(f"Diseño abierto: {Path(path).name}")

    def _store_last(self) -> None:
        self.settings.setValue(SETTINGS_KEY, self.design.to_json())

    def _load_last(self) -> TableDesign | None:
        raw = self.settings.value(SETTINGS_KEY)
        if not raw:
            return None
        try:
            return TableDesign.from_json(str(raw))
        except (ValueError, TypeError):
            return None

    def done(self, r: int) -> None:
        self._store_last()
        super().done(r)


def open_export_dialog(parent=None, design: TableDesign | None = None) -> int:
    """Abre el diálogo modal de exportación. Devuelve el resultado de `exec()`."""
    dlg = ExportDialog(parent, design)
    return dlg.exec()
