"""Explicaciones simples del laboratorio: qué pasó, con una analogía y lo que se ve (Python puro).

La meta es que lo entienda un chico de 10 años. Las ecuaciones y los números quedan en la ficha, pero en el
desplegable «Ver la química»; esto es la capa de arriba.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import lab

# Cómo se nombran los compuestos del estante en una charla («el vinagre», no «Vinagre (ácido acético)»).
FRIENDLY = {
    "H2O": "el agua", "HCl": "el ácido clorhídrico", "NaOH": "la soda cáustica", "NaHCO3": "el bicarbonato",
    "CH3COOH": "el vinagre", "H2O2": "el agua oxigenada", "CaCO3": "la tiza", "AgNO3": "el nitrato de plata",
    "CuSO4": "el sulfato de cobre", "NaCl": "la sal", "CO2": "el dióxido de carbono", "CH4": "el gas natural",
    "C3H8": "el gas de garrafa", "C2H5OH": "el alcohol",
}

# Plantillas por tipo de reacción: la primera palabra clave que aparezca en `Outcome.kind` gana.
ANALOGIES: tuple[tuple[str, str], ...] = (
    ("disolución", "No es una reacción: la sal se desarma en pedacitos tan chiquitos que no los ves, como el "
                   "azúcar en el té. Si dejás que el agua se evapore, la sal vuelve a aparecer."),
    ("combustión", "Se quema: se junta con el oxígeno del aire muy rápido y suelta de golpe la energía que tenía "
                   "guardada, en forma de luz y calor, como la leña en una fogata."),
    ("oxidación lenta", "Es como una fogata en cámara lenta: el metal se junta con el oxígeno de a poquito, durante "
                        "días o años. Así se oxida un clavo que quedó afuera."),
    ("oxidación", "El metal se junta con el oxígeno y se cubre de algo nuevo, como una manzana cortada que se "
                  "pone marrón si la dejás al aire."),
    ("desplazamiento simple", "Es como el juego de la silla: el metal más fuerte le saca el lugar al más débil, "
                              "que queda afuera, solo, y lo ves aparecer."),
    ("desplazamiento", "El metal empuja al hidrógeno y se queda con su lugar, como alguien más fuerte que te saca "
                       "de la hamaca. El hidrógeno sale disparado en burbujitas."),
    ("precipitación", "Mezclás dos líquidos transparentes y dos de sus pedacitos se encuentran, se agarran fuerte y "
                      "forman un polvito que ya no entra en el agua: cae al fondo, como la arena en un vaso."),
    ("neutralización", "Un ácido y una base se anulan entre ellos, como el agua apaga el fuego. Lo que queda ya no "
                       "es ni ácido ni base: es una sal disuelta en agua."),
    ("ácido-base", "El ácido se encuentra con algo que lo anula, y en el medio se arma un gas que sale en "
                   "burbujas. Es lo mismo que hace subir una torta o el volcán de la feria de ciencias."),
    ("descomposición (catalizada)", "Una sustancia se desarma sola en otras más simples, como una torre de bloques "
                                    "que se cae. El catalizador es un empujoncito: hace que pase rápido y no se "
                                    "gasta."),
    ("descomposición", "Con calor, una sustancia se desarma en otras más simples, como una torre de bloques que "
                       "se cae cuando sacudís la mesa."),
    ("síntesis", "Se juntan y forman algo nuevo, como piezas de Lego que encajan. Lo nuevo puede no parecerse en "
                 "nada a lo que pusiste."),
    ("redox", "Uno le pasa al otro electrones (pedacitos chiquitos de los átomos), como cuando le pasás la pelota "
              "a un amigo: uno la pierde y el otro la gana, y los dos cambian."),
)

NO_REACTION = ("No se llevan: cada uno está cómodo como está y no le conviene cambiar, como dos chicos que no "
               "quieren intercambiar figuritas.")
NOT_YET = ("Las reacciones necesitan un empujón para arrancar, como un fósforo: hasta que no lo raspás, no se "
           "prende aunque tenga todo para hacerlo.")
ALONE = "Para que pase algo hacen falta por lo menos dos cosas que se mezclen."

SEE = {
    "llama": "Ves una llama fuerte y sale mucho calor.",
    "explosion": "Hace ¡pum!: todo pasa de golpe, con un estallido.",
    "chispas": "Saltan chispas, como en una bengala.",
    "brillo": "Se pone al rojo y brilla.",
    "burbujas": "Salen burbujitas de gas.",
    "espuma": "Hace espuma que sube y hasta puede rebalsar.",
    "precipitado": "El líquido se enturbia y se junta un polvito en el fondo.",
    "color": "Cambia de color.",
    "humo": "Sale humo o vapor.",
    "lento": "En el momento casi no ves nada: tarda días o años.",
    "disolucion": "El sólido se va deshaciendo hasta que no lo ves más.",
}


@dataclass(slots=True)
class Simple:
    what: str                    # «Mezclaste el sodio con el cloro y te dio cloruro de sodio.»
    why: str                     # la analogía
    see: str = ""                # lo que se ve
    energy: str = ""             # calor, en palabras


def friendly(rid: str) -> str:
    """Nombre de todos los días con artículo: «el sodio», «la plata», «el vinagre»."""
    if rid in FRIENDLY:
        return FRIENDLY[rid]
    r = lab.reagent(rid)
    if r is None:
        return rid
    name = r.name.split(" (")[0]
    return lab._the(name) if r.is_element else name[:1].lower() + name[1:]


def join(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " con " + names[-1]


def analogy(kind: str) -> str:
    k = kind.lower()
    for key, text in ANALOGIES:
        if key in k:
            return text
    return "Lo que pusiste se reacomoda y forma algo distinto."


def explain(ids: list[str], out: lab.Outcome) -> Simple:
    names = [friendly(i) for i in dict.fromkeys(ids)]
    mixed = f"Mezclaste {join(names)}"
    if len(names) < 2 and not out.reacts:
        return Simple(f"Pusiste solo {names[0]}." if names else "El recipiente está vacío.", ALONE)
    if not out.reacts:
        return Simple(f"{mixed} y no pasó nada.", NO_REACTION)
    if out.missing:
        return Simple(f"{mixed}, pero todavía no arrancó.", NOT_YET)
    product = re.sub(r" \([IV]+\)", "", out.title)          # «(III)» es para químicos
    product = product[:1].lower() + product[1:]
    what = f"{mixed} y te dio {product}."
    if "disolución" in out.kind.lower():
        what = f"{mixed}: {product}."
    energy = ""
    if out.dh is not None:
        energy = ("Suelta calor: el recipiente se calienta." if out.dh < 0
                  else "Chupa calor: el recipiente se enfría, o hay que darle calor para que siga.")
    return Simple(what, out.simple or analogy(out.kind), SEE.get(out.anim, ""), energy)
