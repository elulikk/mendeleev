"""Publica en GitHub el release armado por `tools/build_release.py` (necesita `gh` con sesión iniciada).

    .venv/Scripts/python tools/publicar_release.py            muestra qué haría
    .venv/Scripts/python tools/publicar_release.py --publicar publica de verdad

Crea el tag `v<versión>` y sube el zip, su .sha256 y release.json. OJO: si el repo es privado, la app
instalada no puede ver los releases sin token; publicalos en un repo público (cambiá `RELEASES_REPO`
en `mendeleev_app/updater.py` y pasá `--repo dueño/nombre` acá).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from mendeleev_app.updater import RELEASES_REPO  # noqa: E402

OUT = ROOT / "dist" / "release"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--publicar", action="store_true", help="publicar (si no, solo muestra el comando)")
    ap.add_argument("--repo", default=RELEASES_REPO)
    args = ap.parse_args()
    rel = json.loads((OUT / "release.json").read_text(encoding="utf-8"))
    files = [OUT / rel["asset"], OUT / f"{rel['asset']}.sha256", OUT / "release.json"]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        raise SystemExit(f"Faltan: {', '.join(missing)}. Corré tools/build_release.py.")
    notes = OUT / "notas.md"
    notes.write_text(rel.get("notes") or f"Mendeleev {rel['version']}", encoding="utf-8")
    cmd = ["gh", "release", "create", f"v{rel['version']}", "--repo", args.repo,
           "--title", f"Mendeleev {rel['version']}", "--notes-file", str(notes), *map(str, files)]
    print(" ".join(cmd))
    if not args.publicar:
        print("\n(No se publicó nada: agregá --publicar.)")
        return 0
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.exit(main())
