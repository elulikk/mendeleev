"""Genera mendeleev_app/data/decay.json: modos de decaimiento con fracción e hijo.

Fuente: librería `mendeleev` (tabla de NUBASE). Por nucleido (estado fundamental):
- `z`, `a`, `m` (masa en u), `hl` (vida media en s, null si estable o desconocida),
  `st` (1 si es estable), `ab` (abundancia natural, %),
- `d`: lista de modos `[modo, fracción 0-1, "Z-A" del hijo | null]`.

NUBASE guarda algunas intensidades minúsculas sin su exponente (SF del ²³⁸U = 5,44 en vez de
5,44 × 10⁻⁵ %); por eso, si la suma supera 100 %, se conservan los modos grandes en orden hasta
llenar 100 % y el resto queda como «trazas» (fracción 0). La fisión espontánea (FE) no tiene un
hijo único: va con hijo null.

Uso:
    .venv/Scripts/python tools/build_decay.py
"""
from __future__ import annotations

import json
import re
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
warnings.filterwarnings("ignore")

from build_dataset import HL_UNIT_S  # noqa: E402

OUT = ROOT / "mendeleev_app" / "data" / "decay.json"

# modo de NUBASE -> (modo normalizado, ΔZ, ΔA). None = sin hijo único (fisión).
SHIFT: dict[str, tuple[str, int, int] | None] = {
    "A": ("A", -2, -4),
    "B-": ("B-", +1, 0),
    "B+": ("B+", -1, 0),
    "e+": ("B+", -1, 0),
    "EC": ("EC", -1, 0),
    "EC+B+": ("EC", -1, 0),
    "IT": ("IT", 0, 0),
    "2B-": ("2B-", +2, 0),
    "2B+": ("2B+", -2, 0),
    "B-n": ("B-n", +1, -1),
    "B-2n": ("B-n", +1, -2),
    "B-p": ("B-p", 0, -1),
    "B-d": ("B-d", 0, -2),
    "B-t": ("B-t", 0, -3),
    "B-A": ("B-A", -1, -4),
    "B+p": ("B+p", -2, -1),
    "B+A": ("B+A", -3, -4),
    "B+pA": ("B+pA", -4, -5),
    "p": ("p", -1, -1),
    "2p": ("2p", -2, -2),
    "3p": ("3p", -3, -3),
    "n": ("n", 0, -1),
    "2n": ("2n", 0, -2),
    "3n": ("3n", 0, -3),
    "4n": ("4n", 0, -4),
    "SF": None,
    "B+SF": None,
    "B-SF": None,
}
FISSION = {"SF": "SF", "B+SF": "SF", "B-SF": "SF"}
CLUSTER = re.compile(r"^(\d+)([A-Z][a-z]?)$")   # 14C, 24Ne, 28Mg…


def shift(mode: str, symbols: dict[str, int]):
    if mode in SHIFT:
        return SHIFT[mode]
    m = CLUSTER.match(mode)
    if m:
        a, sym = int(m.group(1)), m.group(2)
        if sym in symbols:
            return ("CD", -symbols[sym], -a)   # desintegración en racimo
    return "?"


def fractions(raw: list[tuple[str, float | None]]) -> list[float]:
    """Intensidades (%) -> fracciones 0-1 que suman 1 (ver nota del módulo)."""
    vals = [v for _, v in raw]
    known = [v for v in vals if v is not None and v > 0]
    if not known:
        # sin intensidades: todo al primero que aparezca
        return [1.0 if i == 0 else 0.0 for i in range(len(raw))]
    out = [0.0] * len(raw)
    total = sum(known)
    if total <= 100.5:
        for i, v in enumerate(vals):
            if v is not None and v > 0:
                out[i] = v / 100.0
        rest = max(0.0, 1.0 - sum(out))
        missing = [i for i, v in enumerate(vals) if v is None]
        if missing and rest > 1e-6:
            for i in missing:
                out[i] = rest / len(missing)
        s = sum(out)
        return [v / s for v in out] if s > 0 else out
    # suma > 100 %: llenar con los grandes y el resto son trazas
    acc = 0.0
    for i in sorted(range(len(vals)), key=lambda k: -(vals[k] or 0)):
        v = vals[i] or 0
        if v <= 0:
            continue
        if acc + v <= 100.5:
            out[i] = v
            acc += v
    s = sum(out)
    return [v / s for v in out]


def main() -> None:
    from mendeleev import element
    from mendeleev.fetch import fetch_table

    els = fetch_table("elements")[["atomic_number", "symbol"]]
    symbols = dict(zip(els["symbol"], els["atomic_number"]))
    nuclides: dict[str, dict] = {}
    unknown_modes: dict[str, int] = {}
    for z in range(1, 119):
        e = element(z)
        for i in e.isotopes:
            if not i.mass_number:
                continue
            stable = bool(i.is_stable) and not [d for d in (i.decay_modes or [])
                                                if not d.is_allowed_not_observed]
            hl = None
            if not stable and i.half_life is not None and i.half_life_unit in HL_UNIT_S:
                hl = float(i.half_life) * HL_UNIT_S[i.half_life_unit]
            raw = []
            for d in i.decay_modes or []:
                if d.is_allowed_not_observed:
                    continue
                raw.append((d.mode, d.intensity))
            modes = []
            if raw:
                fr = fractions(raw)
                for (mode, _v), f in zip(raw, fr):
                    sh = shift(mode, symbols)
                    if sh == "?":
                        unknown_modes[mode] = unknown_modes.get(mode, 0) + 1
                        continue
                    if sh is None:
                        modes.append([FISSION.get(mode, "SF"), round(f, 8), None])
                        continue
                    name, dz, da = sh
                    zz, aa = z + dz, i.mass_number + da
                    child = f"{zz}-{aa}" if zz >= 1 and aa >= zz else None
                    modes.append([name, round(f, 8), child])
                # fusionar modos repetidos (EC y EC+B+ al mismo hijo)
                merged: dict[tuple, list] = {}
                for m in modes:
                    k = (m[0], m[2])
                    if k in merged:
                        merged[k][1] = round(merged[k][1] + m[1], 8)
                    else:
                        merged[k] = m
                modes = sorted(merged.values(), key=lambda m: -m[1])
            key = f"{z}-{i.mass_number}"
            nuclides[key] = {
                "z": z, "a": i.mass_number, "m": i.mass,
                "hl": hl, "st": 1 if stable else 0,
                "ab": i.abundance,
                "d": modes,
            }
    OUT.write_text(json.dumps({"version": 1, "nuclides": nuclides}, ensure_ascii=False,
                              separators=(",", ":")), encoding="utf-8")
    radio = sum(1 for n in nuclides.values() if n["d"])
    print(f"OK: {len(nuclides)} nucleidos ({radio} con decaimiento) -> {OUT.relative_to(ROOT)}")
    if unknown_modes:
        print("Modos sin traducir (se omiten):", unknown_modes)


if __name__ == "__main__":
    main()
