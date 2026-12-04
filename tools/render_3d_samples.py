"""Genera capturas PNG de la vista 3D de muestras (sin ventana a la vista).

Uso:
    python tools/render_3d_samples.py [salida] [--elementos H,He,Fe] [--tam 640] [--aa 2]
                                      [--ventana] [--tema claro|oscuro] [--todos]

Por defecto saca los 12 elementos del prototipo (4 gases, 4 sólidos, 4 líquidos) y una hoja
de contactos `hoja.png`. Con `--todos` renderiza los 118. `--ventana` captura la ventana
completa (muestra + panel de datos).

En un contenedor sin GPU: `LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb xvfb-run -a python tools/render_3d_samples.py`
(la plataforma `offscreen` de Qt no soporta QOpenGLWidget).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication

from mendeleev_app.core import repository as repo
from mendeleev_app.core import temperature as temp
from mendeleev_app.ui import theme as th
from mendeleev_app.ui.viewer3d import materials as M

# símbolo -> (forma, °C). Ga y Cs se muestran a 30 °C para que estén líquidos.
PROTOTYPE: list[tuple[str, str | None, float]] = [
    ("H", None, 25), ("He", None, 25), ("O", None, 25), ("Cl", None, 25),
    ("Fe", None, 25), ("Cu", None, 25), ("Au", None, 25), ("S", None, 25),
    ("Hg", None, 25), ("Br", None, 25), ("Ga", None, 30), ("Cs", None, 30),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("salida", nargs="?", default="capturas/3d")
    ap.add_argument("--elementos", help="símbolos separados por coma (usa 25 °C, o 30 °C para Ga y Cs)")
    ap.add_argument("--todos", action="store_true", help="los 118 elementos")
    ap.add_argument("--tam", type=int, default=640)
    ap.add_argument("--aa", type=int, default=2, help="supermuestreo por eje (1 = rápido)")
    ap.add_argument("--forma", help="forzar una forma: rock, cube, sphere, ingot, beaker, flask, jar")
    ap.add_argument("--ventana", action="store_true", help="capturar la ventana completa")
    ap.add_argument("--tema", default="oscuro", choices=["oscuro", "claro"])
    ap.add_argument("--yaw", type=float, default=None)
    a = ap.parse_args()

    app = QApplication(sys.argv[:1])
    th.manager().set_theme(a.tema)
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)

    if a.todos:
        items = [(e["symbol"], a.forma, 25.0) for e in repo.load()]
    elif a.elementos:
        items = [(s, a.forma, 30.0 if s in ("Ga", "Cs") else 25.0) for s in a.elementos.split(",")]
    else:
        items = [(s, a.forma or f, c) for s, f, c in PROTOTYPE]

    if a.ventana:
        return _windows(app, items, out, a)

    from mendeleev_app.ui.viewer3d.gl_view import SampleGLView
    t = th.current()
    v = SampleGLView()
    v.resize(a.tam, a.tam)
    v.set_background(QColor(t.surface_alt) if t.dark else QColor(t.surface), QColor(t.window), t.dark)
    v.glFailed.connect(lambda m: print("Error de shader:\n", m))
    v.freeze_time(2.0)
    v.set_quality(a.aa)
    if a.yaw is not None:
        v.set_camera(a.yaw, 0.32, v._default_dist())
    v.show()
    app.processEvents()
    shots: list[tuple[str, QImage]] = []
    for sym, shape, c in items:
        z = repo.by_symbol(sym)["z"]
        mat = M.derive(z, temp.to_kelvin(c))
        sh = M.shape_for(mat, shape)
        v.set_sample(mat, sh)
        v.set_camera(a.yaw if a.yaw is not None else 0.55, 0.32, v._default_dist())
        t0 = time.time()
        app.processEvents()
        img = v.grabFramebuffer()
        name = f"{z:03d}_{sym}.png" if (a.todos or a.elementos) else f"{sym}_{mat.state}.png"
        img.save(str(out / name))
        shots.append((sym, img))
        print(f"{sym:>3} {mat.state:<7} {sh:<7} {time.time() - t0:5.2f} s -> {name}")
    if len(shots) > 1:
        _sheet(shots, out / "hoja.png", a.tam, t)
    return 0


def _sheet(shots, path: Path, size: int, t) -> None:
    cols = 4 if len(shots) <= 16 else 10
    rows = (len(shots) + cols - 1) // cols
    cell = size if cols == 4 else size // 3
    sheet = QImage(cols * cell, rows * cell, QImage.Format_RGB32)
    sheet.fill(QColor(t.window))
    p = QPainter(sheet)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    f = QFont()
    f.setPixelSize(max(12, cell // 22))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(t.text))
    for i, (sym, img) in enumerate(shots):
        x, y = (i % cols) * cell, (i // cols) * cell
        p.drawImage(x, y, img.scaled(cell, cell, Qt.KeepAspectRatio, Qt.SmoothTransformation) if cell != img.width() else img)
        p.drawText(x + 10, y + cell - 12, sym)
    p.end()
    sheet.save(str(path))
    print("hoja ->", path)


def _windows(app, items, out: Path, a) -> int:
    from mendeleev_app.ui.viewer3d import open_viewer
    dlg = None
    for sym, shape, c in items:
        z = repo.by_symbol(sym)["z"]
        dlg = open_viewer(None, z, temp.to_kelvin(c))
        dlg.resize(1080, 700)
        w = dlg.current_view()
        w.gl.freeze_time(2.0)
        w.gl.set_quality(a.aa)
        if shape:
            w.set_shape(shape)
        for _ in range(6):
            app.processEvents()
            time.sleep(0.05)
        name = f"ventana_{sym}.png"
        dlg.grab().save(str(out / name))
        print("ventana ->", name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
