import re

import pytest

from mendeleev_app.core import decay as dk
from mendeleev_app.core import explain_radio as er

FORMULA = re.compile(r"[=λ½]|\bln |\bsen\W")


def _all():
    u = dk.nuclide("92-238")
    return [er.decay(u), er.chain(dk.build_chain(u)), er.shield(), er.dating(), er.rutherford()]


def test_lo_simple_no_tiene_formulas_y_la_fisica_si():
    for t in _all():
        assert not FORMULA.search(re.sub(r"<[^>]+>", "", t.simple)), t.simple
        assert FORMULA.search(t.science) or "Z − 2" in t.science
        assert t.simple.endswith(".") and t.science.endswith(".") and t.teaser


def test_decaimiento_habla_del_isotopo_elegido():
    s = er.decay(dk.nuclide("92-238")).simple
    assert "pochoclos" in s and "el uranio-238" in s and "la Tierra" in s
    assert "parpadeo" in er.decay(dk.nuclide("84-214")).simple
    assert "(¡" not in er.decay(dk.nuclide("86-222")).simple


def test_cadena_cuenta_los_escalones():
    def simple(key):
        return er.chain(dk.build_chain(dk.nuclide(key))).simple

    assert "13 átomos distintos" in simple("92-238") and "el plomo-206" in simple("92-238")
    assert "un solo escalón" in simple("6-14") and "el nitrógeno-14" in simple("6-14")
    assert "no se sabe bien" in simple("118-294")


@pytest.mark.parametrize("fn", [er.decay, lambda n: er.chain(dk.build_chain(n))])
def test_todos_los_isotopos_tienen_texto(fn):
    for n in dk.all_nuclides():
        if n.radioactive:
            t = fn(n)
            assert "None" not in t.simple + t.science and "—" not in t.simple, n.key


@pytest.mark.parametrize("model,z,energy,clave", [
    ("rutherford", 79, 7.7, "8.000"),
    ("rutherford", 13, 30.0, "chocar"),
    ("thomson", 79, 7.7, "budín"),
])
def test_nota_de_rutherford_sin_unidades_en_lo_simple(model, z, energy, clave):
    simple, science = er.rutherford_note(model, z, energy, 2.3 * z, "oro")
    assert clave in simple and simple.endswith(".")
    assert not re.search(r"\bfm\b|MeV|°", simple)
    assert "MeV" in science

