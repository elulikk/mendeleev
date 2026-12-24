"""Capturas automáticas para la landing y el changelog.

Uso: `MENDELEEV_CAPTURE=capturas python main.py` — saca las capturas con
`QWidget.grab()` y cierra la app. No toca las preferencias guardadas.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication


def run(win, out_dir: str) -> None:
    import os
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    win.closeEvent = lambda ev: ev.accept()  # no pisar preferencias del usuario
    win.showNormal()
    w, h = (int(v) for v in os.environ.get("MENDELEEV_CAPTURE_SIZE", "1480x860").split("x"))
    win.resize(w, h)
    app = QApplication.instance()
    from . import settings as st
    last = st.store().value("element/last")
    win.scroll._manual = None    # capturas con el pergamino y la búsqueda en su lugar automático
    win.palette._manual = None

    def settle():
        for _ in range(5):
            app.processEvents()

    def shot(name: str) -> None:
        settle()
        win.grab().save(str(out / name))
        print(f"[captura] {out / name}")

    def step1():
        win.table.set_mode("category")
        win.table.select(26)
        win._open_scroll(26)
        QTimer.singleShot(1000, step1b)

    def step1b():
        shot("pergamino.png")
        win._open_scroll(80)
        QTimer.singleShot(1000, step1c)

    def step1c():
        shot("pergamino_mercurio.png")
        win.scroll.close_scroll()
        win.set_side_panel(True, save=False)
        QTimer.singleShot(400, step1d)

    def step1d():
        shot("tabla_tarjeta.png")
        win.set_side_panel(False, save=False)
        QTimer.singleShot(150, step2)

    def step2():
        win.heat_combo.blockSignals(True)
        win.heat_combo.setCurrentIndex(win.heat_combo.findData("electronegativity"))
        win.heat_combo.blockSignals(False)
        win.table.set_heat_key("electronegativity", False)
        win.set_mode("heat", save=False)
        win.table.select(8)
        shot("mapa_calor.png")
        win.heat_combo.blockSignals(True)
        win.heat_combo.setCurrentIndex(win.heat_combo.findData("density"))
        win.heat_combo.blockSignals(False)
        win.table.set_heat_key("density", False)
        win.table.set_span(0.45, 1.0)     # solo los más densos
        QTimer.singleShot(400, step2b)

    def step2b():
        shot("mapa_calor_rango.png")
        win.table.clear_span()
        QTimer.singleShot(150, step3)

    def step3():
        win.set_mode("category", save=False)
        win.table.select(26)
        for z in (29, 47, 79):
            win._toggle_compare(z)
        shot("comparacion.png")
        if os.environ.get("MENDELEEV_CAPTURE_RIBBON"):   # la cinta abierta en Vista (para revisar la letra)
            win.clear_compare()
            win.ribbon.set_collapsed(False, save=False)
            win.ribbon.set_current(0, silent=True)
            shot("cinta_vista.png")
            win.ribbon.set_collapsed(True, save=False)
        win.clear_compare()
        QTimer.singleShot(150, step4)

    def step4():
        from .viewer3d import open_viewer
        dlg = open_viewer(win, 8)
        dlg.resize(1080, 700)
        dlg.show_view("atom")
        from .viewer3d.atom_view import CLOUD_KEY
        clouds_prev = st.get_bool(CLOUD_KEY, False)
        dlg.current_view().set_clouds(False)
        dlg.current_view().canvas.freeze(1.3)
        settle()
        dlg.grab().save(str(out / "atomo_oxigeno.png"))
        print(f"[captura] {out / 'atomo_oxigeno.png'}")
        dlg.show_element(92)
        dlg.current_view().canvas.freeze(2.1)
        settle()
        dlg.grab().save(str(out / "atomo_uranio.png"))
        print(f"[captura] {out / 'atomo_uranio.png'}")
        dlg.show_element(6)                        # carbono: bola s adentro y lóbulos p afuera
        dlg.current_view().set_clouds(True)
        settle()
        dlg.grab().save(str(out / "atomo_nubes.png"))
        print(f"[captura] {out / 'atomo_nubes.png'}")
        dlg.current_view().set_clouds(False)       # carbono-14: el isótopo elegido a mano (radiactivo)
        dlg.current_view().set_isotope(14)
        dlg.current_view().canvas.freeze(1.3)
        settle()
        dlg.grab().save(str(out / "atomo_isotopo.png"))
        print(f"[captura] {out / 'atomo_isotopo.png'}")
        dlg.current_view().set_isotope(12)
        dlg.current_view().set_clouds(clouds_prev)
        from ..core import repository as repo
        dlg.show_element(1)                        # escena: hidrógeno, oxígeno, sodio y uranio
        dlg.show_view("scene")
        sc = dlg.current_view()
        for z in (8, 11, 92):
            sc.add_atom(repo.by_z(z))
        sc.canvas.freeze(1.7)
        settle()
        dlg.grab().save(str(out / "atomo_escena.png"))
        print(f"[captura] {out / 'atomo_escena.png'}")
        dlg.t_spin.setValue(1200)                  # con calor: el sodio ya es gas y todos se agitan
        settle()
        dlg.grab().save(str(out / "atomo_escena_calor.png"))
        print(f"[captura] {out / 'atomo_escena_calor.png'}")
        dlg.t_spin.setValue(25)
        for name, zs in (("agua", (1, 8, 1)), ("sal", (11, 17)), ("rebote", (2, 8, 10))):
            sc.clear()                             # «Reaccionar»: covalente, iónico y lo que no se junta
            for z in zs:
                sc.add_atom(repo.by_z(z))
            sc.toggle_reaction()
            sc.canvas.freeze(1.7)
            settle()
            dlg.grab().save(str(out / f"atomo_reaccion_{name}.png"))
            print(f"[captura] {out / f'atomo_reaccion_{name}.png'}")
        sc.clear()
        dlg.show_view("sample")
        dlg.close()
        QTimer.singleShot(150, step5)

    def step5():
        """Las cinco pestañas de Radiactividad, con el desplegable cerrado (y una con la física abierta)."""
        from ..core import decay as dk
        from .radio import open_radio
        from .radio.simple_card import PHYS_KEY
        keys = ("radio/isotope", "radio/tab", "radio/geometry", PHYS_KEY)
        prev = {k: st.store().value(k) for k in keys}
        st.put(PHYS_KEY, False)
        rad = open_radio(win)
        rad.resize(1360, 1000)
        rad.set_nuclide(dk.nuclide("92-238"))
        rad._refresh_cards()

        def radio_shot(name: str) -> None:
            settle()
            rad.grab().save(str(out / name))
            print(f"[captura] {out / name}")

        for i, name in enumerate(("decaimiento", "cadenas", "radiacion", "datacion", "rutherford")):
            rad.tabs.setCurrentIndex(i)
            radio_shot(f"radio_{name}.png")
        rad.tabs.setCurrentIndex(0)
        st.put(PHYS_KEY, True)
        rad._refresh_cards()
        radio_shot("radio_fisica.png")
        rad.close()
        for k, v in prev.items():
            st.store().remove(k) if v is None else st.store().setValue(k, v)
        if last is not None:
            st.put("element/last", last)
        QTimer.singleShot(150, app.quit)

    QTimer.singleShot(300, step1)
