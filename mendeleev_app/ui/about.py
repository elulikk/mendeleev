"""«Acerca de», novedades y atajos: nombre, versión, créditos (Tiniebla Studio) y el changelog dentro de la app.

Se abre con F1 o con el botón ⓘ de la cinta. El changelog se lee de `CHANGELOG.md`
(en el .exe viaja junto a la app) con `core.changelog`, que lo separa por versión y aparta
el detalle técnico. La primera vez que se abre una versión nueva, se muestran solas sus novedades.
"""
from __future__ import annotations

import html
import platform
import re
import sys
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QSplitter, QTabWidget, QTextBrowser, QToolButton, QVBoxLayout, QWidget,
)

from .. import APP_NAME, __version__
from ..core import changelog as cl
from . import settings as st
from . import theme as th

STUDIO = "Tiniebla Studio"
PLACE = "San Martín de los Andes, Argentina"
LANDING = "https://elulikk.github.io/tiniebla/mendeleev/"
REPO = "https://github.com/elulikk/mendeleev"
SEEN_KEY = "about/version_vista"

TAB_ABOUT, TAB_NEWS, TAB_KEYS = range(3)

SHORTCUTS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("Tabla", (
        ("Clic", "Abrir el pergamino del elemento"),
        ("Doble clic · F3", "Ver la muestra en 3D"),
        ("Ctrl + clic", "Sumar o quitar de la comparación (hasta 4)"),
        ("← → ↑ ↓", "Moverse por la tabla"),
        ("Ctrl+C", "Copiar los datos del elemento como texto"),
        ("Ctrl+Shift+C", "Copiar la ficha como imagen"),
        ("Esc", "Cerrar el pergamino o salir de comparar"),
    )),
    ("Vista", (
        ("Ctrl+1 · Ctrl+2 · Ctrl+3", "Colorear por categoría, mapa de calor o temperatura"),
        ("Arrastrar en la barra de colores", "Mapa de calor: ver solo los elementos de ese rango (clic o Esc lo saca)"),
        ("Ctrl+T", "Cambiar de tema: pergamino, oscuro y claro"),
        ("Ctrl+más · Ctrl+menos", "Agrandar o achicar la letra"),
        ("Ctrl+I", "Mostrar u ocultar la ficha lateral"),
        ("F11", "Maximizar o restaurar la ventana"),
    )),
    ("Herramientas", (
        ("Ctrl+K · Ctrl+F", "Buscar un elemento por nombre, símbolo, categoría, descubridor, año…"),
        ("Ctrl+L", "Abrir el laboratorio"),
        ("Ctrl+Enter", "Mezclar (dentro del laboratorio)"),
        ("Ctrl+E", "Exportar la tabla a PDF, PNG o SVG"),
        ("F1", "Esta ventana: acerca de, novedades y atajos"),
    )),
)


def changelog_path() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / "CHANGELOG.md"


def releases() -> list[cl.Release]:
    try:
        return cl.parse(changelog_path().read_text(encoding="utf-8"))
    except OSError:
        return []


def changelog_markdown(max_sections: int = 4) -> str:
    """Las secciones más nuevas del changelog en markdown (se conserva para quien lo use)."""
    try:
        text = changelog_path().read_text(encoding="utf-8")
    except OSError:
        return "_No se encontró el registro de cambios._"
    parts = re.split(r"(?m)^## ", text)
    sections = ["## " + p for p in parts[1:max_sections + 1]]
    return "\n".join(sections) if sections else text


# ------------------------------------------------------------------ HTML de novedades
def _kind_colors(t: th.Theme) -> dict[str, str]:
    # sin amarillos: verde, azul, naranja quemado y rojo
    if t.dark:
        return {"new": "#5cc98a", "changed": "#7aa7ff", "fixed": "#f0965a", "removed": t.danger}
    if t.paper:
        return {"new": "#3f7a4c", "changed": "#3e5f8f", "fixed": "#a5541f", "removed": t.danger}
    return {"new": "#2f8a52", "changed": "#2f62b0", "fixed": "#b6561c", "removed": t.danger}


def _inline(md: str, t: th.Theme) -> str:
    s = html.escape(md, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"`([^`]+)`", rf"<span style='font-family:Consolas,monospace; color:{t.text_muted}'>\1</span>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", rf"<a href='\2' style='color:{t.accent}'>\1</a>", s)
    return s


