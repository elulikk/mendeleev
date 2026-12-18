import json
from pathlib import Path

from mendeleev_app.core import explain, lab

DATA = Path(__file__).resolve().parents[1] / "mendeleev_app" / "data" / "reactions.json"


def test_todas_las_reacciones_del_catalogo_tienen_explicacion_simple():
    for r in json.loads(DATA.read_text(encoding="utf-8"))["reacciones"]:
        mix = [(rid, 1.0) for rid in r["reactivos"]]
        out = lab.react(mix, lab.Conditions(temp_c=3000, pressure_atm=300, catalyst=True, spark=True))
        s = explain.explain(r["reactivos"], out)
        assert s.what.endswith(".") and s.why, r["id"]
        if out.reacts:
            assert s.why != "Lo que pusiste se reacomoda y forma algo distinto.", r["tipo"]


def test_frase_de_todos_los_dias():
    out = lab.react([("Na", 2), ("Cl", 1)])
    s = explain.explain(["Na", "Cl"], out)
    assert s.what == "Mezclaste el sodio con el cloro y te dio cloruro de sodio."
    assert "imanes" in s.why and "calor" in s.energy
    assert "Lego" in explain.analogy("Síntesis")


def test_nombres_amigables():
    assert explain.friendly("CH3COOH") == "el vinagre"
    assert explain.friendly("Ag") == "la plata"


def test_falta_condicion_y_sin_reaccion():
    out = lab.react([("H", 2), ("O", 1)], lab.Conditions(temp_c=25))
    assert "todavía no arrancó" in explain.explain(["H", "O"], out).what
    out = lab.react([("He", 1), ("Ne", 1)])
    assert "no pasó nada" in explain.explain(["He", "Ne"], out).what


def test_las_sintesis_tienen_su_propia_explicacion():
    sintesis = [r for r in json.loads(DATA.read_text(encoding="utf-8"))["reacciones"]
                if r["tipo"].startswith("Síntesis")]
    assert len(sintesis) >= 15
    for r in sintesis:
        assert r.get("simple"), r["id"]
    out = lab.react([("Fe", 1), ("S", 1)], lab.Conditions(temp_c=600))
    assert "ensalada" in explain.explain(["Fe", "S"], out).why


def test_los_desplazamientos_tienen_su_propia_explicacion():
    desplaz = [r for r in json.loads(DATA.read_text(encoding="utf-8"))["reacciones"]
               if r["tipo"].startswith("Desplazamiento")]
    assert len(desplaz) >= 15
    for r in desplaz:
        assert r.get("simple"), r["id"]
    zn = next(r for r in desplaz if r["ecuacion"].startswith("Zn + 2 HCl"))
    out = lab.react([(rid, 1.0) for rid in zn["reactivos"]])
    assert "silla" in explain.explain(zn["reactivos"], out).why
