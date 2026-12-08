"""Contrato de datos de Mendeleev.

Cada elemento en `data/elements.json` es un dict plano cuyas claves son las
`key` de PROPERTIES (más las claves estructurales de STRUCTURAL_KEYS).
Valores faltantes = null. Textos en español. Números en las unidades de `unit`.

Este archivo es la fuente única de verdad: la UI, el exportador y el
generador del dataset lo leen. Para sumar una propiedad, agregala acá y en
`tools/build_dataset.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Kind(str, Enum):
    NUM = "num"        # float/int
    TEXT = "text"      # str
    LIST = "list"      # list[str | float]
    BOOL = "bool"


@dataclass(frozen=True, slots=True)
class Prop:
    key: str
    label: str            # nombre largo en español
    short: str            # etiqueta corta (tarjetas chicas, exportador)
    group: str            # clave de GROUPS
    kind: Kind = Kind.NUM
    unit: str = ""
    decimals: int | None = None   # None = automático


GROUPS: dict[str, str] = {
    "id": "Identidad",
    "atom": "Estructura atómica",
    "phys": "Propiedades físicas",
    "thermo": "Termodinámica",
    "em": "Eléctricas y magnéticas",
    "mech": "Mecánicas y ópticas",
    "nuclear": "Nuclear",
    "history": "Historia",
    "abund": "Abundancia",
}

# Claves siempre presentes (no se listan como propiedades seleccionables).
STRUCTURAL_KEYS = ("z", "symbol", "name", "category", "xpos", "ypos")

PROPERTIES: tuple[Prop, ...] = (
    # Identidad
    Prop("z", "Número atómico", "Z", "id", decimals=0),
    Prop("symbol", "Símbolo", "Símb.", "id", Kind.TEXT),
    Prop("name", "Nombre", "Nombre", "id", Kind.TEXT),
    Prop("name_en", "Nombre en inglés", "Inglés", "id", Kind.TEXT),
    Prop("name_latin", "Nombre en latín", "Latín", "id", Kind.TEXT),
    Prop("category", "Categoría", "Cat.", "id", Kind.TEXT),
    Prop("group", "Grupo", "Grupo", "id", decimals=0),
    Prop("period", "Período", "Per.", "id", decimals=0),
    Prop("block", "Bloque", "Bloque", "id", Kind.TEXT),
    Prop("atomic_weight", "Masa atómica", "Masa", "id", unit="u", decimals=3),
    Prop("cas", "Número CAS", "CAS", "id", Kind.TEXT),
    # Estructura atómica
    Prop("electron_config", "Configuración electrónica", "Config.", "atom", Kind.TEXT),
    Prop("electron_config_full", "Configuración electrónica completa", "Config. completa", "atom", Kind.TEXT),
    Prop("oxidation_states", "Estados de oxidación", "Oxid.", "atom", Kind.LIST),
    Prop("valence_electrons", "Electrones de valencia", "e⁻ val.", "atom", decimals=0),
    Prop("atomic_radius", "Radio atómico", "R. atóm.", "atom", unit="pm", decimals=0),
    Prop("covalent_radius", "Radio covalente", "R. cov.", "atom", unit="pm", decimals=0),
    Prop("vdw_radius", "Radio de Van der Waals", "R. vdW", "atom", unit="pm", decimals=0),
    Prop("electronegativity", "Electronegatividad (Pauling)", "EN", "atom", decimals=2),
    Prop("oxide_character", "Carácter ácido-base del óxido", "Óxido", "atom", Kind.TEXT),
    Prop("electron_affinity", "Afinidad electrónica", "Af. e⁻", "atom", unit="kJ/mol", decimals=1),
    Prop("ionization_energy", "1.ª energía de ionización", "E. ion.", "atom", unit="kJ/mol", decimals=1),
    Prop("ionization_energies", "Energías de ionización", "E. ion. (todas)", "atom", Kind.LIST, unit="kJ/mol"),
    Prop("quantum_term", "Término fundamental", "Término", "atom", Kind.TEXT),
    # Físicas
    Prop("phase", "Estado a 25 °C", "Estado", "phys", Kind.TEXT),
    Prop("density", "Densidad", "Dens.", "phys", unit="g/cm³", decimals=3),
    Prop("color", "Color", "Color", "phys", Kind.TEXT),
    Prop("crystal_structure", "Estructura cristalina", "Cristal", "phys", Kind.TEXT),
    Prop("space_group", "Grupo espacial", "Gr. esp.", "phys", Kind.TEXT),
    Prop("allotropes", "Alótropos", "Alótropos", "phys", Kind.TEXT),
    Prop("molar_volume", "Volumen molar", "V. molar", "phys", unit="cm³/mol", decimals=2),
    # Termodinámica
    Prop("melting_point", "Punto de fusión", "P. fus.", "thermo", unit="°C", decimals=1),
    Prop("boiling_point", "Punto de ebullición", "P. eb.", "thermo", unit="°C", decimals=1),
    Prop("critical_temperature", "Temperatura crítica", "T. crít.", "thermo", unit="K", decimals=1),
    Prop("critical_pressure", "Presión crítica", "P. crít.", "thermo", unit="MPa", decimals=2),
    Prop("fusion_heat", "Calor de fusión", "ΔH fus.", "thermo", unit="kJ/mol", decimals=2),
    Prop("evaporation_heat", "Calor de vaporización", "ΔH vap.", "thermo", unit="kJ/mol", decimals=1),
    Prop("specific_heat", "Calor específico", "Cp", "thermo", unit="J/(g·K)", decimals=3),
    Prop("thermal_conductivity", "Conductividad térmica", "k", "thermo", unit="W/(m·K)", decimals=2),
    Prop("thermal_expansion", "Expansión térmica", "α", "thermo", unit="µm/(m·K)", decimals=1),
    # Eléctricas y magnéticas
    Prop("electrical_type", "Tipo eléctrico", "T. eléc.", "em", Kind.TEXT),
    Prop("electrical_conductivity", "Conductividad eléctrica", "σ", "em", unit="MS/m", decimals=2),
    Prop("resistivity", "Resistividad", "ρ", "em", unit="nΩ·m", decimals=1),
    Prop("magnetic_type", "Tipo magnético", "T. magn.", "em", Kind.TEXT),
    Prop("magnetic_susceptibility", "Susceptibilidad magnética (molar)", "χ", "em", unit="cm³/mol"),
    Prop("curie_point", "Punto de Curie", "T. Curie", "em", unit="K", decimals=0),
    Prop("superconducting_point", "Temperatura de superconductividad", "T. sc.", "em", unit="K", decimals=2),
    # Mecánicas y ópticas
    Prop("young_modulus", "Módulo de Young", "E", "mech", unit="GPa", decimals=0),
    Prop("poisson_ratio", "Coeficiente de Poisson", "ν", "mech", decimals=2),
    Prop("brinell_hardness", "Dureza Brinell", "HB", "mech", unit="MPa", decimals=0),
    Prop("mohs_hardness", "Dureza Mohs", "Mohs", "mech", decimals=1),
    Prop("sound_speed", "Velocidad del sonido", "v son.", "mech", unit="m/s", decimals=0),
    Prop("refractive_index", "Índice de refracción", "n", "mech", decimals=6),
    # Nuclear
    Prop("radioactive", "Radiactivo", "Radiact.", "nuclear", Kind.BOOL),
    Prop("half_life", "Vida media (isótopo más estable)", "t½", "nuclear", Kind.TEXT),
    Prop("decay_mode", "Modo de decaimiento", "Decaim.", "nuclear", Kind.TEXT),
    Prop("stable_isotopes", "Isótopos estables", "Isót. est.", "nuclear", Kind.LIST),
    Prop("isotope_count", "Isótopos conocidos", "N.º isót.", "nuclear", decimals=0),
    # Historia
    Prop("discovery_year", "Año de descubrimiento", "Año", "history", Kind.TEXT),
    Prop("discoverers", "Descubierto por", "Descubridor", "history", Kind.TEXT),
    Prop("discovery_location", "Lugar de descubrimiento", "Lugar", "history", Kind.TEXT),
    Prop("name_origin", "Origen del nombre", "Origen", "history", Kind.TEXT),
    # Abundancia
    Prop("abundance_crust", "Abundancia en la corteza", "Corteza", "abund", unit="mg/kg"),
    Prop("abundance_sea", "Abundancia en el mar", "Mar", "abund", unit="mg/L"),
)

PROP_BY_KEY: dict[str, Prop] = {p.key: p for p in PROPERTIES}

# Categorías químicas: clave -> etiqueta. Los colores viven en la UI (temas).
CATEGORIES: dict[str, str] = {
    "alkali": "Metal alcalino",
    "alkaline_earth": "Metal alcalinotérreo",
    "transition": "Metal de transición",
    "post_transition": "Metal del bloque p",
    "lanthanide": "Lantánido",
    "actinide": "Actínido",
    "metalloid": "Metaloide",
    "nonmetal": "No metal",
    "halogen": "Halógeno",
    "noble_gas": "Gas noble",
    "unknown": "Propiedades desconocidas",
}

PHASES = ("Sólido", "Líquido", "Gas", "Desconocido")
