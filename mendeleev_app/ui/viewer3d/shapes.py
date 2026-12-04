"""Formas de la muestra y sus etiquetas (español rioplatense)."""
from __future__ import annotations

from .materials import BEAKER, CUBE, FLASK, INGOT, JAR, ROCK, SPHERE

LABELS = {
    ROCK: "Roca", CUBE: "Cubo", SPHERE: "Esfera", INGOT: "Lingote",
    BEAKER: "Vaso", FLASK: "Matraz", JAR: "Frasco",
}
TIPS = {
    ROCK: "Un trozo tal como se lo encuentra",
    CUBE: "Un cubo pulido",
    SPHERE: "Una esfera",
    INGOT: "Un lingote fundido",
    BEAKER: "Un vaso de laboratorio",
    FLASK: "Un matraz con tapón",
    JAR: "Un frasco con tapa",
}


def label(shape: str, state: str) -> str:
    if shape == SPHERE and state == "liquid":
        return "Gota"
    if shape == BEAKER and state in ("solid", "unknown"):
        return "Vaso (granallas)"
    return LABELS[shape]
