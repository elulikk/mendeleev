"""Pruebas del motor de radiactividad (`core/decay.py`). Correr con `python -m pytest tests`."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mendeleev_app.core import decay as dk  # noqa: E402

YEAR = dk.YEAR


def test_lambda_y_actividad():
    assert math.isclose(dk.decay_constant(10.0), math.log(2) / 10)
    assert dk.decay_constant(None) == 0
    # 1 g de Ra-226 ≈ 1 curie = 3,7 × 10¹⁰ Bq
    ra = dk.nuclide(88, 226)
    n = dk.atoms_from_grams(1.0, ra.mass)
    assert math.isclose(dk.activity(n, ra.half_life), 3.7e10, rel_tol=0.02)


def test_parse_y_busqueda():
    assert dk.parse("U-238").key == "92-238"
    assert dk.parse("238U").key == "92-238"
    assert dk.parse("carbono 14").key == "6-14"
    assert dk.parse("cosa") is None
    assert dk.search("U-23")[0].z == 92
    assert dk.default_isotope(92).a == 238
    assert dk.default_isotope(6).a == 14
    assert dk.default_isotope(19).a == 40
    assert dk.default_isotope(26) is not None   # hierro: el radiactivo más largo (Fe-60)


def test_cadenas_terminan_en_plomo():
    for start, end in (("92-238", "82-206"), ("92-235", "82-207"), ("90-232", "82-208")):
        ch = dk.build_chain(start)
        ends = {m.key for m in ch.ends()}
        assert end in ends, (start, ends)
        assert ch.members[0].key == start
        # orden topológico: cada arista va de un índice menor a uno mayor
        assert all(p < c for p, c, _m in ch.edges)
    ch = dk.build_chain("92-238")
    keys = {m.key for m in ch.members}
    assert {"88-226", "86-222", "84-210"} <= keys


def test_bateman_un_solo_padre():
    ch = dk.build_chain("6-14")
    b = dk.Bateman(ch, 1000.0)
    n = b.at(5730 * YEAR)
    assert math.isclose(n[0], 500, rel_tol=0.01)
    assert math.isclose(sum(n), 1000, rel_tol=1e-6)


def test_bateman_conserva_atomos_y_equilibrio_secular():
    ch = dk.build_chain("92-238")
    b = dk.Bateman(ch, 1e20)
    for t in (0, 1.0, 3600, 1e3 * YEAR, 1e6 * YEAR, 4.468e9 * YEAR, 3e10 * YEAR):
        n = b.at(t)
        assert math.isclose(sum(n), 1e20, rel_tol=1e-6), t
    n = b.at(4.468e9 * YEAR)
    assert math.isclose(n[0], 5e19, rel_tol=0.01)
    # equilibrio secular a 1 millón de años: A(Ra-226) ≈ A(U-238)
    n = b.at(1e7 * YEAR)
    u, ra = ch.index("92-238"), ch.index("88-226")
    a_u = n[u] * ch.members[u].lam
    a_ra = n[ra] * ch.members[ra].lam
    assert math.isclose(a_u, a_ra, rel_tol=0.02)


def test_ramas_bi212():
    ch = dk.build_chain("83-212")
    b = dk.Bateman(ch, 1.0)
    n = b.at(1e6)
    assert math.isclose(n[ch.index("82-208")], 1.0, rel_tol=1e-3)


def test_monte_carlo_sigue_a_bateman():
    ch = dk.build_chain("53-131")
    hist = dk.sample_histories(ch, 4000, seed=1)
    t = ch.root.half_life
    left = sum(1 for h in hist if dk.state_at(h, t) == 0) / 4000
    assert abs(left - 0.5) < 0.03


def test_datacion():
    assert math.isclose(dk.carbon14_age(0.5) / YEAR, 5730, rel_tol=1e-6)
    assert math.isclose(dk.carbon14_age(0.25) / YEAR, 11460, rel_tol=1e-6)
    t = 4.5e9 * YEAR
    assert math.isclose(dk.uranium_lead_age(dk.pb_per_u_at(t)), t, rel_tol=1e-9)


def test_blindaje():
    paper = dk.MATERIALS["papel"]
    lead = dk.MATERIALS["plomo"]
    alu = dk.MATERIALS["aluminio"]
    assert dk.transmission("alpha", paper, 0.01) < 0.01      # una hoja frena α
    assert dk.transmission("beta", paper, 0.01) > 0.8         # pero no β
    assert dk.transmission("beta", alu, 0.5) == 0.0           # 5 mm de aluminio frenan β
    assert dk.transmission("gamma", alu, 0.5) > 0.9           # pero no γ
    assert math.isclose(dk.transmission("gamma", lead, dk.half_value_layer(lead)), 0.5, rel_tol=1e-9)
    assert dk.transmission("alpha", dk.AIR, 10) < 0.01        # α no pasa 10 cm de aire
    assert math.isclose(dk.inverse_square(20, 10), 0.25)
    r = dk.shield("gamma", [("plomo", 1.0)], distance_cm=20)
    assert 0 < r["total"] < r["shield"] < 1


def test_dosis_equivalente():
    todo = {"alpha": 1.0, "beta": 1.0, "gamma": 1.0}
    adentro = dk.equivalent_dose_shares(todo, inside=True)
    assert adentro["alpha"] > 0.95                            # α ×20 y 5 MeV: domina adentro
    afuera = dk.equivalent_dose_shares(todo)
    assert afuera["alpha"] < 0.01                             # afuera no pasa la piel muerta
    assert math.isclose(sum(afuera.values()), 1.0)
    assert dk.equivalent_dose_shares({"alpha": 0.0, "beta": 0.0, "gamma": 0.0}) == \
        {"alpha": 0.0, "beta": 0.0, "gamma": 0.0}


def test_formatos():
    assert dk.format_duration(30) == "30 s"
    assert dk.format_duration(4.468e9 * YEAR) == "4,47 mil millones de años"
    assert dk.format_duration(5730 * YEAR) == "5,73 mil años"
    assert "10²³" in dk.format_sci(6.022e23)


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q"]))
