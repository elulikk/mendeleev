"""Genera mendeleev_app/data/elements.json e isotopes.json.

Fuentes:
- Librería `mendeleev` (datos curados, MIT): base de casi todas las propiedades
  e isótopos.
- Planilla `Elementulik.xlsx` (hoja *Elementos*): propiedades que `mendeleev`
  no trae (mecánicas, eléctricas, magnéticas, críticas, color, alótropos...).
  Cada valor se parsea (coma decimal, "×107", "×10-6"), se convierte a las
  unidades de core/schema.py y se descarta (null) si es incoherente.
- tools/textos_es.py: nombres RAE y traducciones al español.

Uso:
    .venv/Scripts/python tools/build_dataset.py [ruta/al/Elementulik.xlsx]
"""
from __future__ import annotations

import json
import math
import re
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
warnings.filterwarnings("ignore")

from mendeleev_app.core.schema import PHASES, PROPERTIES  # noqa: E402
from textos_es import (  # noqa: E402
    COUNTRIES_ES, DECAY_ES, DISCOVERERS_ES, DISCOVERY_LOCATION_ES, DISCOVERY_YEAR_ES,
    EXCEL_LATTICE, LATTICE_ES, LATTICE_SYSTEM, NAME_ORIGIN_ES, NAMES_ES, NAMES_LATIN, OXIDE_CHARACTER,
    SPACE_GROUP_ES,
)
from validate_dataset import RANGES  # noqa: E402

DATA_DIR = ROOT / "mendeleev_app" / "data"
OUT = DATA_DIR / "elements.json"
OUT_ISO = DATA_DIR / "isotopes.json"
DEFAULT_XLSX = Path(r"F:\OneDrive\Excel\Elementulik.xlsx")
EV_TO_KJMOL = 96.4853
ROOM_K = 298.15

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

# ---------------------------------------------------------------- Excel ----

# Columna del Excel -> fragmento esperado del encabezado (se verifica al leer).
XL_COLS = {
    "young": (5, "Young"),
    "expansion": (6, "Expansi"),
    "sound": (8, "sonido"),
    "brinell": (16, "Brinell"),
    "color": (17, "Color"),
    "crit_p": (19, "Presi"),
    "crit_t": (20, "Temperatura Cr"),
    "curie": (21, "Curie"),
    "elec_type": (23, "Tipo El"),
    "elec_cond": (24, "Conductividad El"),
    "en": (26, "Electronegatividad"),
    "mag_type": (31, "Tipo Magn"),
    "mag_sus": (32, "Susceptibilidad"),
    "lattice": (4, "Estructura Cristalina"),
    "phase": (38, "Fase"),
    "poisson": (39, "Poisson"),
    "term": (40, "Cu"),
    "refr": (42, "ndice Refractivo"),
    "resist": (43, "Resistividad"),
    "supercond": (44, "Superconductividad"),
    "therm_cond": (45, "Conductividad T"),
    "sg_num": (51, "mero de Grupos Espaciales"),
    "sg_name": (52, "Nombre del Grupo Espacial"),
    "allotropes": (64, "alotr"),
    "origin": (65, "Debe su Nombre"),
}

# Valores del Excel verificados como erróneos contra referencias (CRC,
# WebElements): se descartan. Nunca se reemplazan por valores inventados.
XL_REJECT: dict[tuple[int, str], str] = {
    (47, "brinell"): "24,5 MPa (la plata ronda 206–250 MPa)",
    (79, "brinell"): "2450 MPa (el oro ronda 188–245 MPa)",
    (46, "brinell"): "37,3 MPa (el paladio ronda 320–610 MPa)",
    (15, "elec_type"): "el fósforo blanco es aislante, no conductor",
    (15, "elec_cond"): "1×10⁷ S/m es un valor de metal; el fósforo es aislante",
    (15, "resist"): "1×10⁻⁷ Ω·m es un valor de metal; el fósforo es aislante",
    (32, "sg_name"): "el germanio es Fd-3m (tipo diamante, n.º 227), no Fm-3m",
    (32, "sg_num"): "el germanio es el grupo 227, no 225",
}

# `mendeleev` da la estructura del diamante; la forma estable a 25 °C es el grafito.
LATTICE_FIX = {6: "HEX"}

# Filas del Excel con las columnas corridas (en el Og, "Punto de Curie" dice
# "Emisión Alfa"): se ignoran completas.
XL_SHIFTED_ROWS = {118}

