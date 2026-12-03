"""Valida mendeleev_app/data/elements.json contra el contrato de core/schema.py.

Chequea: los 118 Z presentes y en orden, claves completas, tipos según
`Kind`, rangos plausibles por propiedad, categorías y fases válidas, y
posiciones (xpos, ypos) únicas. Uso:
    .venv/Scripts/python tools/validate_dataset.py
Sale con código 1 si encuentra errores.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mendeleev_app.core.schema import (  # noqa: E402
    CATEGORIES, PHASES, PROPERTIES, STRUCTURAL_KEYS, Kind,
)

DATA = ROOT / "mendeleev_app" / "data" / "elements.json"

# Rangos plausibles (mín, máx) en las unidades de schema.py. El generador los
# usa también para descartar valores incoherentes del Excel.
RANGES: dict[str, tuple[float, float]] = {
    "z": (1, 118),
    "group": (1, 18),
    "period": (1, 7),
    "atomic_weight": (1.0, 300.0),
    "valence_electrons": (0, 32),
    "atomic_radius": (20, 400),
    "covalent_radius": (20, 300),
    "vdw_radius": (100, 400),
    "electronegativity": (0.5, 4.0),
    "electron_affinity": (-100, 400),
    "ionization_energy": (300, 2500),
    "density": (1e-5, 50),
    "molar_volume": (1, 30000),
    "melting_point": (-273.15, 4000),
    "boiling_point": (-273.15, 6500),
    "critical_temperature": (1, 10000),
    "critical_pressure": (0.1, 1000),
    "fusion_heat": (0.01, 100),
    "evaporation_heat": (0.05, 1000),
    "specific_heat": (0.05, 15),
    "thermal_conductivity": (0.001, 3000),
    "thermal_expansion": (0.1, 300),
    "electrical_conductivity": (1e-25, 100),
    "resistivity": (1, 1e30),
    "magnetic_susceptibility": (-0.01, 0.1),
    "curie_point": (1, 2000),
    "superconducting_point": (0.001, 30),
    "young_modulus": (0.5, 1500),
    "poisson_ratio": (0.0, 0.5),
    "brinell_hardness": (0.05, 5000),
    "mohs_hardness": (0.1, 10),
    "sound_speed": (100, 20000),
    "refractive_index": (1.0, 5.0),
    "isotope_count": (1, 100),
    "abundance_crust": (0, 5e5),
    "abundance_sea": (0, 1e6),
}

LIST_ITEM_RANGES = {"ionization_energies": (300, 3e7)}


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate(path: Path = DATA) -> list[str]:
    errors: list[str] = []
    data = json.loads(path.read_text(encoding="utf-8"))
    elements = data.get("elements", [])
    zs = [e.get("z") for e in elements]
    if zs != list(range(1, 119)):
        errors.append(f"Se esperaban Z 1..118 en orden; hay {len(zs)} elementos")

    keys = {p.key for p in PROPERTIES} | set(STRUCTURAL_KEYS)
    seen_pos: dict[tuple, int] = {}
    for e in elements:
        z = e.get("z")
        tag = f"Z={z} ({e.get('symbol')})"
        missing = keys - e.keys()
        extra = e.keys() - keys
        if missing:
            errors.append(f"{tag}: faltan claves {sorted(missing)}")
        if extra:
            errors.append(f"{tag}: claves fuera del contrato {sorted(extra)}")
        for k in STRUCTURAL_KEYS:
            if e.get(k) in (None, ""):
                errors.append(f"{tag}: clave estructural vacía '{k}'")

        pos = (e.get("xpos"), e.get("ypos"))
        if not all(isinstance(p, int) and p > 0 for p in pos):
            errors.append(f"{tag}: posición inválida {pos}")
        elif pos in seen_pos:
            errors.append(f"{tag}: posición {pos} repetida con Z={seen_pos[pos]}")
        else:
            seen_pos[pos] = z

        if e.get("category") not in CATEGORIES:
            errors.append(f"{tag}: categoría desconocida {e.get('category')!r}")
        if e.get("phase") is not None and e["phase"] not in PHASES:
            errors.append(f"{tag}: fase inválida {e['phase']!r}")

        for p in PROPERTIES:
            v = e.get(p.key)
            if v is None:
                continue
            if p.kind is Kind.NUM:
                if not is_num(v):
                    errors.append(f"{tag}: {p.key} debería ser número y es {v!r}")
                    continue
                lo, hi = RANGES.get(p.key, (-math.inf, math.inf))
                if not lo <= v <= hi:
                    errors.append(f"{tag}: {p.key}={v} fuera de rango [{lo}, {hi}]")
            elif p.kind is Kind.TEXT:
                if not isinstance(v, str) or not v.strip():
                    errors.append(f"{tag}: {p.key} debería ser texto no vacío y es {v!r}")
                elif v != v.strip() or "\xa0" in v or "#VALUE" in v:
                    errors.append(f"{tag}: {p.key} tiene espacios o basura: {v!r}")
            elif p.kind is Kind.LIST:
                if not isinstance(v, list) or not v:
                    errors.append(f"{tag}: {p.key} debería ser lista no vacía y es {v!r}")
                    continue
                for item in v:
                    if not (isinstance(item, str) or is_num(item)):
                        errors.append(f"{tag}: {p.key} tiene un ítem inválido {item!r}")
                lo, hi = LIST_ITEM_RANGES.get(p.key, (-math.inf, math.inf))
                if any(is_num(i) and not lo <= i <= hi for i in v):
                    errors.append(f"{tag}: {p.key} tiene ítems fuera de rango")
            elif p.kind is Kind.BOOL and not isinstance(v, bool):
                errors.append(f"{tag}: {p.key} debería ser booleano y es {v!r}")

        mp, bp = e.get("melting_point"), e.get("boiling_point")
        if is_num(mp) and is_num(bp) and mp > bp and z != 33:  # el As sublima
            errors.append(f"{tag}: punto de fusión ({mp}) mayor que el de ebullición ({bp})")
    return errors


def main() -> None:
    errors = validate()
    if errors:
        print(f"ERROR: {len(errors)} problemas en el dataset")
        for err in errors:
            print("  -", err)
        sys.exit(1)
    print("OK: dataset válido (118 elementos)")


if __name__ == "__main__":
    main()
