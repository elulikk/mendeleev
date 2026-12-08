"""«Acerca de» y novedades: nombre, versión, créditos (Tiniebla Studio) y el changelog dentro de la app.

Se abre con F1 o con el botón ⓘ de la cinta. El changelog se lee de `CHANGELOG.md`
(en el .exe viaja junto a la app).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QTabWidget, QTextBrowser, QToolButton, QVBoxLayout, QWidget,
)

from .. import APP_NAME, __version__
from . import theme as th

STUDIO = "Tiniebla Studio"
PLACE = "San Martín de los Andes, Argentina"


def changelog_path() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / "CHANGELOG.md"


def changelog_markdown(max_sections: int = 4) -> str:
    """Las secciones más nuevas del changelog (sin el encabezado del archivo)."""
    try:
        text = changelog_path().read_text(encoding="utf-8")
    except OSError:
        return "_No se encontró el registro de cambios._"
    parts = re.split(r"(?m)^## ", text)
    sections = ["## " + p for p in parts[1:max_sections + 1]]
    return "\n".join(sections) if sections else text


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("AboutDialog")
        self.setWindowTitle(f"Acerca de {APP_NAME}")
        self.resize(640, 600)
        t = th.current()

        frame = QFrame(self)
        frame.setObjectName("AboutFrame")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(46, 40, 46, 30)
        lay.setSpacing(10)

        title = QLabel(APP_NAME)
        title.setObjectName("AboutTitle")
        title.setAlignment(Qt.AlignCenter)
        sub = QLabel(f"Tabla periódica de escritorio · versión {__version__}")
        sub.setObjectName("AboutSub")
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(title)
        lay.addWidget(sub)

        tabs = QTabWidget()
        tabs.setObjectName("AboutTabs")
        about = QLabel(
            f"<p style='text-align:center'>Hecho por <b>{STUDIO}</b><br>"
            f"<span style='color:{t.text_muted}'>{PLACE}</span></p>"
            "<p><b>Qué es:</b> una tabla periódica para explorar los 118 elementos: propiedades, "
            "temperatura, comparaciones, vista 3D, un laboratorio de reacciones y exportación a PDF/PNG. Reemplaza a la planilla "
            "<i>Elementulik</i>.</p>"
            "<p><b>Créditos</b><br>"
            "· Datos: librería <i>mendeleev</i> (Python) y la planilla Elementulik.<br>"
            "· Interfaz: Python 3.13 + PySide6 (Qt).<br>"
            "· Ilustraciones del tema pergamino generadas con Seedream 5.5.<br>"
            f"· Diseño y desarrollo: {STUDIO}.</p>"
        )
        about.setWordWrap(True)
        about.setTextFormat(Qt.RichText)
        about.setAlignment(Qt.AlignTop)
        about.setObjectName("AboutText")
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.addWidget(about)
        pl.addStretch(1)
        tabs.addTab(page, "Acerca de")

        news = QTextBrowser()
        news.setObjectName("AboutNews")
        news.setOpenExternalLinks(True)
        news.setMarkdown(changelog_markdown())
        tabs.addTab(news, "Novedades")
        lay.addWidget(tabs, 1)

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
        row.addStretch(1)
        ok = QPushButton("Cerrar")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        row.addWidget(ok)
        lay.addLayout(row)

        marco = th.asset_path("marco.png")
        frame_css = (f"border-image: url({marco}) 64 64 64 64 stretch; border-width: 32px;"
                     if t.paper and not th.asset("marco.png").isNull() else f"border: 1px solid {t.border};")
        display = f"font-family: '{t.display_family}';" if t.display_family else "font-weight: 700;"
        self.setStyleSheet(th.qss(f"""
QDialog#AboutDialog {{ background: {t.surface}; }}
QFrame#AboutFrame {{ {frame_css} }}
QLabel#AboutTitle {{ font-size: 30pt; color: {t.text}; {display} }}
QLabel#AboutSub {{ color: {t.text_muted}; }}
QLabel#AboutText {{ font-size: 10.5pt; }}
QTextBrowser#AboutNews {{ background: transparent; border: none; }}
QTabWidget#AboutTabs::pane {{ border: 1px solid {t.border}; border-radius: 6px; }}
"""))


def show_about(parent: QWidget | None = None, tab: int = 0) -> None:
    dlg = AboutDialog(parent)
    dlg.findChild(QTabWidget).setCurrentIndex(tab)
    dlg.exec()


def install(win) -> None:
    """Suma el botón ⓘ a la cinta y el atajo F1 a la ventana principal."""
    btn = QToolButton()
    btn.setObjectName("RibbonPin")
    btn.setText("ⓘ")
    btn.setToolTip("Acerca de Mendeleev y novedades (F1)")
    btn.setCursor(Qt.PointingHandCursor)
    btn.setFocusPolicy(Qt.NoFocus)
    btn.clicked.connect(lambda: show_about(win))
    win.ribbon.add_head_widget(btn)
    QShortcut(QKeySequence("F1"), win, activated=lambda: show_about(win))
