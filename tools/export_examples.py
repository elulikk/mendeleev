"""Regenera los ejemplos del exportador en capturas/export/ (PDF + PNG).

Uso: .venv/Scripts/python tools/export_examples.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from mendeleev_app.export.design import preset  # noqa: E402
from mendeleev_app.export.renderer import export_pdf, export_png, export_svg, svg_available  # noqa: E402

EXAMPLES = {
    "clasica-categorias": "Clásica A4",
    "electronegatividad-calor": "Electronegatividad",
    "impresion-bn": "Impresión en blanco y negro",
    "bloques-32-columnas": "Bloques s/p/d/f · 32 columnas",
    "estado-25c": "Estado y puntos de fusión",
    "ficha-completa-a3": "Ficha completa · A3",
}


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)  # noqa: F841
    out = ROOT / "capturas" / "export"
    out.mkdir(parents=True, exist_ok=True)
    for name, preset_name in EXAMPLES.items():
        d = preset(preset_name)
        export_pdf(d, str(out / f"{name}.pdf"))
        export_png(d, str(out / f"{name}.png"), dpi=200)
        if name == "electronegatividad-calor" and svg_available():
            export_svg(d, str(out / f"{name}.svg"))
        print("OK", name)


if __name__ == "__main__":
    main()
