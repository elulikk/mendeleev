from mendeleev_app.core import atom as A
from mendeleev_app.core import bond as B
from mendeleev_app.core import explain_bond as E
from mendeleev_app.core import repository as repo


def _els(symbols):
    return [repo.by_symbol(s) for s in symbols]


def test_agua_es_covalente_y_sal_es_ionica():
    water = B.plan(["H", "O", "H"]).molecules[0]
    assert water.formula == "H2O" and not water.ionic
    assert water.indices[0] == 1                       # el oxígeno al medio
    assert [n for _a, _b, n in water.links] == [1, 1]
    salt = B.plan(["Cl", "Na"]).molecules[0]
    assert salt.ionic and salt.links == ((1, 0, 1),)
    assert dict(salt.charges) == {1: 1, 0: -1}


def test_cargas_balanceadas():
    for symbols in (["Na", "Cl"], ["Li", "O", "Li"], ["Fe", "Cl", "Cl", "Cl"], ["Cu", "Cu", "S"], ["Mg", "O"]):
        mol = B.plan(symbols).molecules[0]
        assert sum(q for _i, q in mol.charges) == 0, symbols


def test_lo_que_no_reacciona_queda_suelto_y_lo_que_falta_se_dice():
    p = B.plan(["He", "Ne"])
    assert not p.molecules and p.loose == [0, 1] and "gases nobles" in E.simple_text(p, _els(["He", "Ne"]))
    p = B.plan(["H", "O"])
    assert not p.molecules and "falta sumar 1 de hidrógeno" in p.hint
    assert "entran" in B.plan(["Fe", "O"]).hint


def test_varias_moleculas_y_sobrantes():
    p = B.plan(["H", "H", "O", "O"])
    assert [m.formula for m in p.molecules] == ["H2O"] and p.loose == [3]
    assert [m.formula for m in B.plan(["H", "H", "H", "H"]).molecules] == ["H2", "H2"]


def test_los_atomos_de_una_molecula_no_se_encima_el_nucleo():
    for symbols in (["O", "H", "H"], ["N", "H", "H", "H"], ["C", "O", "O"], ["Al", "Br", "Br", "Br"],
                    ["Na", "Cl", "Na", "Cl"], ["He", "Na", "Cl"]):
        sizes = [A.scene_size(e) for e in _els(symbols)]
        pos, hw, hh = B.layout(B.plan(symbols), sizes)
        for i in range(len(pos)):
            assert abs(pos[i][0]) <= hw and abs(pos[i][1]) <= hh
            for j in range(i + 1, len(pos)):
                dist = ((pos[i][0] - pos[j][0]) ** 2 + (pos[i][1] - pos[j][1]) ** 2) ** 0.5
                assert dist > 0.6 * (sizes[i] + sizes[j]), (symbols, i, j)


def test_textos_para_todas_las_combinaciones_de_a_dos():
    symbols = ["H", "He", "C", "O", "Na", "Cl", "Fe", "Au", "U", "F", "Og"]
    for a in symbols:
        for b in symbols:
            p = B.plan([a, b])
            assert E.simple_text(p, _els([a, b])) and E.detail_lines(p, _els([a, b]))


def test_capas_que_entregan_electrones():
    assert B.strip_outer([2, 8, 14, 2], 3) == [0, 0, 1, 2]
    assert B.strip_outer([1], 1) == [1]