def _item_html(it: cl.Item, t: th.Theme, tech: bool, query_words: list[str]) -> str:
    text = it.text if tech else it.plain
    body = _inline(text, t)
    for w in query_words:
        body = re.sub(rf"(?i)(?<![<\w/])({re.escape(w)})(?![^<]*>)",
                      rf"<span style='background:{t.surface_alt}; color:{t.accent}'>\1</span>", body)
    kids = [c for c in it.children if tech or not c.tech]
    sub = ""
    if kids:
        sub = "<ul style='margin-top:4px; margin-bottom:0'>" + "".join(
            f"<li style='margin-bottom:5px'>{_inline(c.text if tech else c.plain, t)}</li>" for c in kids) + "</ul>"
    return f"<li style='margin-bottom:9px'>{body}{sub}</li>"


def _section_html(sec: cl.Section, items: list[cl.Item], t: th.Theme, tech: bool, words: list[str]) -> str:
    col = _kind_colors(t).get(sec.color_key, t.accent)
    head = (f"<p style='margin:16px 0 6px 0'><span style='color:{col}; font-weight:700; "
            f"letter-spacing:1px'>●&nbsp; {sec.label.upper()}</span>"
            f"<span style='color:{t.text_faint}'>&nbsp;&nbsp;{len(items)}</span></p>")
    return head + "<ul style='margin-top:0'>" + "".join(_item_html(i, t, tech, words) for i in items) + "</ul>"


def release_html(rel: cl.Release, t: th.Theme, tech: bool = False) -> str:
    display = f"font-family:\"{t.display_family}\";" if t.display_family else "font-weight:700;"
    parts = [f"<p style='margin:0'><span style='font-size:20pt; {display} color:{t.text}'>{rel.title}</span>"
             f"<br><span style='color:{t.text_muted}'>{rel.nice_date} · {rel.count(tech)} cambios</span></p>"]
    if rel.unreleased:
        parts.append(f"<p style='color:{t.text_muted}'><i>Lo que ya está hecho y sale en la próxima versión.</i></p>")
    for sec in rel.sections:
        items = [i for i in sec.items if tech or not i.tech]
        if items:
            parts.append(_section_html(sec, items, t, tech, []))
    return "".join(parts)


def search_html(rels: list[cl.Release], query: str, t: th.Theme, tech: bool = False) -> str:
    hits = cl.search(rels, query, tech)
    words = [w for w in query.split() if w]
    if not hits:
        return (f"<p style='color:{t.text_muted}'>No hay novedades con «{html.escape(query)}».<br>"
                "Probá con otra palabra, por ejemplo «pergamino», «3D» o «laboratorio».</p>")
    parts = [f"<p style='color:{t.text_muted}; margin:0'>{len(hits)} resultado{'s' if len(hits) != 1 else ''} "
             f"para «{html.escape(query)}»</p>"]
    current = None
    for rel, sec, it in hits:
        if rel is not current:
            current = rel
            parts.append(f"<p style='margin:16px 0 4px 0; font-weight:700; color:{t.text}'>{rel.title}"
                         f"<span style='color:{t.text_faint}; font-weight:400'> · {rel.nice_date}</span></p>")
        col = _kind_colors(t).get(sec.color_key, t.accent)
        parts.append(f"<ul style='margin-top:0; margin-bottom:0'><li style='margin-bottom:8px'>"
                     f"<span style='color:{col}; font-weight:700'>{sec.label}:</span> "
                     + _item_html(it, t, tech, words)[len("<li style='margin-bottom:9px'>"):-5]
                     + "</li></ul>")
    return "".join(parts)


def shortcuts_html(t: th.Theme) -> str:
    out = []
    for group, rows in SHORTCUTS:
        out.append(f"<p style='margin:14px 0 6px 0; color:{t.accent}; font-weight:700; letter-spacing:1px'>"
                   f"{group.upper()}</p><table cellspacing='0' cellpadding='5' width='100%'>")
        for keys, what in rows:
            ks = f"<span style='color:{t.text_faint}'>&nbsp;o&nbsp;</span>".join(
                f"<span style='background:{t.surface_alt}; color:{t.text}; font-family:Consolas,monospace; "
                f"font-weight:700'>&nbsp;{html.escape(k.strip())}&nbsp;</span>"
                for k in keys.split(" · "))
            out.append(f"<tr><td width='42%'>{ks}</td><td style='color:{t.text}'>{html.escape(what)}</td></tr>")
        out.append("</table>")
    return "".join(out)


