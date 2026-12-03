"""Genera mendeleev_app/data/elements.json (versión bootstrap).

Fuente: librería `mendeleev` (datos curados, MIT) + nombres en español de
la planilla original. Uso:
    .venv/Scripts/python tools/build_dataset.py [ruta/al/Elementulik.xlsx]

La subsesión de dataset amplía este script (textos en español, propiedades
del Excel validadas, isótopos, unidades) respetando core/schema.py.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

from mendeleev_app.core.schema import PROPERTIES  # noqa: E402

OUT = ROOT / "mendeleev_app" / "data" / "elements.json"
DEFAULT_XLSX = Path(r"F:\OneDrive\Excel\Elementulik.xlsx")
EV_TO_KJMOL = 96.4853

SERIES = {
    "Alkali metals": "alkali",
    "Alkaline earth metals": "alkaline_earth",
    "Transition metals": "transition",
    "Poor metals": "post_transition",
    "Lanthanides": "lanthanide",
    "Actinides": "actinide",
    "Metalloids": "metalloid",
    "Nonmetals": "nonmetal",
    "Halogens": "halogen",
    "Noble gases": "noble_gas",
}


def spanish_names(xlsx: Path) -> dict[int, str]:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
        ws = wb["Elementos"]
        out = {}
        for row in ws.iter_rows(min_row=2, max_col=2, values_only=True):
            if isinstance(row[0], int) and row[1]:
                out[row[0]] = str(row[1]).strip()
        return out
    except Exception as exc:  # planilla opcional
        print(f"Aviso: no se pudieron leer nombres del Excel ({exc})")
        return {}


def position(z: int, period: int, group: int | None) -> tuple[int, int]:
    if 57 <= z <= 71:
        return 3 + (z - 57), 9
    if 89 <= z <= 103:
        return 3 + (z - 89), 10
    return int(group), int(period)


def k_to_c(v):
    return None if v is None else round(v - 273.15, 2)


def clean(v):
    if v is None:
        return None
    try:
        import math
        if isinstance(v, float) and math.isnan(v):
            return None
    except Exception:
        pass
    return v


def main() -> None:
    xlsx = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_XLSX
    names_es = spanish_names(xlsx)
    from mendeleev import element as mel

    elements = []
    for z in range(1, 119):
        m = mel(z)
        ies = [round(v * EV_TO_KJMOL, 1) for _, v in sorted((m.ionenergies or {}).items()) if v]
        oxs = sorted(set(int(o) for o in (m.oxistates or [])))
        group = m.group_id
        x, y = position(z, int(m.period), group)
        ea = m.electron_affinity
        en = m.en_pauling
        e = {key.key: None for key in PROPERTIES}
        e.update(
            z=z,
            symbol=m.symbol,
            name=names_es.get(z, m.name),
            name_en=m.name,
            category=SERIES.get(m.series or "", "unknown"),
            xpos=x,
            ypos=y,
            group=int(group) if group else None,
            period=int(m.period),
            block=m.block,
            atomic_weight=m.atomic_weight,
            cas=m.cas,
            electron_config=m.econf,
            oxidation_states=[f"{o:+d}" if o else "0" for o in oxs] or None,
            valence_electrons=m.nvalence() if callable(m.nvalence) else m.nvalence,
            atomic_radius=m.atomic_radius,
            covalent_radius=m.covalent_radius_pyykko,
            vdw_radius=m.vdw_radius,
            electronegativity=round(en, 2) if en else None,
            electron_affinity=round(ea * EV_TO_KJMOL, 1) if ea is not None else None,
            ionization_energy=ies[0] if ies else None,
            ionization_energies=ies or None,
            density=m.density,
            melting_point=k_to_c(m.melting_point),
            boiling_point=k_to_c(m.boiling_point),
            fusion_heat=m.fusion_heat,
            evaporation_heat=m.evaporation_heat,
            specific_heat=m.specific_heat_capacity,
            thermal_conductivity=m.thermal_conductivity,
            crystal_structure=m.lattice_structure,
            radioactive=bool(m.is_radioactive),
            isotope_count=len(m.isotopes) if m.isotopes else None,
            discovery_year=str(int(m.discovery_year)) if m.discovery_year else None,
            discoverers=m.discoverers,
            discovery_location=m.discovery_location,
            name_origin=m.name_origin,
            abundance_crust=m.abundance_crust,
            abundance_sea=m.abundance_sea,
        )
        elements.append({k: clean(v) for k, v in e.items()})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"version": 1, "elements": elements}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK: {len(elements)} elementos -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
