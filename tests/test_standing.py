import pytest

from mendeleev_app.core import repository as repo
from mendeleev_app.core import standing as st
from mendeleev_app.core.schema import PROPERTIES


def test_extremos_de_la_escala():
    for p in PROPERTIES:
        r = repo.numeric_range(p.key) if st.comparable(p.key) else None
        if r:
            assert st.position(p.key, r[0]) == pytest.approx(0 if r[0] != r[1] else 0.5)
            assert st.position(p.key, r[1]) == pytest.approx(1 if r[0] != r[1] else 0.5)
            assert st.rank(p.key, r[1])[0] == 1


def test_fluor_es_el_mas_electronegativo():
    f = repo.by_symbol("F")
    assert st.rank("electronegativity", f["electronegativity"])[0] == 1


def test_value_at_es_la_inversa_de_position():
    for key in ("density", "electronegativity", "melting_point", "isotope_count"):
        log = st.suggest_log(key)
        for t in (0, 0.25, 0.5, 0.9, 1):
            assert st.position(key, st.value_at(key, t, log)) == pytest.approx(t)
        assert (st.value_at(key, 0, log), st.value_at(key, 1, log)) == repo.numeric_range(key)


def test_sin_dato():
    assert st.position("density", None) is None
    assert st.rank("density", None) is None
    assert st.position("density", True) is None


def test_identificadores_no_se_comparan():
    assert not st.comparable("z") and not st.comparable("group") and not st.comparable("name")
    assert st.comparable("atomic_weight") and st.comparable("melting_point")


def test_diferencias():
    cu, ag = repo.by_symbol("Cu"), repo.by_symbol("Ag")
    assert not st.differs("group", (cu, ag))
    assert st.differs("period", (cu, ag))
    assert not st.differs("no_existe", (cu, ag))   # todos sin dato