def system_info() -> str:
    import PySide6
    from PySide6.QtCore import qVersion

    frozen = "ejecutable (.exe)" if getattr(sys, "frozen", False) else "desde el código"
    return (f"{APP_NAME} {__version__} · {frozen}\n"
            f"Python {platform.python_version()} · PySide6 {PySide6.__version__} · Qt {qVersion()}\n"
            f"{platform.system()} {platform.release()} ({platform.version()}) · {platform.machine()}")


def _stats() -> str:
    parts = ["118 elementos"]
    try:
        from ..core.schema import PROPERTIES
        parts.append(f"{len(PROPERTIES)} propiedades")
    except Exception:   # noqa: BLE001 - un dato decorativo nunca rompe el diálogo
        pass
    try:
        from ..core import lab
        parts.append(f"{len(lab.catalog())} reacciones")
    except Exception:   # noqa: BLE001
        pass
    parts.append("3 temas")
    return " · ".join(parts)


# ------------------------------------------------------------------ diálogo
class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("AboutDialog")
        self.setWindowTitle(f"Acerca de {APP_NAME}")
        self.resize(th.px(900), th.px(700))
        self.setMinimumSize(640, 520)
        t = self._t = th.current()
        self._rels = releases()

        frame = QFrame(self)
        frame.setObjectName("AboutFrame")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(40, 30, 40, 24) if t.paper else lay.setContentsMargins(26, 22, 26, 18)
        lay.setSpacing(12)

        # --- cabecera: logo + nombre + versión
        head = QHBoxLayout()
        head.setSpacing(18)
        logo = QLabel()
        size = th.px(76)
        try:
            from .logo import render_icon_image
            img = render_icon_image(size * 2)
            pm = QPixmap.fromImage(img).scaled(QSize(size, size), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo.setPixmap(pm)
        except Exception:   # noqa: BLE001
            logo.setText("⚛")
        logo.setFixedSize(size, size)
        head.addWidget(logo, 0, Qt.AlignVCenter)
        names = QVBoxLayout()
        names.setSpacing(2)
        title = QLabel(APP_NAME)
        title.setObjectName("AboutTitle")
        sub = QLabel("Tabla periódica de escritorio")
        sub.setObjectName("AboutSub")
        by = QLabel(f"de <b>{STUDIO}</b> · {PLACE}")
        by.setObjectName("AboutBy")
        names.addWidget(title)
        names.addWidget(sub)
        names.addWidget(by)
        head.addLayout(names, 1)
        chip = QLabel(f"versión {__version__}")
        chip.setObjectName("AboutVersion")
        chip.setToolTip("Copiar los datos de la versión y del sistema")
        chip.setCursor(Qt.PointingHandCursor)
        chip.mousePressEvent = lambda _e: self._copy_info()
        head.addWidget(chip, 0, Qt.AlignTop)
        lay.addLayout(head)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("AboutTabs")
        self.tabs.addTab(self._about_page(), "Acerca de")
        self.tabs.addTab(self._news_page(), "Novedades")
        keys = QTextBrowser()
        keys.setObjectName("AboutBrowser")
        keys.setHtml(shortcuts_html(t))
        self.tabs.addTab(keys, "Atajos")
        lay.addWidget(self.tabs, 1)

        # --- botones
        row = QHBoxLayout()
        ctrl = getattr(parent, "updates", None)
        if ctrl is not None:
            from .. import updater

            look = QPushButton("Buscar actualizaciones")
            why = updater.can_update_here()
            look.setEnabled(not why)
            look.setToolTip(why or "Mira en GitHub si hay una versión nueva (también lo hace sola cada 3 h)")
            look.clicked.connect(lambda: (self.accept(), ctrl.check(manual=True)))
            row.addWidget(look)
        self.copied = QLabel("")
        self.copied.setObjectName("AboutHint")
        row.addWidget(self.copied)
        row.addStretch(1)
        ok = QPushButton("Cerrar")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        row.addWidget(ok)
        lay.addLayout(row)

        marco = th.asset_path("marco.png")
        frame_css = (f"border-image: url({marco}) 64 64 64 64 stretch; border-width: 32px;"
                     if t.paper and not th.asset("marco.png").isNull() else f"border: 1px solid {t.border};")
        display = f"font-family: '{t.display_family}';" if t.display_family else "font-weight: 800;"
        self.setStyleSheet(th.qss(f"""
QDialog#AboutDialog {{ background: {t.surface}; }}
QFrame#AboutFrame {{ {frame_css} }}
QLabel#AboutTitle {{ font-size: 30pt; color: {t.text}; {display} }}
QLabel#AboutSub {{ color: {t.text}; font-size: 11.5pt; }}
QLabel#AboutBy {{ color: {t.text_muted}; }}
QLabel#AboutVersion {{ color: {t.accent_text}; background: {t.accent}; border-radius: 10px;
                       padding: 3px 12px; font-weight: 700; }}
QLabel#AboutHint {{ color: {t.text_muted}; }}
QLabel#AboutStats {{ color: {t.accent}; font-weight: 700; letter-spacing: 1px; }}
QTextBrowser#AboutBrowser {{ background: transparent; border: none; }}
QListWidget#AboutVersions {{ background: transparent; border: none; border-right: 1px solid {t.border};
                             outline: none; }}
QListWidget#AboutVersions::item {{ padding: 8px 10px; border-radius: 6px; margin: 1px 6px 1px 0; }}
QListWidget#AboutVersions::item:selected {{ background: {t.surface_alt}; color: {t.text}; }}
QListWidget#AboutVersions::item:hover:!selected {{ background: {t.surface_alt}; }}
QTabWidget#AboutTabs::pane {{ border: 1px solid {t.border}; border-radius: 6px; top: -1px; }}
"""))

    # ---------------------------------------------------------- páginas
    def _about_page(self) -> QWidget:
        t = self._t
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(18, 16, 18, 14)
        pl.setSpacing(10)
        stats = QLabel(_stats().upper())
        stats.setObjectName("AboutStats")
        pl.addWidget(stats)
        text = QTextBrowser()
        text.setObjectName("AboutBrowser")
        text.setOpenExternalLinks(True)
        text.setHtml(
            f"<p style='color:{t.text}'>Una tabla periódica para explorar los 118 elementos como en un libro de "
            "alquimista: un pergamino con la historia y las curiosidades de cada uno, más de 60 propiedades en "
            "español, mapa de calor, la tabla a cualquier temperatura, muestras en 3D, un laboratorio para "
            "mezclar reacciones y un exportador para imprimir tu propia tabla. Reemplaza a la planilla "
            "<i>Elementulik</i>.</p>"
            f"<p style='margin-top:14px; color:{t.accent}; font-weight:700; letter-spacing:1px'>CRÉDITOS</p>"
            f"<table cellpadding='3' style='color:{t.text}'>"
            f"<tr><td style='color:{t.text_muted}'>Diseño y desarrollo</td><td><b>{STUDIO}</b></td></tr>"
            f"<tr><td style='color:{t.text_muted}'>Datos</td><td>librería <i>mendeleev</i> (Python) y la planilla "
            "Elementulik, revisados a mano</td></tr>"
            f"<tr><td style='color:{t.text_muted}'>Reacciones</td><td>catálogo propio, con cada ecuación "
            "balanceada y comprobada</td></tr>"
            f"<tr><td style='color:{t.text_muted}'>Ilustraciones</td><td>tema pergamino, generadas con "
            "Seedream 5.5</td></tr>"
            f"<tr><td style='color:{t.text_muted}'>Interfaz</td><td>Python 3.13 + PySide6 (Qt)</td></tr>"
            "</table>"
            f"<p style='margin-top:14px; color:{t.text_muted}'>Simulación educativa: el laboratorio es para "
            "aprender, no para repetir las mezclas en casa.</p>")
        pl.addWidget(text, 1)
        links = QHBoxLayout()
        for label, url, tip in (("Página de Mendeleev", LANDING, "Abre la página con capturas y la descarga"),
                                ("Código en GitHub", REPO, "Repositorio y releases"),
                                ("Contar un problema", REPO + "/issues/new", "Abre un reporte nuevo en GitHub")):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            links.addWidget(b)
        copy = QPushButton("Copiar datos del sistema")
        copy.setToolTip("Versión de Mendeleev, Python, Qt y Windows, para pegar en un reporte")
        copy.clicked.connect(self._copy_info)
        links.addStretch(1)
        links.addWidget(copy)
        pl.addLayout(links)
        return page

    def _news_page(self) -> QWidget:
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(12, 12, 12, 8)
        pl.setSpacing(8)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscá en las novedades: «pergamino», «3D», «laboratorio»…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self._news_timer.start())
        top.addWidget(self.search, 1)
        self.tech = QCheckBox("Detalles técnicos")
        self.tech.setToolTip("Mostrar también los cambios internos: scripts, rutas de archivos, empaquetado")
        self.tech.setChecked(st.get_bool("about/tecnico", False))
        self.tech.toggled.connect(self._on_tech)
        top.addWidget(self.tech)
        pl.addLayout(top)
        self._news_timer = QTimer(self, singleShot=True, interval=180, timeout=self._render_news)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        self.versions = QListWidget()
        self.versions.setObjectName("AboutVersions")
        for r in self._rels:
            it = QListWidgetItem(f"{r.title}\n{r.nice_date}")
            it.setToolTip(f"{r.count()} cambios")
            self.versions.addItem(it)
        self.versions.currentRowChanged.connect(lambda _r: (self.search.clear(), self._render_news()))
        split.addWidget(self.versions)
        self.news = QTextBrowser()
        self.news.setObjectName("AboutBrowser")
        self.news.setOpenExternalLinks(True)
        split.addWidget(self.news)
        split.setSizes([th.px(190), th.px(600)])
        split.setStretchFactor(1, 1)
        pl.addWidget(split, 1)
        if self._rels:
            self.versions.setCurrentRow(self._default_row())
        else:
            self.news.setHtml("<p>No se encontró el registro de cambios.</p>")
        return page

    def _default_row(self) -> int:
        """Arranca en la versión instalada (la próxima versión queda arriba, a un clic)."""
        for i, r in enumerate(self._rels):
            if r.version == __version__:
                return i
        return 0

    def select_version(self, version: str) -> None:
        for i, r in enumerate(self._rels):
            if r.version == version:
                self.versions.setCurrentRow(i)
                return

    def _on_tech(self, on: bool) -> None:
        st.put("about/tecnico", on)
        self._render_news()

    def _render_news(self) -> None:
        if not self._rels:
            return
        q = self.search.text().strip()
        tech = self.tech.isChecked()
        if q:
            self.news.setHtml(search_html(self._rels, q, self._t, tech))
        else:
            row = max(0, self.versions.currentRow())
            self.news.setHtml(release_html(self._rels[row], self._t, tech))
        self.news.verticalScrollBar().setValue(0)

    def _copy_info(self) -> None:
        QGuiApplication.clipboard().setText(system_info())
        self.copied.setText("Datos copiados al portapapeles")
        QTimer.singleShot(2200, lambda: self.copied.setText(""))


