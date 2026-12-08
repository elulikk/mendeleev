"""Prepara las imágenes del tema pergamino para la app.

Lee los originales generados (grandes, en `arte/pergamino/`, fuera del repo) y escribe versiones
livianas en `mendeleev_app/ui/assets/pergamino/`. Solo hace falta correrlo cuando cambian los originales:

    .venv/Scripts/python tools/prepare_ui_assets.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "arte" / "pergamino"
DST = ROOT / "mendeleev_app" / "ui" / "assets" / "pergamino"


def to_np(im: QImage) -> np.ndarray:
    im = im.convertToFormat(QImage.Format_RGBA8888)
    a = np.frombuffer(im.constBits(), np.uint8).reshape(im.height(), im.bytesPerLine() // 4, 4)
    return a[:, :im.width()].astype(np.float32)


def to_qimage(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(np.clip(a, 0, 255).astype(np.uint8))
    h, w = a.shape[:2]
    return QImage(a.data, w, h, 4 * w, QImage.Format_RGBA8888).copy()


def crop_alpha(a: np.ndarray) -> np.ndarray:
    ys, xs = np.where(a[..., 3] > 8)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def save(im: QImage, name: str, width: int | None = None, quality: int = -1) -> None:
    if width and im.width() > width:
        im = im.scaledToWidth(width, Qt.SmoothTransformation)
    im.save(str(DST / name), quality=quality)
    print(f"{name:22} {im.width()}x{im.height()}  {(DST / name).stat().st_size // 1024} KB")


def texture() -> None:
    """Mapa de detalle gris (128 = sin cambio) que se repite sin costura; el color lo pone el tema."""
    a = to_np(QImage(str(SRC / "textura.png")))[..., :3]
    h, w = a.shape[:2]
    s = min(h, w)     # la imagen entera: un tile grande (1024) para que no se note que se repite
    a = a[(h - s) // 2:(h + s) // 2, (w - s) // 2:(w + s) // 2]
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    # sin costura: mezcla la imagen con su versión corrida a la mitad, con peso que se anula en los bordes
    shifted = np.roll(np.roll(lum, s // 2, 0), s // 2, 1)
    t = np.abs(np.linspace(-1, 1, s))
    edge = np.maximum.outer(t, t)                      # 0 al centro, 1 en el borde
    wgt = np.clip((edge - 0.55) / 0.45, 0, 1) ** 1.5   # cuánto pesa la versión corrida
    lum = lum * (1 - wgt) + shifted * wgt
    det = (lum - lum.mean()) * 1.6 + 128
    g = np.ascontiguousarray(np.clip(det, 0, 255).astype(np.uint8))
    im = QImage(g.data, s, s, s, QImage.Format_Grayscale8).copy()
    im = im.scaled(1024, 1024, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    # gris en JPG: es ruido de papel, la compresión no se nota y pesa una fracción del PNG
    save(im, "textura_detalle.jpg", quality=92)
    old = DST / "textura_detalle.png"
    if old.exists():
        old.unlink()


def scroll() -> None:
    """Corta el pergamino en vara de arriba, papel y vara de abajo."""
    a = to_np(QImage(str(SRC / "pergamino.png")))
    op = a[..., 3] > 128
    lum = a[..., :3].mean(-1)
    rows = np.array([lum[y][op[y]].mean() if op[y].sum() > a.shape[1] // 2 else 0 for y in range(a.shape[0])])
    paper = np.where(rows > 150)[0]
    top_end, bot_start = paper.min(), paper.max()
    for name, part in (("vara_arriba.png", a[:top_end + 30]), ("vara_abajo.png", a[bot_start - 30:])):
        save(to_qimage(crop_alpha(part)), name, 960)
    mid = a[top_end + 30:bot_start - 30]
    paper_split(to_qimage(crop_alpha(mid)), 640)


def paper_split(im: QImage, width: int) -> None:
    """El papel con alfa en PNG pesaba ~940 KB: va como JPG (color) + PNG gris (alfa), ~85 % menos.
    `theme.asset("papel.png")` los vuelve a juntar al cargar."""
    if im.width() > width:
        im = im.scaledToWidth(width, Qt.SmoothTransformation)
    a = to_np(im)
    alpha = a[..., 3]
    # donde es transparente, el color del papel promedio: así el JPG no deja halos oscuros en el borde
    solid = alpha > 200
    mean = a[solid][:, :3].mean(0)
    k = (alpha / 255.0)[..., None]
    rgb = a[..., :3] * k + mean * (1 - k)
    out = np.dstack([rgb, np.full_like(alpha, 255)])
    to_qimage(out).convertToFormat(QImage.Format_RGB888).save(str(DST / "papel.jpg"), quality=90)
    mask = np.ascontiguousarray(np.clip(alpha, 0, 255).astype(np.uint8))
    h, w = mask.shape
    QImage(mask.data, w, h, w, QImage.Format_Grayscale8).copy().save(str(DST / "papel_alfa.png"))
    for name in ("papel.jpg", "papel_alfa.png"):
        print(f"{name:22} {w}x{h}  {(DST / name).stat().st_size // 1024} KB")
    old = DST / "papel.png"
    if old.exists():
        old.unlink()


ICONS = ("lupa", "pluma", "engranaje", "atomo", "matraz", "rollo", "sol", "luna")


def icons() -> None:
    """Corta la hoja de 4×2 íconos en archivos sueltos, cuadrados."""
    a = to_np(QImage(str(SRC / "iconos.png")))
    h, w = a.shape[:2]
    for i, name in enumerate(ICONS):
        r, c = divmod(i, 4)
        cell = crop_alpha(a[r * h // 2:(r + 1) * h // 2, c * w // 4:(c + 1) * w // 4])
        ch, cw = cell.shape[:2]
        s = max(ch, cw) + 8
        sq = np.zeros((s, s, 4), np.float32)
        sq[(s - ch) // 2:(s - ch) // 2 + ch, (s - cw) // 2:(s - cw) // 2 + cw] = cell
        save(to_qimage(sq).scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation), f"icono_{name}.png")


def buttons() -> None:
    """Botón de papel y sus estados: hover un poco más oscuro y cálido, apretado con sombra adentro."""
    a = crop_alpha(to_np(QImage(str(SRC / "boton.png"))))
    save(to_qimage(a), "boton.png", 320)
    hov = a.copy()
    hov[..., :3] = hov[..., :3] * np.array([0.93, 0.89, 0.84], np.float32)
    save(to_qimage(hov), "boton_hover.png", 320)
    pr = a.copy()
    h, w = pr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.minimum.reduce([xx / w, (w - xx) / w, yy / h * 1.4, (h - yy) / h * 2.2])
    shade = 0.78 + 0.16 * np.clip(d / 0.18, 0, 1)        # más oscuro cerca del borde, sobre todo arriba
    pr[..., :3] = pr[..., :3] * shade[..., None] * np.array([0.96, 0.93, 0.9], np.float32)
    save(to_qimage(pr), "boton_apretado.png", 320)


def enrollado() -> None:
    """Pergamino enrollado con cordeles: el primer cuadro de la animación de apertura."""
    save(to_qimage(crop_alpha(to_np(QImage(str(SRC / "pergamino_enrollado.png"))))), "enrollado.png", 720)


def main() -> int:
    if not SRC.exists():
        print(f"No encuentro los originales en {SRC}")
        return 1
    DST.mkdir(parents=True, exist_ok=True)
    texture()
    scroll()
    save(to_qimage(crop_alpha(to_np(QImage(str(SRC / "lacre.png"))))), "lacre.png", 128)
    icons()
    buttons()
    save(to_qimage(crop_alpha(to_np(QImage(str(SRC / "esquinero.png"))))), "esquinero.png", 160)
    save(QImage(str(SRC / "marco.png")), "marco.png", 512)
    enrollado()
    save(QImage(str(SRC / "splash.png")).convertToFormat(QImage.Format_RGB32), "splash.jpg", 960, 86)
    return 0


if __name__ == "__main__":
    sys.exit(main())
