"""Motor del laboratorio: dada una mezcla y unas condiciones, dice qué pasa.

1. Busca la mezcla en el catálogo curado (`data/reactions.json`, generado por
   `tools/build_reactions.py`).
2. Si no está, estima con reglas simples (estados de oxidación, electronegatividad,
   serie de reactividad) y lo marca como «estimada».

Python puro, sin Qt: se puede probar sin abrir la app.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import chem
from . import repository as repo

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "reactions.json"

METALS = {"alkali", "alkaline_earth", "transition", "post_transition", "lanthanide", "actinide"}
# Metales más reactivos que el hidrógeno (desplazan H₂ de los ácidos), de más a menos.
ABOVE_H = ("Cs", "Rb", "K", "Na", "Li", "Ba", "Sr", "Ca", "Mg", "Al", "Mn", "Zn", "Cr", "Fe", "Cd", "Co", "Ni",
           "Sn", "Pb")
ANION = {"F": "Fluoruro", "Cl": "Cloruro", "Br": "Bromuro", "I": "Yoduro", "O": "Óxido", "S": "Sulfuro",
         "Se": "Seleniuro", "Te": "Telururo", "N": "Nitruro", "P": "Fosfuro", "As": "Arseniuro", "C": "Carburo",
         "Si": "Siliciuro", "B": "Boruro", "H": "Hidruro", "Sb": "Antimoniuro", "At": "Astaturo"}
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII"}
FLAME = "#e8742a"


# ------------------------------------------------------------------ datos
@lru_cache(maxsize=1)
def _data() -> dict:
    with DATA_FILE.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    payload["_by_key"] = {frozenset(r["reactivos"]): r for r in payload["reacciones"]}
    return payload


def species() -> dict[str, str]:
    return _data()["species"]


@lru_cache(maxsize=1)
def weights() -> dict[str, float]:
    return {e["symbol"]: e["atomic_weight"] for e in repo.load() if e.get("atomic_weight")}


@dataclass(frozen=True, slots=True)
class Reagent:
    id: str            # símbolo ("Na") o fórmula del compuesto ("H2O")
    name: str
    formula: str       # cómo entra en la ecuación ("Cl2", "H2O")
    is_element: bool
    color: str | None  # compuestos: color propio; elementos: None (usa el de la categoría)
    state: str
    category: str | None = None
    z: int = 0
    note: str = ""


def reagent(rid: str) -> Reagent | None:
    comp = _data()["compuestos"].get(rid)
    if comp:
        return Reagent(rid, comp["nombre"], rid, False, comp["color"], comp["estado"], note=comp.get("nota", ""))
    e = repo.by_symbol(rid)
    if e is None or e["symbol"] != rid:
        return None
    return Reagent(rid, e["name"], species().get(rid, rid), True, None, e.get("phase") or "", e.get("category"), e["z"])


def compounds() -> list[Reagent]:
    return [reagent(k) for k in _data()["compuestos"]]


def catalog() -> list[dict]:
    return list(_data()["reacciones"])


def ideas_for(ids: list[str], limit: int = 6) -> list[list[str]]:
    """Mezclas del catálogo que usan alguno de estos reactivos (para «Ideas para probar»)."""
    have = set(ids)
    scored = []
    for r in _data()["reacciones"]:
        if not r["reacciona"]:
            continue
        rs = set(r["reactivos"])
        common = len(rs & have)
        if common and rs != have:
            scored.append((-common, len(rs - have), r["reactivos"]))
    scored.sort()
    out: list[list[str]] = []
    for *_k, rs in scored:
        if rs not in out:
            out.append(rs)
    return out[:limit]


# ------------------------------------------------------------- resultado
@dataclass(slots=True)
class Conditions:
    temp_c: float = 25.0
    pressure_atm: float = 1.0
    catalyst: bool = False
    spark: bool = False


@dataclass(slots=True)
class Outcome:
    reacts: bool
    title: str                      # producto principal o «Sin reacción»
    formula: str = ""
    kind: str = ""                  # tipo de reacción
    equation: str = ""              # lista para mostrar (subíndices, →)
    dh: float | None = None         # kJ por la ecuación tal como está escrita
    anim: str = "nada"
    color: str = "#9a958e"          # color del efecto (llama, humo…)
    final: str | None = None        # color del contenido al terminar
    state25: str = ""
    melt: float | None = None
    boil: float | None = None
    uses: str = ""
    danger: int = 0
    warning: str = ""
    note: str = ""
    simple: str = ""                # explicación simple propia de la reacción (si no, plantilla del tipo)
    estimated: bool = False
    missing: str = ""               # condición que falta (si no arranca)
    amounts: list[str] = field(default_factory=list)
    limiting: str = ""
    heat_kj: float | None = None
    ideas: list[list[str]] = field(default_factory=list)
    left: list[list] = field(default_factory=list)
    right: list[list] = field(default_factory=list)

    def state_at(self, t_c: float) -> str:
        """Estado del producto a la temperatura elegida (si se conocen sus puntos)."""
        if self.melt is None:
            return ""
        if self.boil is not None and self.melt == self.boil:   # sublima (CO₂)
            return "Gas" if t_c > self.boil else "Sólido"
        if t_c < self.melt:
            return "Sólido"
        if self.boil is None or t_c < self.boil:
            return "Líquido"
        return "Gas"


def react(mix: list[tuple[str, float]], cond: Conditions | None = None) -> Outcome:
    """`mix`: [(id del reactivo, cantidad en mol de la especie tal como entra en la ecuación)]."""
    cond = cond or Conditions()
    ids = list(dict.fromkeys(rid for rid, _q in mix))
    if not ids:
        return Outcome(False, "Recipiente vacío", note="Sumá reactivos desde el estante, la tabla o Ctrl+K.")
    entry = _data()["_by_key"].get(frozenset(ids))
    if entry is not None:
        out = _from_catalog(entry, cond)
    else:
        out = _estimate(ids, cond)
    if out.reacts and not out.missing and out.left:
        _stoichiometry(out, dict(mix))
    if not out.reacts:
        out.ideas = ideas_for(ids)
    for rid in ids:
        r = reagent(rid)
        if r and r.is_element and r.z:
            e = repo.by_z(r.z)
            if e.get("radioactive") and "adiactivo" not in out.warning:
                out.warning = (out.warning + " " if out.warning else "") + \
                    f"{_the(r.name, True)} es radiactivo: se manipula solo con blindaje y permisos."
                out.danger = max(out.danger, 3)
    return out


def _from_catalog(r: dict, cond: Conditions) -> Outcome:
    out = Outcome(
        reacts=r["reacciona"], title=r["producto"], formula=r.get("formula", ""), kind=r["tipo"],
        equation=r.get("texto", ""), dh=r.get("dh"), anim=r["anim"], color=r["color"], final=r.get("final"),
        state25=r.get("estado", ""), melt=r.get("fus"), boil=r.get("eb"), uses=r.get("usos", ""),
        danger=r.get("peligro", 0), warning=r.get("aviso", ""), note=r.get("nota", ""),
        simple=r.get("simple", ""), left=r.get("izq", []), right=r.get("der", []),
    )
    if not out.reacts:
        out.title = "No reacciona"
        return out
    missing = []
    t_min, cat, p_min = r.get("t_min"), r.get("catalizador"), r.get("p_min")
    if t_min is not None and cond.temp_c < t_min and not (r.get("chispa") and cond.spark):
        extra = " o encendé con una chispa" if r.get("chispa") else ""
        missing.append(f"hace falta calor: subí la temperatura a {_n(t_min)} °C o más{extra}")
    if cat and not cond.catalyst:
        missing.append(f"necesita un catalizador ({cat})")
    if p_min is not None and cond.pressure_atm < p_min:
        missing.append(f"a esta presión casi no se forma: subila a {_n(p_min)} atm o más")
    if missing:
        out.missing = "Todavía no pasa nada. " + " ".join(m[0].upper() + m[1:] + "." for m in missing)
    return out


# ------------------------------------------------------------- estimación
def _states(e: dict) -> list[int]:
    out = []
    for s in e.get("oxidation_states") or []:
        try:
            out.append(int(str(s).replace("+", "")))
        except ValueError:
            pass
    return out


def _estimate(ids: list[str], cond: Conditions) -> Outcome:
    rs = [reagent(i) for i in ids]
    if any(r is None for r in rs):
        return Outcome(False, "Reactivo desconocido")
    if len(rs) == 1:
        r = rs[0]
        return Outcome(False, "Nada que mezclar", note=f"{_the(r.name, True) if r.is_element else r.name} "
                       "solo no reacciona consigo mismo. Sumá otro reactivo.")
    els = [r for r in rs if r.is_element]
    comps = [r for r in rs if not r.is_element]
    if len(rs) == 2 and len(els) == 1 and comps[0].id in ("H2O", "HCl"):
        return _metal_with(els[0], comps[0].id, cond)
    if len(rs) > 2 or comps:
        return Outcome(False, "Fuera del catálogo",
                       note="El laboratorio estima mezclas de dos elementos (o un metal con agua o ácido). "
                            "Esta combinación todavía no está en el catálogo.")
    a, b = (repo.by_z(r.z) for r in els)
    return _binary(a, b, cond)


def _binary(a: dict, b: dict, cond: Conditions) -> Outcome:
    noble = [e for e in (a, b) if e.get("category") == "noble_gas"]
    if noble:
        return Outcome(False, "No reacciona", estimated=True, anim="nada",
                       note=f"{_the(noble[0]['name'], True)} es un gas noble: tiene la última capa de electrones llena "
                            "y casi no forma compuestos.")
    sa, sb = _states(a), _states(b)
    if not sa or not sb:
        unknown = a if not sa else b
        return Outcome(False, "No se sabe", estimated=True,
                       note=f"{_of(unknown['name'], True)} casi no hay química conocida: los átomos que se "
                            "fabricaron duran fracciones de segundo.")
    ma, mb = a.get("category") in METALS, b.get("category") in METALS
    if ma and mb:
        melt = max((e.get("melting_point") or 0) for e in (a, b))
        title = f"Aleación de {a['name'].lower()} y {b['name'].lower()}"
        out = Outcome(True, title, kind="Mezcla de metales (aleación, cambio físico)", estimated=True,
                      anim="brillo", color="#e0884a", final="#a9a29a", state25="Sólido",
                      note="Dos metales no forman un compuesto: fundidos se mezclan y al enfriarse dan una aleación "
                           "(como el bronce, cobre + estaño).", danger=1)
        if cond.temp_c < melt:
            out.missing = (f"Todavía no pasa nada: los dos están sólidos. Para alearlos hay que fundirlos: "
                           f"{_n(melt)} °C o más.")
        return out
    # uno se queda con electrones (estado negativo) y el otro los cede (positivo)
    ena, enb = a.get("electronegativity") or 0, b.get("electronegativity") or 0
    if ma or (not mb and ena < enb):
        pos, neg = a, b
    else:
        pos, neg = b, a
    p_states = sorted(s for s in _states(pos) if s > 0)
    n_states = sorted(s for s in _states(neg) if s < 0)
    if not p_states or not n_states:
        return Outcome(False, "No reacciona", estimated=True,
                       note=f"Con sus estados de oxidación conocidos, {_the(pos['name'])} y "
                            f"{_the(neg['name'])} no forman un compuesto simple.")
    vp = p_states[-1] if neg["symbol"] in ("O", "F") and pos.get("category") in METALS else p_states[0]
    vn = -n_states[0]
    g = math.gcd(vp, vn)
    x, y = vn // g, vp // g          # Pos_x Neg_y
    formula = _formula(pos["symbol"], x, neg["symbol"], y)
    anion = ANION.get(neg["symbol"], f"Compuesto de {neg['name'].lower()}")
    roman = f" ({ROMAN.get(vp, vp)})" if len([s for s in _states(pos) if s > 0]) > 1 else ""
    title = f"{anion} de {pos['name'].lower()}{roman}"
    sp_pos, sp_neg = species().get(pos["symbol"], pos["symbol"]), species().get(neg["symbol"], neg["symbol"])
    eq, left, right = _balance(sp_pos, sp_neg, formula)
    ionic = pos.get("category") in METALS
    den = abs(ena - enb)
    violent = ionic and pos.get("category") in ("alkali", "alkaline_earth") and neg.get("category") == "halogen"
    out = Outcome(True, title, formula=formula, equation=eq, estimated=True, left=left, right=right,
                  kind="Síntesis (estimada)" + (" · compuesto iónico" if ionic else " · compuesto molecular"),
                  anim="llama" if violent else ("brillo" if ionic else "humo"),
                  color=FLAME if violent else ("#e0884a" if ionic else "#8a8580"),
                  final="#ece8e0" if ionic else None,
                  state25="Sólido (iónico)" if ionic else "Probablemente gas o líquido",
                  danger=3 if violent or "F" in (a["symbol"], b["symbol"]) else (2 if neg.get("category") == "halogen" else 1),
                  note=f"Estimado: {_the(pos['name'])} cede electrones (estado +{vp}) y "
                       f"{_the(neg['name'])} los toma (−{vn}). Diferencia de electronegatividad: "
                       f"{_n(den, 2)}{' → enlace iónico' if den >= 1.7 else ''}.")
    if not violent and cond.temp_c < 300 and not cond.spark:
        out.missing = "Todavía no pasa nada a esta temperatura: probá calentar a 300 °C o más, o con una chispa."
    return out


def _metal_with(el: Reagent, comp: str, cond: Conditions) -> Outcome:
    e = repo.by_z(el.z)
    sym = e["symbol"]
    pos = sorted(s for s in _states(e) if s > 0)
    if e.get("category") not in METALS or not pos:
        return Outcome(False, "No reacciona", estimated=True,
                       note=f"{_the(el.name, True)} no es un metal: con {'agua' if comp == 'H2O' else 'ácido'} "
                            "no desplaza hidrógeno.")
    n = pos[0]
    if comp == "H2O":
        active = e.get("category") in ("alkali", "alkaline_earth") and sym != "Be"
        if not active:
            return Outcome(False, "No reacciona", estimated=True,
                           note=f"{_the(el.name, True)} no reacciona con agua a temperatura común "
                                "(como mucho se oxida despacio si además hay aire).")
        prod = sym + ("OH" if n == 1 else f"(OH){n}")
        title = f"Hidróxido de {el.name.lower()}"
        eq, left, right = _displace(sym, n, "H2O", prod)
        return Outcome(True, title, formula=prod, equation=eq, left=left, right=right, estimated=True,
                       kind="Desplazamiento (estimado)", anim="burbujas", color="#d4e4ee", final="#d4e4ee",
                       state25="Solución", danger=2, warning="Libera hidrógeno, que es inflamable.",
                       note="Los metales de los grupos 1 y 2 empujan al hidrógeno fuera del agua.")
    if sym not in ABOVE_H:
        return Outcome(False, "No reacciona", estimated=True,
                       note=f"{_the(el.name, True)} es menos reactivo que el hidrógeno: el ácido clorhídrico "
                            "no lo ataca.")
    prod = sym + ("Cl" if n == 1 else f"Cl{n}")
    eq, left, right = _displace(sym, n, "HCl", prod)
    return Outcome(True, f"Cloruro de {el.name.lower()}", formula=prod, equation=eq, left=left, right=right,
                   estimated=True, kind="Desplazamiento (estimado)", anim="burbujas", color="#dfe8ec",
                   final="#cfe0e8", state25="Solución", danger=1, warning="Libera hidrógeno, que es inflamable.",
                   note=f"{_the(el.name, True)} está por encima del hidrógeno en la serie de reactividad.")


def _formula(a: str, x: int, b: str, y: int) -> str:
    return f"{a}{x if x > 1 else ''}{b}{y if y > 1 else ''}"


def _balance(sp_a: str, sp_b: str, product: str) -> tuple[str, list, list]:
    """aA + bB → cP con enteros chicos (A y B pueden ser moléculas: Cl2, P4)."""
    at = chem.atoms(product)
    ea, eb = next(iter(chem.atoms(sp_a))), next(iter(chem.atoms(sp_b)))
    na, nb = chem.atoms(sp_a)[ea], chem.atoms(sp_b)[eb]
    for c in range(1, 25):
        if (c * at[ea]) % na == 0 and (c * at[eb]) % nb == 0:
            a, b = c * at[ea] // na, c * at[eb] // nb
            g = math.gcd(math.gcd(a, b), c)
            a, b, c = a // g, b // g, c // g
            left, right = [[a, sp_a], [b, sp_b]], [[c, product]]
            return _eq_text(left, right), left, right
    return "", [], []


def _displace(sym: str, n: int, acid: str, product: str) -> tuple[str, list, list]:
    """M + n HX → MXn + n/2 H2 (o con agua: M + n H2O → M(OH)n + n/2 H2), en enteros."""
    left, right = [[2, sym], [2 * n, acid]], [[2, product], [n, "H2"]]
    g = math.gcd(2, n)
    left = [[k // g, f] for k, f in left]
    right = [[k // g, f] for k, f in right]
    return _eq_text(left, right), left, right


def _eq_text(left: list, right: list) -> str:
    def side(t):
        return " + ".join((f"{k} " if k != 1 else "") + chem.pretty(f) for k, f in t)

    return f"{side(left)} → {side(right)}"


# --------------------------------------------------------- estequiometría
def _stoichiometry(out: Outcome, qty: dict[str, float]) -> None:
    """Reactivo limitante, cuánto producto sale (mol y g) y cuánto calor se libera."""
    w = weights()
    rev = {v: k for k, v in species().items()}
    extents = []
    for coef, f in out.left:
        rid = rev.get(f, f)
        q = qty.get(rid)
        if q is None or q <= 0:
            return
        extents.append((q / coef, rid, coef, f))
    xi, lim, *_ = min(extents)
    names = {rid: (reagent(rid).name if reagent(rid) else rid) for _x, rid, _c, _f in extents}
    if len(extents) > 1:
        out.limiting = f"Reactivo limitante: {_the(names[lim]) if reagent(lim).is_element else names[lim].lower()}"
    for x, rid, coef, f in extents:
        left_over = qty[rid] - coef * xi
        if left_over > 1e-9:
            out.amounts.append(f"Sobra: {_n(left_over, 3)} mol de {chem.pretty(f)}")
    made = []
    for coef, f in out.right:
        mol = coef * xi
        mm = chem.molar_mass(f, w)
        grams = f" ({_n(mol * mm, 2)} g)" if mm else ""
        made.append(f"Se forma{'n' if round(mol, 3) != 1 else ''} {_n(mol, 3)} mol de {chem.pretty(f)}{grams}")
    out.amounts[:0] = made
    if out.dh is not None:
        out.heat_kj = out.dh * xi


FEMININE = {"plata"}


def _the(name: str, cap: bool = False) -> str:
    """«el cobre», «la plata» (en español casi todos los elementos son masculinos)."""
    art = "la" if name.lower() in FEMININE else "el"
    return f"{art.capitalize() if cap else art} {name.lower()}"


def _of(name: str, cap: bool = False) -> str:
    s = "de la" if name.lower() in FEMININE else "del"
    return f"{s.capitalize() if cap else s} {name.lower()}"


def _n(v: float, decimals: int = 0) -> str:
    return repo.format_number(round(v, decimals) if decimals else round(v), decimals if decimals else 0)