def show_about(parent: QWidget | None = None, tab: int = TAB_ABOUT, version: str | None = None) -> None:
    dlg = AboutDialog(parent)
    dlg.tabs.setCurrentIndex(tab)
    if version:
        dlg.select_version(version)
    dlg.exec()


def _show_news_after_update(win, tries: int = 0) -> None:
    """Primera vez con una versión nueva: abre sus novedades (una sola vez)."""
    if not win.isVisible() or QGuiApplication.applicationState() != Qt.ApplicationActive:
        if tries < 20:
            QTimer.singleShot(1500, lambda: _show_news_after_update(win, tries + 1))
        return
    st.put(SEEN_KEY, __version__)
    show_about(win, TAB_NEWS, __version__)


def install(win) -> None:
    """Suma el botón ⓘ a la cinta, el atajo F1 y las novedades después de actualizar."""
    btn = QToolButton()
    btn.setObjectName("RibbonPin")
    btn.setText("ⓘ")
    btn.setToolTip("Acerca de Mendeleev, novedades y atajos (F1)")
    btn.setCursor(Qt.PointingHandCursor)
    btn.setFocusPolicy(Qt.NoFocus)
    btn.clicked.connect(lambda: show_about(win))
    win.ribbon.add_head_widget(btn)
    QShortcut(QKeySequence("F1"), win, activated=lambda: show_about(win))

    seen = st.get_str(SEEN_KEY, "")
    if not seen:
        st.put(SEEN_KEY, __version__)   # instalación nueva: no hay «novedades» que mostrar
    elif seen != __version__:
        QTimer.singleShot(2500, lambda: _show_news_after_update(win))
