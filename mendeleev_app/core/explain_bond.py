"""Lo que se cuenta al apretar «Reaccionar» en la escena 3D: primero en palabras de todos los días y,
para el desplegable «Ver la física», el tipo de enlace, los electrones y la ecuación. Sin Qt."""
from __future__ import annotations

from . import bond as B
from . import chem
from . import repository as repo


def _the(e: dict) -> str:
    return f"{'la' if e['name'].lower() in ('plata',) else 'el'} {e['name'].lower()}"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


def _electrons(n: int) -> str:
    return "1 electrón" if n == 1 else f"{n} electrones"


def _story(mol: B.Molecule, atoms: list[dict]) -> str:
    formula = chem.pretty(mol.formula)
    if mol.ionic:
        giver, taker, n = mol.links[0]
        givers = len({a for a, _b, _n in mol.links})
        takers = len({b for _a, b, _n in mol.links})
        total = sum(k for _a, _b, k in mol.links)
        g, t = atoms[giver]["name"].lower(), atoms[taker]["name"].lower()
        who = f"El <b>{g}</b>" if givers == 1 else f"Los {givers} átomos de <b>{g}</b>"
        to = f"al <b>{t}</b>" if takers == 1 else f"a los {takers} átomos de <b>{t}</b>"
        verb = "le regaló" if givers == 1 and takers == 1 else ("repartió" if givers == 1 else "regalaron")
        return (f"{who} {verb} {_electrons(total)} {to}. Quedaron con cargas contrarias y se pegan como dos "
                f"imanes: eso es <b>{mol.name.lower()}</b> ({formula}).")
    names = list(dict.fromkeys(atoms[i]["name"].lower() for i in mol.indices))
    who = f"Dos átomos de <b>{names[0]}</b>" if len(names) == 1 else \
        f"El <b>{names[0]}</b> y el <b>{names[1]}</b>"
    return (f"{who} comparten electrones: como dos chicos que agarran la misma pelota y ninguno la suelta, "
            f"así que quedan juntos. Eso es <b>{mol.name.lower()}</b> ({formula}).")


def simple_text(plan: B.Plan, atoms: list[dict]) -> str:
    """`atoms`: los elementos de la escena, en orden."""
    loose = [atoms[i] for i in plan.loose]
    names = list(dict.fromkeys(_the(e) for e in loose))
    out = []
    if plan.molecules:
        done: set[str] = set()
        stories = []
        for mol in plan.molecules:
            if mol.formula not in done:
                done.add(mol.formula)
                times = sum(m.formula == mol.formula for m in plan.molecules)
                stories.append(_story(mol, atoms) + (f" Se armaron {times} iguales." if times > 1 else ""))
        out.append("<b>¡Se juntaron!</b> " + " ".join(stories))
        if loose:
            verb = "quedó afuera" if len(loose) == 1 else "quedaron afuera"
            out.append(f"{_join(names).capitalize()} {verb}.")
    else:
        out.append("<b>Chocaron y rebotaron:</b> estos átomos no se quieren juntar.")
        noble = list(dict.fromkeys(_the(e) for e in loose if e.get("category") == "noble_gas"))
        if noble:
            rest = ("es un gas noble: ya tiene su última capa completa y no necesita a nadie" if len(noble) == 1 else
                    "son gases nobles: ya tienen su última capa completa y no necesitan a nadie")
            out.append(f"{_join(noble).capitalize()} {rest}, como quien ya llenó el álbum.")
    if plan.hint:
        out.append(plan.hint)
    return " ".join(out)


def detail_lines(plan: B.Plan, atoms: list[dict]) -> list[str]:
    lines = []
    seen: set[str] = set()
    for mol in plan.molecules:
        if mol.formula in seen:
            continue
        seen.add(mol.formula)
        o = mol.outcome
        if mol.ionic:
            charges = _join(list(dict.fromkeys(
                f"{atoms[i]['symbol']} {'+' if q > 0 else '−'}{abs(q)}" for i, q in mol.charges)))
            kind = f"enlace iónico ({charges}). En la vida real no quedan parejitas sueltas: se apilan en un cristal"
        else:
            order = {1: "simple", 2: "doble", 3: "triple"}
            kinds = _join(list(dict.fromkeys(order.get(n, "múltiple") for _a, _b, n in mol.links)))
            kind = f"enlace covalente {kinds} (cada línea de enlace son 2 electrones compartidos)"
        line = f"<b>{chem.pretty(mol.formula)}</b>: {kind}."
        if o is not None and o.equation:
            line += f" Ecuación: {o.equation}."
        if o is not None and o.dh is not None:
            word = "libera" if o.dh < 0 else "absorbe"
            line += f" {word.capitalize()} {repo.format_number(abs(o.dh), 0)} kJ."
        if mol.estimated:
            line += " Estimado con las reglas del Laboratorio (no está en el catálogo)."
        lines.append(line)
    if plan.molecules:
        lines.append("La escena los junta sin pedir nada; en la vida real muchas de estas reacciones necesitan "
                     "calor, chispa o presión (probalas en el Laboratorio). Las formas y distancias son un esquema.")
    else:
        lines.append("Reaccionar es cambiar electrones de dueño o compartirlos, y solo pasa si así quedan todos "
                     "con menos energía.")
    return lines