# El texto "Debe su Nombre" del Excel en estos elementos da una etimología
# dudosa ("iren = metal sagrado", "nitrogenium"): se usa la traducción curada.
XL_ORIGIN_SKIP = {7, 26}

# Isótopo más estable confirmado cuando `mendeleev` incluye uno no confirmado
# (²⁹⁵Og figura con 680 ms; el único confirmado es ²⁹⁴Og, ~0,7 ms).
MOST_STABLE_FIX = {118: 294}

# Correcciones de un error de separador decimal evidente.
XL_FIX: dict[tuple[int, str], float] = {
    (6, "refr"): 2.417,  # diamante: el Excel dice 2417
}

COLOR_ES = {
    "Sin Color": "Incoloro", "Copper": "Cobrizo", "Gold": "Dorado", "Red": "Rojo pardo",
    "Grisáceo": "Grisáceo", "Plateado": "Plateado", "Gris": "Gris", "Negro": "Negro",
    "Amarillo": "Amarillo",
}
COLOR_FIX = {9: "Amarillo pálido", 15: "Blanco", 17: "Amarillo verdoso"}

ALLOTROPES_FIX = {
    5: "Boro α romboédrico, boro β romboédrico, boro α tetragonal",
    8: "Dioxígeno, ozono (trioxígeno)",
    9: "Diflúor",
    17: "Dicloro",
    33: "Arsénico amarillo, arsénico negro, arsénico gris",
    35: "Dibromo",
    51: "Antimonio gris, antimonio amarillo, antimonio negro",
    53: "Diyodo",
}

MAG_TYPES = {"Diamagnético", "Paramagnético", "Ferromagnético", "Antiferromagnético"}
ELEC_TYPES = {"Conductor", "Aislante", "Semiconductor"}

