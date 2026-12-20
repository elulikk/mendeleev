"""Ventana principal sin marco (estilo MAGNETO): barra de título propia,
barra de herramientas, tabla periódica y panel de tarjeta / comparación."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QSplitter, QStackedWidget,
    QToolButton, QVBoxLayout, QWidget,
)

from ..core import repository as repo
from ..core.schema import PROP_BY_KEY, PROPERTIES, Kind
from . import settings as st
from . import theme as th
from .compare import MAX_COMPARE, CompareView
from .element_card import ElementCard, PropertySelector
from .logo import paint_logo
from .periodic_table import PeriodicTable
from .ribbon import Ribbon, RibbonGroup, big_button, set_glyph
from .scroll import ElementScroll
from .search import SearchPalette
from .temperature_bar import TemperatureBar

CELL_PRESETS: dict[str, tuple[str, ...]] = {
    "Lámina": ("lamina",),
    "Automático": ("auto",),
    "Esencial": ("atomic_weight", "electronegativity"),
    "Ficha": ("atomic_weight", "electron_config", "electronegativity", "phase", "density",
              "melting_point", "boiling_point"),
}

GRIP = 6  # px del borde para redimensionar

TAB_VISTA, TAB_TEMP, TAB_ELEMENTO, TAB_LAB, TAB_RADIO, TAB_EXPORTAR = range(6)

NUMERIC_PROPS = [p for p in PROPERTIES if p.kind is Kind.NUM and p.key != "z"]


class WinButton(QToolButton):
    """Botón de la barra de título con el glifo dibujado a mano."""

    def __init__(self, kind: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.setObjectName("WinClose" if kind == "close" else "WinBtn")
        self.setFixedSize(46, 34)
        self.setFocusPolicy(Qt.NoFocus)
        self.maximized = False

    def paintEvent(self, ev) -> None:
        super().paintEvent(ev)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor("#ffffff") if (self.kind == "close" and self.underMouse()) else QColor(th.current().text)
        p.setPen(QPen(col, 1.1))
        c = QPointF(self.width() / 2, self.height() / 2)
        d = 5.0
        if self.kind == "min":
            p.drawLine(QPointF(c.x() - d, c.y()), QPointF(c.x() + d, c.y()))
        elif self.kind == "max":
            if self.maximized:
                p.drawRect(QRectF(c.x() - d, c.y() - d + 2, 2 * d - 2, 2 * d - 2))
                p.drawPolyline([QPointF(c.x() - d + 2, c.y() - d), QPointF(c.x() + d, c.y() - d),
                                QPointF(c.x() + d, c.y() + d - 2)])
            else:
                p.drawRect(QRectF(c.x() - d, c.y() - d, 2 * d, 2 * d))
        else:
            p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
            p.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))
        p.end()


class LogoMark(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(22, 22)

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        paint_logo(p, QRectF(self.rect()), 0.1, tile=False)
        p.end()


class TitleBar(QWidget):
    def __init__(self, win: "MainWindow") -> None:
        super().__init__(win)
        self.win = win
        self.setObjectName("TitleBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(34)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(LogoMark())
        title = QLabel("Mendeleev")
        title.setObjectName("TitleText")
        lay.addWidget(title)
        self.subtitle = QLabel("· Tabla periódica")
        self.subtitle.setObjectName("Faint")
        lay.addWidget(self.subtitle)
        lay.addStretch(1)
        self.btn_min = WinButton("min")
        self.btn_max = WinButton("max")
        self.btn_close = WinButton("close")
        self.btn_min.setToolTip("Minimizar")
        self.btn_max.setToolTip("Maximizar")
        self.btn_close.setToolTip("Cerrar")
        self.btn_min.clicked.connect(win.showMinimized)
        self.btn_max.clicked.connect(win.toggle_maximized)
        self.btn_close.clicked.connect(win.close)
        for b in (self.btn_min, self.btn_max, self.btn_close):
            lay.addWidget(b)

    def mousePressEvent(self, ev) -> None:
        if ev.button() == Qt.LeftButton:
            handle = self.win.windowHandle()
            if handle:
                handle.startSystemMove()

    def mouseDoubleClickEvent(self, ev) -> None:
        if ev.button() == Qt.LeftButton:
            self.win.toggle_maximized()


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMouseTracking(True)
        self.setWindowTitle("Mendeleev")
        self.setMinimumSize(900, 560)
        self._compare: list[int] = []
        self._sizes_before_compare: list[int] | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(GRIP - 5, GRIP - 5, GRIP - 5, GRIP - 5)
        root.setSpacing(0)
        self._root_layout = root
        self.titlebar = TitleBar(self)
        root.addWidget(self.titlebar)
        self.temp_bar = TemperatureBar()
        root.addWidget(self._build_toolbar())

        self.table = PeriodicTable()
        self.card = ElementCard()
        self.card.setObjectName("CardPanel")
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        self.compare = CompareView()
        self.compare.setObjectName("CardPanel")
        self.compare.setAttribute(Qt.WA_StyledBackground, True)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.card)
        self.stack.addWidget(self.compare)
        self.stack.setMinimumWidth(th.px(330))

        table_pane = QWidget()
        table_pane.setObjectName("TablePane")
        table_pane.setAttribute(Qt.WA_StyledBackground, True)
        tl = QVBoxLayout(table_pane)
        tl.setContentsMargins(10, 8, 6, 6)
        tl.addWidget(self.table)
        self.table_pane = table_pane
        # pergamino flotante del elemento (encima de la tabla, no modal)
        self.scroll = ElementScroll(table_pane)
        table_pane.installEventFilter(self)

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(1)
        self.splitter.addWidget(table_pane)
        self.splitter.addWidget(self.stack)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setCollapsible(0, False)
        self.splitter.setCollapsible(1, False)
        root.addWidget(self.splitter, 1)

        self.palette = SearchPalette(self)
        self.toast_label = QLabel(self)
        self.toast_label.setObjectName("Toast")
        self.toast_label.hide()
        self._toast_timer = QTimer(self, singleShot=True, interval=1900, timeout=self.toast_label.hide)

        # señales
        self.table.elementSelected.connect(self._on_select)
        self.table.compareToggled.connect(self._toggle_compare)
        self.table.elementActivated.connect(self._open_3d)
        self.table.elementClicked.connect(self._open_scroll)
        self.table.backgroundClicked.connect(self.scroll.close_scroll)
        self.scroll.open3d.connect(self._open_3d)
        self.scroll.fullCard.connect(lambda: self.set_side_panel(True))
        self.card.toast.connect(self.show_toast)
        self.card.keysChanged.connect(self._refresh_compare)
        self.compare.closed.connect(self.clear_compare)
        self.compare.removeRequested.connect(self._toggle_compare)
        self.palette.chosen.connect(self._jump_to)
        self.temp_bar.changed.connect(self._on_temperature)
        th.manager().changed.connect(self._on_theme)

        for seq in ("Ctrl+K", "Ctrl+F"):
            QShortcut(QKeySequence(seq), self, activated=self.palette.open)
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self._escape)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_maximized)
        QShortcut(QKeySequence("Ctrl+T"), self, activated=self.toggle_theme)
        for seq, step in (("Ctrl++", 1), ("Ctrl+=", 1), ("Ctrl+-", -1)):
            QShortcut(QKeySequence(seq), self, activated=lambda s=step: self.step_text_scale(s))
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self.set_mode("category"))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self.set_mode("heat"))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self.set_mode("temp"))
        QShortcut(QKeySequence("F3"), self, activated=self._open_3d_selected)
        QShortcut(QKeySequence("Ctrl+Shift+C"), self, activated=self.card.copy_image)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self._export)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.open_lab)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.open_radio)
        QShortcut(QKeySequence("Ctrl+I"), self, activated=lambda: self.set_side_panel(not self.stack.isVisible()))
        copy = QShortcut(QKeySequence.Copy, self.table, activated=self.card.copy_text)
        copy.setContext(Qt.WidgetShortcut)

        self._restore()
        self._edge_state = Qt.Edges()
        self._override = False
        QApplication.instance().installEventFilter(self)

    # ----------------------------------------------------------- toolbar
    def _build_toolbar(self) -> QWidget:
        """Ribbon: Vista · Temperatura · Elemento · Exportar. Los controles conservan sus nombres de siempre."""
        rb = Ribbon()
        self.ribbon = rb

        # --- Vista
        self.mode_group = QButtonGroup(self)
        self.btn_cat = QPushButton("Categorías")
        self.btn_cat.setObjectName("SegLeft")
        self.btn_heat = QPushButton("Mapa de calor")
        self.btn_heat.setObjectName("Segment")
        self.btn_temp = QPushButton("Temperatura")
        self.btn_temp.setObjectName("SegRight")
        self.btn_cat.setToolTip("Colorear por categoría química (Ctrl+1)")
        self.btn_heat.setToolTip("Colorear según una propiedad numérica (Ctrl+2)")
        self.btn_temp.setToolTip("Ver el estado de cada elemento a una temperatura que elegís (Ctrl+3)")
        seg = QHBoxLayout()
        seg.setSpacing(0)
        for b in (self.btn_cat, self.btn_heat, self.btn_temp):
            b.setCheckable(True)
            self.mode_group.addButton(b)
            seg.addWidget(b)
        self.btn_cat.clicked.connect(lambda: self.set_mode("category"))
        self.btn_heat.clicked.connect(lambda: self.set_mode("heat"))
        self.btn_temp.clicked.connect(lambda: self.set_mode("temp"))

        self.heat_combo = QComboBox()
        self.heat_combo.setMinimumWidth(th.px(230))
        self.heat_combo.setMaxVisibleItems(20)
        for p in NUMERIC_PROPS:
            self.heat_combo.addItem(p.label, p.key)
        self.heat_combo.currentIndexChanged.connect(self._on_heat_prop)
        self.log_check = QCheckBox("Escala log")
        self.log_check.setToolTip("Escala logarítmica: útil cuando los valores abarcan varios órdenes de magnitud")
        self.log_check.toggled.connect(self._on_log)
        hv = QVBoxLayout()
        hv.setSpacing(6)
        hv.addWidget(self.heat_combo)
        hv.addWidget(self.log_check)
        self.heat_group = RibbonGroup("Propiedad del mapa de calor", hv)

        self.cell_btn = QPushButton()
        self.cell_btn.setMinimumWidth(th.px(190))
        self.cell_btn.setToolTip("Qué datos se ven en cada casilla: elegí los que quieras, la casilla se agranda sola")
        self.cell_btn.clicked.connect(self._open_cell_selector)
        self.cell_group = RibbonGroup("En la casilla", self.cell_btn)

        self.theme_btn = big_button("◐", "Tema", "Cambiar de tema: pergamino, oscuro y claro (Ctrl+T)")
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.panel_btn = big_button("▤", "Ficha lateral", "Mostrar u ocultar el panel con todas las propiedades (Ctrl+I)")
        self.panel_btn.setCheckable(True)
        self.panel_btn.clicked.connect(lambda on: self.set_side_panel(on))
        self.legend_check = QCheckBox("Leyenda")
        self.legend_check.setToolTip("Mostrar la leyenda de colores de la tabla")
        self.legend_below_check = QCheckBox("Leyenda abajo")
        self.legend_below_check.setToolTip("La leyenda va en su propia franja debajo de la tabla; "
                                           "si no, en el hueco de arriba al centro")
        self.explain_check = QCheckBox("Casilla explicada")
        self.explain_check.setToolTip("Con la casilla «Lámina»: la casilla grande con flechas que explica cada dato")
        self.legend_check.toggled.connect(lambda on: self._set_overlays(legend=on))
        self.explain_check.toggled.connect(lambda on: self._set_overlays(explain=on))
        self.legend_below_check.toggled.connect(lambda on: self._set_overlays(below=on))
        self.text_combo = QComboBox()
        for key, label in th.TEXT_SCALE_LABELS.items():
            self.text_combo.addItem(label, key)
        self.text_combo.setCurrentIndex(self.text_combo.findData(th.text_scale_key()))
        self.text_combo.setToolTip("Tamaño de la letra en toda la app (Ctrl+más / Ctrl+menos)")
        self.text_combo.currentIndexChanged.connect(lambda _i: self.set_text_scale(self.text_combo.currentData()))
        text_lbl = QLabel("Tamaño de letra")
        text_lbl.setObjectName("Muted")
        tv = QVBoxLayout()
        tv.setSpacing(4)
        tv.addWidget(text_lbl)
        tv.addWidget(self.text_combo)
        ov = QVBoxLayout()
        ov.setSpacing(6)
        ov.addWidget(self.legend_check)
        ov.addWidget(self.legend_below_check)
        ov.addWidget(self.explain_check)
        rb.add_tab("Vista", RibbonGroup("Colorear por", seg), self.heat_group, self.cell_group,
                   RibbonGroup("Sobre la tabla", ov),
                   RibbonGroup("Apariencia", self.theme_btn, self.panel_btn, tv))

        # --- Temperatura (slider)
        rb.add_tab("Temperatura", RibbonGroup("Ver cómo se derriten y evaporan los elementos", self.temp_bar))

        # --- Elemento
        self.view3d_btn = big_button("🧊", "Ver en 3D", "Muestra 3D del elemento elegido (F3, o doble clic en la tabla)",
                                     accent=True)
        self.view3d_btn.clicked.connect(self._open_3d_selected)
        self.copy_text_btn = big_button("⧉", "Copiar texto", "Copiar los datos de la tarjeta como texto (Ctrl+C)")
        self.copy_img_btn = big_button("▣", "Copiar imagen", "Copiar la tarjeta como imagen (Ctrl+Shift+C)")
        self.copy_text_btn.clicked.connect(lambda: self.card.copy_text())
        self.copy_img_btn.clicked.connect(lambda: self.card.copy_image())
        self.clear_cmp_btn = big_button("⇄", "Salir de comparar", "Volver a la tarjeta (Esc)")
        self.clear_cmp_btn.clicked.connect(self.clear_compare)
        hint = QLabel("Ctrl+clic en 2–4 elementos\npara comparar sus propiedades")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        hint.setMaximumWidth(th.px(220))
        hint.setToolTip("Mantené Ctrl y hacé clic en 2, 3 o 4 casillas. La comparación destaca el valor mayor cuando corresponde.")
        self.search_btn = big_button("⌕", "Buscar", "Buscar por nombre, símbolo, categoría, descubridor, año… (Ctrl+K)")
        self.search_btn.clicked.connect(lambda: self.palette.open())
        rb.add_tab("Elemento",
                   RibbonGroup("Muestra", self.view3d_btn),
                   RibbonGroup("Tarjeta", self.copy_text_btn, self.copy_img_btn),
                   RibbonGroup("Comparar", hint, self.clear_cmp_btn),
                   RibbonGroup("Ir a", self.search_btn))

        # --- Laboratorio
        self.lab_btn = big_button("⚗", "Abrir laboratorio",
                                  "Mezclá hasta 4 reactivos; ajustá cantidades, temperatura, presión, catalizador y chispa (Ctrl+L)",
                                  accent=True)
        self.lab_btn.clicked.connect(self.open_lab)
        lab_hint = QLabel("Arrastrá elementos al recipiente. Ajustá cantidad, temperatura y condiciones antes de mezclar.")
        lab_hint.setObjectName("Muted")
        lab_hint.setWordWrap(True)
        lab_hint.setMaximumWidth(th.px(245))
        lab_hint.setToolTip("También podés arrastrar elementos desde la tabla o buscarlos en el estante del laboratorio.")
        rb.add_tab("Laboratorio", RibbonGroup("Mesa de mezcla", self.lab_btn), RibbonGroup("Cómo se usa", lab_hint))

        # --- Radiactividad
        self.radio_btn = big_button("☢", "Abrir radiactividad",
                                    "Decaimiento, cadenas, blindaje, datación y Rutherford (Ctrl+R)", accent=True)
        self.radio_btn.clicked.connect(self.open_radio)
        radio_hint = QLabel("Explorá el decaimiento, las cadenas, los blindajes, la datación y el experimento de Rutherford.")
        radio_hint.setObjectName("Muted")
        radio_hint.setWordWrap(True)
        radio_hint.setMaximumWidth(th.px(245))
        radio_hint.setToolTip("Incluye animación de decaimiento, cadenas de nucleidos, blindajes y dosis, datación C-14/U–Pb y el experimento de Rutherford.")
        rb.add_tab("Radiactividad", RibbonGroup("Isótopos", self.radio_btn), RibbonGroup("Qué hay", radio_hint))

        # --- Exportar
        self.export_btn = big_button("🖨", "Exportar tabla…", "Exportar la tabla a PDF o PNG (Ctrl+E)", accent=True)
        self.export_btn.clicked.connect(self._export)
        rb.add_tab("Exportar", RibbonGroup("Tabla periódica a medida", self.export_btn))

        # --- siempre visibles, a la derecha de las pestañas
        self.view3d_head = QPushButton("🧊  Ver en 3D")
        self.view3d_head.setObjectName("Primary")
        self.view3d_head.setToolTip("Muestra 3D del elemento elegido (F3, o doble clic en la tabla)")
        self.view3d_head.clicked.connect(self._open_3d_selected)
        rb.add_head_widget(self.view3d_head)
        self.head_search = QPushButton("⌕   Buscar elemento…        Ctrl+K")
        self.head_search.setObjectName("SearchBtn")
        self.head_search.clicked.connect(lambda: self.palette.open())
        rb.add_head_widget(self.head_search)
        rb.currentChanged.connect(self._on_ribbon_tab)
        return rb

    # ------------------------------------------------------------- estado
    def _restore(self) -> None:
        t = st.get_str("ui/theme", "pergamino")
        self._apply_theme_button(t)
        heat = st.get_str("table/heat_prop", "electronegativity")
        i = max(0, self.heat_combo.findData(heat))
        self.heat_combo.blockSignals(True)
        self.heat_combo.setCurrentIndex(i)
        self.heat_combo.blockSignals(False)
        key = self.heat_combo.currentData()
        log_default = PeriodicTable.suggest_log(key)
        log = st.get_bool(f"table/log/{key}", log_default)
        self.log_check.blockSignals(True)
        self.log_check.setChecked(log)
        self.log_check.blockSignals(False)
        self.table.set_heat_key(key, log)
        saved = st.get_list("table/cell_keys")
        if saved is None:   # versión anterior: un solo dato
            saved = [st.get_str("table/cell_value", "auto")]
        if not st.get_bool("table/lamina_migrated", False):   # la lámina pasa a ser la casilla por defecto
            st.put("table/lamina_migrated", True)
            saved = ["lamina"]
            st.put_list("table/cell_keys", saved)
        self._set_cell_keys(saved, save=False)
        legend, explain = st.get_bool("table/show_legend", True), st.get_bool("table/show_explain", True)
        below = st.get_bool("table/legend_below", True)
        for box, on in ((self.legend_check, legend), (self.explain_check, explain), (self.legend_below_check, below)):
            box.blockSignals(True)
            box.setChecked(on)
            box.blockSignals(False)
        self.table.set_overlays(legend=legend, explain=explain, below=below)
        self.temp_bar.set_unit(st.get_str("table/temp_unit", "C"))
        self.temp_bar.set_kelvin(float(st.get_str("table/temp_k", "298.15") or 298.15))
        self.set_mode(st.get_str("table/mode", "category"), save=False)

        z = st.get_int("element/last", 26)
        if not 1 <= z <= len(repo.load()):
            z = 26
        self.table.select(z, emit=False)
        self.card.set_element(repo.by_z(z))
        self.temp_bar.set_element(z)

        geo = st.store().value("window/geometry")
        if isinstance(geo, QByteArray) and not geo.isEmpty():
            self.restoreGeometry(geo)
        else:
            self.resize(1480, 860)
        split = st.store().value("window/splitter")
        if isinstance(split, QByteArray) and not split.isEmpty():
            self.splitter.restoreState(split)
        else:
            self.splitter.setSizes([1060, th.px(400)])
        # el panel lateral arranca oculto: la info se ve en el pergamino al hacer clic
        self._panel_before_compare: bool | None = None
        self.set_side_panel(st.get_bool("ui/side_panel", False), save=False)

    def _set_overlays(self, *, legend: bool | None = None, explain: bool | None = None,
                      below: bool | None = None) -> None:
        self.table.set_overlays(legend=legend, explain=explain, below=below)
        if below is not None:
            st.put("table/legend_below", below)
        if legend is not None:
            st.put("table/show_legend", legend)
        if explain is not None:
            st.put("table/show_explain", explain)

    def start_maximized(self) -> bool:
        return st.get_bool("window/maximized", False)

    def closeEvent(self, ev) -> None:
        s = st.store()
        s.setValue("window/maximized", self.isMaximized())
        if not self.isMaximized():
            s.setValue("window/geometry", self.saveGeometry())
        s.setValue("window/splitter", self.splitter.saveState())
        s.setValue("element/last", self.table.selected())
        s.setValue("table/temp_k", str(self.temp_bar.kelvin()))
        s.setValue("table/temp_unit", self.temp_bar.unit_code())
        super().closeEvent(ev)

    # ------------------------------------------------------------- modos
    def set_mode(self, mode: str, save: bool = True) -> None:
        if mode not in ("category", "heat", "temp"):
            mode = "category"
        {"category": self.btn_cat, "heat": self.btn_heat, "temp": self.btn_temp}[mode].setChecked(True)
        heat = mode == "heat"
        self.heat_group.setVisible(heat)
        if mode == "temp":
            self.table.set_temperature(self.temp_bar.kelvin())
            self.ribbon.set_current(TAB_TEMP, silent=True)
        elif self.ribbon.current() == TAB_TEMP:
            self.ribbon.set_current(TAB_VISTA, silent=True)
        self.table.set_mode(mode)
        if save:
            st.put("table/mode", mode)

    def _on_heat_prop(self, _i: int) -> None:
        key = self.heat_combo.currentData()
        st.put("table/heat_prop", key)
        log = st.get_bool(f"table/log/{key}", PeriodicTable.suggest_log(key))
        self.log_check.blockSignals(True)
        self.log_check.setChecked(log)
        self.log_check.blockSignals(False)
        self.table.set_heat_key(key, log)
        if self.table.mode() != "heat":
            self.set_mode("heat")

    def _on_ribbon_tab(self, i: int) -> None:
        """Entrar a la pestaña Temperatura activa el modo; las demás no tocan el modo."""
        if i == TAB_TEMP and self.table.mode() != "temp":
            self.set_mode("temp")

    def _open_3d_selected(self) -> None:
        z = self.table.selected()
        if z:
            self._open_3d(z)

    def _on_temperature(self, k: float) -> None:
        self.table.set_temperature(k)

    def _on_log(self, on: bool) -> None:
        st.put(f"table/log/{self.heat_combo.currentData()}", on)
        self.table.set_log(on)

    def _set_cell_keys(self, keys, save: bool = True) -> None:
        keys = [k for k in keys if k in ("auto", "lamina") or k in PROP_BY_KEY]
        if "lamina" in keys:
            keys = ["lamina"]    # la lámina tiene su disposición fija
        keys = [k for k in dict.fromkeys(keys) if k != "none"]
        if save:
            st.put_list("table/cell_keys", keys or ["none"])
        self.table.set_cell_keys(keys)
        self.explain_check.setEnabled("lamina" in keys)   # la casilla explicada es solo de la lámina
        names =[{"auto": "Automático", "lamina": "Lámina"}.get(k) or PROP_BY_KEY[k].short for k in keys]
        if not names:
            text = "Nada"
        elif len(names) <= 2:
            text = ", ".join(names)
        else:
            text = f"{names[0]} y {len(names) - 1} más"
        self.cell_btn.setText(f"{text}  ▾")
        self._cell_keys = keys

    def _open_cell_selector(self) -> None:
        pop = PropertySelector(self._cell_keys, self, title="Datos en la casilla", presets=CELL_PRESETS,
                               hint="Se guarda solo. Con muchos datos la casilla se agranda; impresa (Exportar) entran todos.")
        pop.changed.connect(self._set_cell_keys)
        pos = self.cell_btn.mapToGlobal(QPoint(0, self.cell_btn.height() + 4))
        screen = self.screen().availableGeometry()
        pos.setX(min(pos.x(), screen.right() - pop.width() - 4))
        pos.setY(min(pos.y(), screen.bottom() - pop.height() - 4))
        pop.move(pos)
        pop.show()

    # -------------------------------------------------------- panel lateral
    def set_side_panel(self, on: bool, save: bool = True) -> None:
        """Muestra u oculta la ficha lateral (tarjeta / comparación)."""
        if on and not self.stack.isVisible():
            sizes = self.splitter.sizes()
            self.stack.setVisible(True)
            want = th.px(400)
            if len(sizes) == 2 and sizes[1] < want - 20:   # angosto para la letra actual
                total = sum(sizes)
                self.splitter.setSizes([total - want, want])
            self.card.set_element(repo.by_z(self.table.selected()))
        elif not on:
            self.stack.setVisible(False)
        self.panel_btn.setChecked(on)
        if save:
            st.put("ui/side_panel", on)
        QTimer.singleShot(0, self.scroll.reposition)

    # ------------------------------------------------------------ pergamino
    def _open_scroll(self, z: int) -> None:
        r = self.table.cell_rect(z)
        anchor = QRectF(self.table.mapTo(self.table_pane, r.topLeft().toPoint()), r.size())
        self.scroll.show_element(repo.by_z(z), anchor)

    # -------------------------------------------------------------- tema
    def toggle_theme(self) -> None:
        order = th.THEME_ORDER
        cur = th.current().name
        name = order[(order.index(cur) + 1) % len(order)] if cur in order else order[0]
        st.put("ui/theme", name)
        th.manager().set_theme(name)

    def set_text_scale(self, key: str) -> None:
        """Tamaño de la letra de toda la app (se guarda y se aplica al instante)."""
        if key not in th.TEXT_SCALES or key == th.text_scale_key():
            return
        st.put("ui/text_scale", key)
        th.set_text_scale(key)
        self.heat_combo.setMinimumWidth(th.px(230))
        self.cell_btn.setMinimumWidth(th.px(190))
        self.stack.setMinimumWidth(th.px(330))
        sizes = self.splitter.sizes()
        if self.stack.isVisible() and len(sizes) == 2 and sizes[1] < th.px(400) - 20:
            self.splitter.setSizes([sum(sizes) - th.px(400), th.px(400)])
        i = self.text_combo.findData(key)
        if i != self.text_combo.currentIndex():
            self.text_combo.blockSignals(True)
            self.text_combo.setCurrentIndex(i)
            self.text_combo.blockSignals(False)
        self.show_toast(f"Texto: {th.TEXT_SCALE_LABELS[key].lower()}")

    def step_text_scale(self, step: int) -> None:
        keys = list(th.TEXT_SCALES)
        i = keys.index(th.text_scale_key()) + step
        if 0 <= i < len(keys):
            self.set_text_scale(keys[i])

    def _apply_theme_button(self, name: str) -> None:
        order = th.THEME_ORDER
        nxt = order[(order.index(name) + 1) % len(order)] if name in order else order[0]
        glyph = {"pergamino": "📜", "oscuro": "☾", "claro": "☀"}[nxt]
        label = th.THEME_LABELS[nxt]
        set_glyph(self.theme_btn, glyph, f"Tema {label.lower()}")
        self.theme_btn.setToolTip(f"Pasar al tema {label.lower()} (Ctrl+T)")

    def _on_theme(self, t: th.Theme) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.instance().setStyleSheet(th.stylesheet(t))
        self._apply_theme_button(t.name)
        for b in (self.titlebar.btn_min, self.titlebar.btn_max, self.titlebar.btn_close):
            b.update()

    # --------------------------------------------------------- selección
    def _on_select(self, z: int) -> None:
        self.card.set_element(repo.by_z(z))
        st.put("element/last", z)
        if self.scroll.is_open() and self.scroll.z() != z:
            self.scroll.show_element(repo.by_z(z))   # con las flechas el pergamino sigue al elemento
        self.temp_bar.set_element(z)
        if self._compare:
            self.clear_compare()

    def _open_3d(self, z: int) -> None:
        """Doble clic: vista 3D de la muestra (módulo cargado recién acá, no suma al arranque)."""
        from .viewer3d import open_viewer
        t_k = self.temp_bar.kelvin() if self.table.mode() == "temp" else None
        open_viewer(self, z, t_k)

    def _jump_to(self, z: int) -> None:
        self.clear_compare()
        self.table.select(z)
        self.table.setFocus()

    def _toggle_compare(self, z: int) -> None:
        cur = list(self._compare)
        if not cur and self.table.selected() and self.table.selected() != z:
            cur = [self.table.selected()]
        if z in cur:
            cur.remove(z)
        elif len(cur) >= MAX_COMPARE:
            self.show_toast(f"Podés comparar hasta {MAX_COMPARE} elementos")
            return
        else:
            cur.append(z)
        self._compare = cur
        self.table.set_compare(cur)
        self._refresh_compare()

    def _refresh_compare(self, *_):
        if len(self._compare) >= 2:
            self.compare.set_data(self._compare, self.card.keys())
            if self.stack.currentWidget() is not self.compare:
                self._panel_before_compare = self.stack.isVisible()
                self.scroll.close_scroll()
                self.set_side_panel(True, save=False)
                self._sizes_before_compare = self.splitter.sizes()
            self.stack.setCurrentWidget(self.compare)
            self._fit_compare()
        else:
            self.stack.setCurrentWidget(self.card)
            if len(self._compare) == 1:
                z = self._compare[0]
                self.card.set_element(repo.by_z(z))

    def _fit_compare(self) -> None:
        """Ensancha el panel para que las columnas entren sin scroll horizontal."""
        total = sum(self.splitter.sizes())
        want = min(CompareView.preferred_width(len(self._compare)), int(total * 0.62))
        if self.splitter.sizes()[1] < want:
            self.splitter.setSizes([total - want, want])

    def clear_compare(self) -> None:
        if not self._compare:
            return
        self._compare = []
        self.table.set_compare([])
        self.stack.setCurrentWidget(self.card)
        if self._sizes_before_compare:
            self.splitter.setSizes(self._sizes_before_compare)
            self._sizes_before_compare = None
        if self._panel_before_compare is False:
            self.set_side_panel(False, save=False)
        self._panel_before_compare = None

    def _escape(self) -> None:
        if self.palette.isVisible():
            self.palette.close_palette()
        elif self.scroll.is_open():
            self.scroll.close_scroll()
        elif self._compare:
            self.clear_compare()
        elif not self.table.clear_span():
            self.table.set_highlight(None)

    # ------------------------------------------------------------ varios
    def open_lab(self) -> None:
        """Laboratorio (módulo cargado recién acá, no suma al arranque)."""
        from .lab import open_lab

        open_lab(self)

    def open_radio(self) -> None:
        """Radiactividad (módulo cargado recién acá, no suma al arranque)."""
        from .radio import open_radio

        open_radio(self)

    def _export(self) -> None:
        try:
            from mendeleev_app.export import open_export_dialog
        except ImportError:
            self.show_toast("Exportar tabla: próximamente")
            return
        try:
            open_export_dialog(self)
        except TypeError:
            open_export_dialog()

    def show_toast(self, text: str) -> None:
        self.toast_label.setText(text)
        self.toast_label.adjustSize()
        self.toast_label.move((self.width() - self.toast_label.width()) // 2,
                              self.height() - self.toast_label.height() - 28)
        self.toast_label.show()
        self.toast_label.raise_()
        self._toast_timer.start()

    def toggle_maximized(self) -> None:
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def changeEvent(self, ev) -> None:
        if ev.type() == ev.Type.WindowStateChange:
            m = self.isMaximized()
            self.titlebar.btn_max.maximized = m
            self.titlebar.btn_max.setToolTip("Restaurar" if m else "Maximizar")
            self.titlebar.btn_max.update()
            g = 0 if m else GRIP - 5
            self._root_layout.setContentsMargins(g, g, g, g)
        super().changeEvent(ev)

    def resizeEvent(self, ev) -> None:
        if self.palette.isVisible():
            self.palette.setGeometry(self.rect())
        super().resizeEvent(ev)

    # ------------------------------------------- redimensionar sin marco
    def _edges(self, pos) -> Qt.Edges:
        if self.isMaximized():
            return Qt.Edges()
        x, y, w, h = pos.x(), pos.y(), self.width(), self.height()
        e = Qt.Edges()
        if x < GRIP:
            e |= Qt.LeftEdge
        if x > w - GRIP:
            e |= Qt.RightEdge
        if y < GRIP:
            e |= Qt.TopEdge
        if y > h - GRIP:
            e |= Qt.BottomEdge
        return e

    _CURSORS = {
        Qt.LeftEdge: Qt.SizeHorCursor, Qt.RightEdge: Qt.SizeHorCursor,
        Qt.TopEdge: Qt.SizeVerCursor, Qt.BottomEdge: Qt.SizeVerCursor,
    }

    def eventFilter(self, obj, ev) -> bool:
        """Filtro a nivel aplicación: detecta los bordes aunque el mouse esté sobre un hijo."""
        et = ev.type()
        if obj is getattr(self, "table_pane", None) and et == QEvent.Resize:
            self.scroll.reposition()
            return False
        if et not in (QEvent.MouseMove, QEvent.MouseButtonPress) or not isinstance(obj, QWidget):
            return False
        if obj.window() is not self:
            return False
        pos = self.mapFromGlobal(ev.globalPosition().toPoint())
        e = self._edges(QPointF(pos))
        if et == QEvent.MouseMove and not ev.buttons():
            if e != self._edge_state:
                self._edge_state = e
                if e in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
                    cur = Qt.SizeFDiagCursor
                elif e in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
                    cur = Qt.SizeBDiagCursor
                else:
                    cur = self._CURSORS.get(e)
                if self._override:
                    QApplication.restoreOverrideCursor()
                    self._override = False
                if cur is not None:
                    QApplication.setOverrideCursor(cur)
                    self._override = True
            return False
        if et == QEvent.MouseButtonPress and e and ev.button() == Qt.LeftButton and self.windowHandle():
            self.windowHandle().startSystemResize(e)
            return True
        return False

    def leaveEvent(self, ev) -> None:
        if self._override:
            QApplication.restoreOverrideCursor()
            self._override = False
            self._edge_state = Qt.Edges()
        super().leaveEvent(ev)

    def sizeHint(self) -> QSize:
        return QSize(1480, 860)
