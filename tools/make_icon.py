"""Genera el ícono de Mendeleev a partir del logo dibujado con QPainter.

    .venv/Scripts/python tools/make_icon.py

Salida (versionada):
  mendeleev_app/assets/mendeleev.ico   multi-tamaño 16…256 (≤64 px como BMP 32 bits, 128/256 como PNG)
  mendeleev_app/assets/mendeleev.png   256×256

Los tamaños chicos van en BMP con máscara (lo que mejor digieren Explorer, la barra de
tareas y el editor de recursos); los grandes en PNG para que el .ico pese poco.
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402

from mendeleev_app.ui.logo import ICON_SIZES, render_icon_image  # noqa: E402

ASSETS = ROOT / "mendeleev_app" / "assets"
PNG_FROM = 128  # desde este tamaño, la entrada del .ico va en PNG


def _png_bytes(img: QImage) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def _bmp_bytes(img: QImage) -> bytes:
    """DIB de 32 bits (BGRA, de abajo hacia arriba) + máscara AND de 1 bit."""
    w, h = img.width(), img.height()
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    rows = []
    mask_rows = []
    mask_stride = ((w + 31) // 32) * 4
    for y in range(h - 1, -1, -1):
        row = bytearray()
        mask = bytearray(mask_stride)
        for x in range(w):
            argb = img.pixel(x, y)
            a = (argb >> 24) & 0xFF
            row += struct.pack("<I", argb)  # little endian de 0xAARRGGBB = B G R A
            if a == 0:
                mask[x // 8] |= 0x80 >> (x % 8)
        rows.append(bytes(row))
        mask_rows.append(bytes(mask))
    return header + b"".join(rows) + b"".join(mask_rows)


def write_ico(path: Path, images: list[QImage]) -> None:
    blobs = [(_png_bytes(i) if i.width() >= PNG_FROM else _bmp_bytes(i)) for i in images]
    out = bytearray(struct.pack("<HHH", 0, 1, len(images)))
    offset = 6 + 16 * len(images)
    for img, blob in zip(images, blobs):
        s = img.width()
        dim = 0 if s >= 256 else s
        out += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    for blob in blobs:
        out += blob
    path.write_bytes(bytes(out))


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)  # noqa: F841
    ASSETS.mkdir(parents=True, exist_ok=True)
    images = [render_icon_image(s) for s in ICON_SIZES]
    ico = ASSETS / "mendeleev.ico"
    png = ASSETS / "mendeleev.png"
    write_ico(ico, images)
    images[-1].save(str(png), "PNG")
    print(f"{ico.relative_to(ROOT)}  {ico.stat().st_size / 1024:.1f} KB  ({', '.join(map(str, ICON_SIZES))} px)")
    print(f"{png.relative_to(ROOT)}  {png.stat().st_size / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