NUM_RE = re.compile(r"^\s*([-−]?\d+(?:[.,]\d*)?)\s*(?:×\s*10\s*([-−]?\d+))?")
SUP = str.maketrans("0123456789-+", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺")
SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def parse_num(v) -> float | None:
    """Número de una celda del Excel: 1,4×107 S/m -> 1.4e7; '6,×10-6 K-1' -> 6e-6."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    s = str(v).replace("\xa0", " ").strip()
    m = NUM_RE.match(s)
    if not m:
        return None
    mant = float(m.group(1).replace("−", "-").replace(",", "."))
    exp = int(m.group(2).replace("−", "-")) if m.group(2) else 0
    return mant * 10.0 ** exp


def clean_text(v) -> str | None:
    if v is None:
        return None
    s = re.sub(r"\s+", " ", str(v).replace("\xa0", " ")).strip()
    return s or None


def read_excel(xlsx: Path) -> dict[int, dict[str, object]]:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    except Exception as exc:  # planilla opcional
        print(f"Aviso: no se pudo leer el Excel ({exc}); sigo sin esos datos")
        return {}
    rows = list(wb["Elementos"].iter_rows(values_only=True))
    header = rows[0]
    for name, (col, frag) in XL_COLS.items():
        if frag not in str(header[col]):
            raise SystemExit(f"El Excel cambió: columna {col} ({name}) es {header[col]!r}")
    out: dict[int, dict[str, object]] = {}
    for r in rows[1:]:
        if isinstance(r[0], int) and 1 <= r[0] <= 118 and r[0] not in XL_SHIFTED_ROWS:
            out[r[0]] = {name: r[col] for name, (col, _) in XL_COLS.items()}
    return out


def in_range(key: str, v: float | None) -> float | None:
    if v is None:
        return None
    lo, hi = RANGES[key]
    return v if lo <= v <= hi else None


def excel_props(z: int, xl: dict[str, object], weight: float | None, log: list[str]) -> dict:
    """Propiedades del Excel ya validadas y en unidades del schema."""
    raw = {k: v for k, v in xl.items() if (z, k) not in XL_REJECT}
    num = {k: parse_num(v) for k, v in raw.items()}
    num.update({k: v for (zz, k), v in XL_FIX.items() if zz == z})
    out: dict[str, object] = {}

    mag = clean_text(raw.get("mag_type"))
    mag = mag if mag in MAG_TYPES else None
    out["magnetic_type"] = mag
    elec = clean_text(raw.get("elec_type"))
    out["electrical_type"] = elec if elec in ELEC_TYPES else None

    def put(key, value, factor=1.0):
        v = None if value is None else value * factor
        ok = in_range(key, v)
        if v is not None and ok is None:
            log.append(f"Z={z} {key}: descartado {value!r} (fuera de rango)")
        out[key] = ok

    put("electronegativity", num.get("en"))
    put("thermal_conductivity", num.get("therm_cond"))
    put("young_modulus", num.get("young"))
    put("thermal_expansion", num.get("expansion"), 1e6)       # K⁻¹ -> µm/(m·K)
    put("sound_speed", num.get("sound"))
    put("brinell_hardness", num.get("brinell"))
    put("critical_pressure", num.get("crit_p"))
    put("critical_temperature", num.get("crit_t"))
    put("poisson_ratio", num.get("poisson"))
    put("refractive_index", num.get("refr"))
    put("electrical_conductivity", num.get("elec_cond"), 1e-6)  # S/m -> MS/m
    put("resistivity", num.get("resist"), 1e9)                  # Ω·m -> nΩ·m

    # σ·ρ tiene que dar ~1: si no, alguna de las dos está mal y no sabemos cuál.
    s, r = out["electrical_conductivity"], out["resistivity"]
    if s and r and not 0.2 <= (s * 1e6) * (r * 1e-9) <= 5:
        log.append(f"Z={z} conductividad y resistividad incoherentes: descartadas")
        out["electrical_conductivity"] = out["resistivity"] = None

    # Curie: solo en elementos con orden magnético (no diamagnéticos).
    curie = num.get("curie")
    if curie is not None and mag not in ("Ferromagnético", "Paramagnético", "Antiferromagnético"):
        log.append(f"Z={z} curie_point: descartado {raw.get('curie')!r} (no magnético)")
        curie = None
    put("curie_point", curie)

    sc = num.get("supercond")
    if sc is not None and mag == "Ferromagnético":
        log.append(f"Z={z} superconducting_point: descartado {sc} (ferromagnético)")
        sc = None
    put("superconducting_point", sc)

    # Susceptibilidad: la columna mezcla unidades. Solo se usan los valores
    # másicos SI (m³/kg, del orden de 1e-9..1e-5) y se pasan a molar CGS:
    # χ_mol [cm³/mol] = χ_masa [m³/kg] · M [g/mol] · 1e3 / (4π).
    chi = num.get("mag_sus")
    out["magnetic_susceptibility"] = None
    if chi is not None and weight:
        if abs(chi) >= 1e-3:
            log.append(f"Z={z} magnetic_susceptibility: descartado {raw.get('mag_sus')!r} (unidad desconocida)")
        elif (mag == "Diamagnético" and chi > 0) or (mag in ("Paramagnético", "Ferromagnético") and chi < 0):
            log.append(f"Z={z} magnetic_susceptibility: signo incoherente con {mag}")
        else:
            out["magnetic_susceptibility"] = in_range(
                "magnetic_susceptibility", float(f"{chi * weight * 1e3 / (4 * math.pi):.4g}"))

    color = clean_text(raw.get("color"))
    out["color"] = (COLOR_FIX.get(z) or COLOR_ES.get(color)) if color else None

    allo = clean_text(raw.get("allotropes"))
    if z in ALLOTROPES_FIX:
        allo = ALLOTROPES_FIX[z]
    elif allo in (None, "Ninguno"):
        allo = None
    else:
        parts = [p.strip() for p in allo.split(",") if p.strip()]
        allo = ", ".join(p.capitalize() if i == 0 else p.lower() for i, p in enumerate(parts))
    out["allotropes"] = allo

    term = clean_text(raw.get("term"))
    m = re.fullmatch(r"(\d+)([SPDFGHIKL])(\d+(?:/2)?)", term or "")
    if m:
        j = m.group(3)
        j = j.split("/")[0].translate(SUB) + "/₂" if "/" in j else j.translate(SUB)
        out["quantum_term"] = m.group(1).translate(SUP) + m.group(2) + j
    else:
        if term:
            log.append(f"Z={z} quantum_term: descartado {term!r}")
        out["quantum_term"] = None

    out["_sg_name"] = clean_text(raw.get("sg_name"))
    out["_sg_num"] = num.get("sg_num")
    out["_phase"] = clean_text(raw.get("phase"))
    out["_lattice"] = clean_text(raw.get("lattice"))
    out["_origin"] = None if z in XL_ORIGIN_SKIP else clean_text(raw.get("origin"))
    return out


def sg_system(n: int) -> str:
    return ("triclínico" if n <= 2 else "monoclínico" if n <= 15 else "ortorrómbico" if n <= 74
            else "tetragonal" if n <= 142 else "trigonal" if n <= 167 else "hexagonal" if n <= 194
            else "cúbico")


def origin_from_excel(text: str | None) -> str | None:
    """Del texto largo del Excel, solo las oraciones que hablan del nombre."""
    if not text:
        return None
    t = re.sub(r",\s*(?=[A-ZÁÉÍÓÚÑ])", ". ", text)  # el Excel usa comas como puntos
    t = re.sub(r"\b([A-Z])\. (?=[A-Z][a-z])", r"\1. ", t)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", t) if s.strip()]
    keep = [s for s in sentences if re.search(r"nombr|proviene|deriva", s, re.I)]
    if not keep:
        return None
    res = " ".join(keep).rstrip(",")
    return res if res.endswith(".") else res + "."


# ------------------------------------------------------------ isótopos -----

HL_UNIT_S = {
    "ysec": 1e-24, "zsec": 1e-21, "asec": 1e-18, "psec": 1e-12, "nsec": 1e-9,
    "usec": 1e-6, "msec": 1e-3, "sec": 1.0, "minute": 60.0, "hour": 3600.0, "day": 86400.0,
}
YEAR_S = 365.25 * 86400
for _p, _e in (("", 0), ("k", 3), ("M", 6), ("G", 9), ("T", 12), ("P", 15), ("E", 18), ("Z", 21), ("Y", 24)):
    HL_UNIT_S[f"{_p}year"] = YEAR_S * 10 ** _e


def es_num(v: float, sig: int = 4) -> str:
    s = f"{v:.{sig}g}"
    if "e" in s:
        mant, exp = s.split("e")
        return f"{mant.replace('.', ',')} × 10{str(int(exp)).translate(SUP)}"
    return s.replace(".", ",")


def format_half_life(seconds: float) -> str:
    if seconds >= YEAR_S:
        y = seconds / YEAR_S
        if y < 1e4:
            return f"{es_num(y)} {'año' if es_num(y) == '1' else 'años'}"
        exp = int(math.floor(math.log10(y)))
        return f"{es_num(y / 10 ** exp, 3)} × 10{str(exp).translate(SUP)} años"
    for unit, size in (("días", 86400), ("h", 3600), ("min", 60), ("s", 1), ("ms", 1e-3),
                       ("µs", 1e-6), ("ns", 1e-9), ("ps", 1e-12)):
        if seconds >= size:
            return f"{es_num(seconds / size)} {unit}"
    return f"{es_num(seconds)} s"


def decay_label(mode: str) -> str:
    if mode in DECAY_ES:
        return DECAY_ES[mode]
    m = re.fullmatch(r"(\d+)([A-Z][a-z]?)", mode)
    if m:
        return f"Emisión de cúmulo ({m.group(1).translate(SUP)}{m.group(2)})"
    return mode


def main_decay(iso) -> str | None:
    modes = [d for d in (iso.decay_modes or []) if not d.is_allowed_not_observed]
    if not modes:
        return None
    best = max(modes, key=lambda d: d.intensity if d.intensity is not None else -1)
    return decay_label(best.mode)


def isotope_data(m) -> tuple[list[dict], dict]:
    isos = []
    for i in sorted(m.isotopes, key=lambda i: i.mass_number):
        # `mendeleev` marca como "estables" isótopos con vida media desconocida
        # (no ligados): estable de verdad = sin decaimiento y con abundancia natural.
        stable = bool(i.is_stable) and i.abundance is not None
        hl_s = None
        if not stable and i.half_life is not None and i.half_life_unit in HL_UNIT_S:
            hl_s = i.half_life * HL_UNIT_S[i.half_life_unit]
        isos.append({
            "mass_number": i.mass_number,
            "mass": i.mass,
            "abundance": i.abundance,
            "half_life": "Estable" if stable else (format_half_life(hl_s) if hl_s else None),
            "half_life_s": hl_s,
            "decay_mode": None if stable else main_decay(i),
            "stable": stable,
            "_iso": i,
        })
    stable = [i for i in isos if i["stable"]]
    summary: dict[str, object] = {
        "stable_isotopes": [f"{str(i['mass_number']).translate(SUP)}{m.symbol}" for i in stable] or None,
        "isotope_count": len(isos) or None,
    }
    if stable:
        summary.update(half_life="Estable", decay_mode=None, radioactive=False)
    else:
        known = [i for i in isos if i["half_life_s"]
                 and MOST_STABLE_FIX.get(m.atomic_number, i["mass_number"]) == i["mass_number"]]
        best = max(known, key=lambda i: i["half_life_s"]) if known else None
        summary.update(
            half_life=f"{best['half_life']} ({str(best['mass_number']).translate(SUP)}{m.symbol})" if best else None,
            decay_mode=best["decay_mode"] if best else None,
            radioactive=True,
        )
    for i in isos:
        del i["_iso"]
    return isos, summary


# ---------------------------------------------------------- mendeleev -----

def position(z: int, period: int, group: int | None) -> tuple[int, int]:
    if 57 <= z <= 71:
        return 3 + (z - 57), 9
    if 89 <= z <= 103:
        return 3 + (z - 89), 10
    return int(group), int(period)


def k_to_c(v):
    return None if v is None else round(v - 273.15, 2)


def category(z: int, series: str | None) -> str:
    if z >= 109:
        return "unknown"          # propiedades químicas no medidas
    if 57 <= z <= 71:
        return "lanthanide"
    if 89 <= z <= 103:
        return "actinide"
    return SERIES.get(series or "", "unknown")


def full_config(m) -> str | None:
    try:
        conf = m.ec.conf
    except Exception:
        return None
    order = "spdfghi"
    items = sorted(conf.items(), key=lambda kv: (kv[0][0], order.index(kv[0][1])))
    return " ".join(f"{n}{l}{c}" for (n, l), c in items)


def phase_at_room(mp_k, bp_k, excel_phase: str | None) -> str:
    if mp_k is not None and mp_k > ROOM_K:
        return "Sólido"
    if mp_k is not None and bp_k is not None:
        return "Líquido" if bp_k > ROOM_K else "Gas"
    # Sin punto de fusión (sublima o no se midió): uso el Excel si es válido.
    return excel_phase if excel_phase in PHASES else "Desconocido"


def discovery(m, z: int) -> tuple[str | None, str | None, str | None]:
    who = (m.discoverers or "").strip().rstrip(".")
    if who.lower().startswith("known to the ancients"):
        return "Antigüedad", "Conocido desde la Antigüedad", None
    year = DISCOVERY_YEAR_ES.get(z) or (str(int(m.discovery_year)) if m.discovery_year else None)
    who_es = DISCOVERERS_ES.get(z) or (who.replace(" and ", " y ").replace("Sir ", "") or None)
    if who_es and " y " not in who_es and ", " in who_es:
        head, _, last = who_es.rpartition(", ")
        who_es = f"{head} y {last}"
    loc = DISCOVERY_LOCATION_ES.get(z)
    if loc is None and m.discovery_location:
        loc = " / ".join(COUNTRIES_ES.get(p.strip(), p.strip()) for p in m.discovery_location.split("/"))
    return year, who_es, loc


def clean(v):
    """Saca NaN y el ruido de coma flotante (110.00000000000001 -> 110.0)."""
    if isinstance(v, float):
        return float(f"{v:.10g}") if math.isfinite(v) else None
    if isinstance(v, list):
        return [clean(i) for i in v]
    return v


def fix_econf(conf: str | None) -> str | None:
    """`mendeleev` omite el 1 de las subcapas con un electrón ("4s" -> "4s1")."""
    return re.sub(r"(\d[spdfg])(?=\s|$)", r"\g<1>1", conf) if conf else None


def main() -> None:
    xlsx = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_XLSX
    excel = read_excel(xlsx)
    from mendeleev import element as mel

    log: list[str] = []
    elements, isotopes = [], {}
    for z in range(1, 119):
        m = mel(z)
        ies = [round(v * EV_TO_KJMOL, 1) for _, v in sorted((m.ionenergies or {}).items()) if v]
        oxs = sorted(set(int(o) for o in (m.oxistates or [])))
        group = m.group_id
        x, y = position(z, int(m.period), group)
        ea, en = m.electron_affinity, m.en_pauling
        xl = excel_props(z, excel.get(z, {}), m.atomic_weight, log)
        isos, iso_summary = isotope_data(m)
        isotopes[str(z)] = isos

        lattice = LATTICE_FIX.get(z) or m.lattice_structure or EXCEL_LATTICE.get(xl["_lattice"] or "")
        space_group = None
        if xl["_sg_name"] and xl["_sg_num"]:
            n = int(xl["_sg_num"])
            fam = {"trigonal": "hexagonal"}  # misma familia cristalina
            if lattice and fam.get(LATTICE_SYSTEM.get(lattice), LATTICE_SYSTEM.get(lattice)) != fam.get(sg_system(n), sg_system(n)):
                log.append(f"Z={z} space_group: {xl['_sg_name']} ({sg_system(n)}) no coincide con {lattice}; descartado")
            elif xl["_sg_name"] in SPACE_GROUP_ES:
                space_group = f"{SPACE_GROUP_ES[xl['_sg_name']]} (n.º {n})"
        year, who, where = discovery(m, z)

        e = {p.key: None for p in PROPERTIES}
        e.update({k: v for k, v in xl.items() if not k.startswith("_")})
        e.update(iso_summary)
        e.update(
            z=z,
            symbol=m.symbol,
            name=NAMES_ES[z],
            name_en=m.name,
            name_latin=NAMES_LATIN[z],
            oxide_character=OXIDE_CHARACTER.get(z),
            category=category(z, m.series),
            xpos=x,
            ypos=y,
            group=int(group) if group else None,
            period=int(m.period),
            block=m.block,
            atomic_weight=m.atomic_weight,
            cas=m.cas,
            electron_config=fix_econf(m.econf),
            electron_config_full=full_config(m),
            oxidation_states=[f"{o:+d}" if o else "0" for o in oxs] or None,
            valence_electrons=m.nvalence() if callable(m.nvalence) else m.nvalence,
            atomic_radius=m.atomic_radius,
            covalent_radius=m.covalent_radius_pyykko,
            vdw_radius=m.vdw_radius,
            # El Excel trae la escala de Pauling revisada (Au 2,54; W 2,36; Pb 2,33),
            # que coincide con CRC; `mendeleev` usa valores viejos en varios metales.
            electronegativity=xl["electronegativity"] or (round(en, 2) if en else None),
            electron_affinity=round(ea * EV_TO_KJMOL, 1) if ea is not None else None,
            ionization_energy=round(m.ionenergies[1] * EV_TO_KJMOL, 1) if (m.ionenergies or {}).get(1) else None,
            ionization_energies=ies or None,
            phase=phase_at_room(m.melting_point, m.boiling_point, xl["_phase"]),
            density=m.density,
            crystal_structure=LATTICE_ES.get(lattice) if lattice else None,
            space_group=space_group,
            molar_volume=round(m.atomic_volume, 2) if m.atomic_volume else None,
            melting_point=k_to_c(m.melting_point),
            boiling_point=k_to_c(m.boiling_point),
            fusion_heat=m.fusion_heat,
            evaporation_heat=m.evaporation_heat,
            specific_heat=m.specific_heat_capacity,
            # Carbono: `mendeleev` da 1,59 (amorfo); el grafito ronda 140 W/(m·K).
            thermal_conductivity=(xl["thermal_conductivity"] if z == 6 else m.thermal_conductivity)
            or xl["thermal_conductivity"],
            discovery_year=year,
            discoverers=who,
            discovery_location=where,
            name_origin=origin_from_excel(xl["_origin"]) or NAME_ORIGIN_ES[z],
            abundance_crust=m.abundance_crust,
            abundance_sea=m.abundance_sea,
        )
        # Valores calculados que quedaron fuera de rango no se publican.
        for k, (lo, hi) in RANGES.items():
            v = e.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and not lo <= v <= hi:
                log.append(f"Z={z} {k}: descartado {v} (fuera de rango)")
                e[k] = None
        elements.append({k: clean(v) for k, v in e.items()})

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"version": 2, "elements": elements}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    OUT_ISO.write_text(json.dumps({"version": 1, "isotopes": isotopes}, ensure_ascii=False,
                                  separators=(",", ":")), encoding="utf-8")
    for line in log:
        print("  ·", line)
    print(f"OK: {len(elements)} elementos -> {OUT.relative_to(ROOT)}")
    print(f"OK: {sum(map(len, isotopes.values()))} isótopos -> {OUT_ISO.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
