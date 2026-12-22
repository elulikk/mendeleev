import json
import math
from pathlib import Path

from mendeleev_app.core import atom as A

ELEMENTS = json.loads((Path(__file__).parents[1] / "mendeleev_app/data/elements.json").read_text(encoding="utf-8"))["elements"]
BY_Z = {e["z"]: e for e in ELEMENTS}


def test_isotope_tipico():
    assert A.isotope(BY_Z[92]).a == 238 and A.isotope(BY_Z[92]).n == 146
    assert A.isotope(BY_Z[6]).a == 12
    assert A.isotope(BY_Z[1]).n == 0


def test_capas_suman_z_para_todos():
    for e in ELEMENTS:
        sh = A.shells(e)
        assert sum(sh) == e["z"], e["symbol"]
        assert all(c >= 0 for c in sh)
    assert A.shells(BY_Z[11]) == [2, 8, 1]
    assert A.shells(BY_Z[92]) == [2, 8, 18, 32, 21, 9, 2]


def test_nucleo_cuenta_y_tamano():
    for z in (1, 2, 8, 26, 92):
        iso = A.isotope(BY_Z[z])
        pts = A.pack_nucleus(iso.z, iso.n)
        assert len(pts) == iso.a
        assert sum(1 for p in pts if p[3]) == iso.z
        R = A.nucleus_radius(iso.a)
        assert all(math.sqrt(x * x + y * y + w * w) <= R + 1e-9 for x, y, w, _ in pts)


def test_orbitas_afuera_del_nucleo_y_hasta_1():
    for e in ELEMENTS:
        iso = A.isotope(e)
        r = A.shell_radii(len(A.shells(e)), A.nucleus_radius(iso.a))
        assert r == sorted(r)
        assert r[0] > A.nucleus_radius(iso.a)
        assert r[-1] <= 1.0 + 1e-9


def test_subcapas_y_hund():
    assert A.subshells(BY_Z[8]) == [(1, 0, 2), (2, 0, 2), (2, 1, 4)]
    for e in ELEMENTS:
        assert sum(k for *_, k in A.subshells(e)) == e["z"], e["symbol"]
    assert A.orbital_fill(1, 4) == [2, 1, 1]
    assert A.orbital_fill(2, 6) == [2, 1, 1, 1, 1]
    assert A.orbital_fill(0, 1) == [1]
    assert sum(A.orbital_fill(3, 14)) == 14


def test_nubes_formas_y_tamano():
    e = BY_Z[26]
    radii = A.shell_radii(len(A.shells(e)), 0.2)
    pts = A.cloud(e, radii)
    assert 0 < len(pts) <= A.CLOUD_BUDGET * 1.1
    assert {q[3] for q in pts} == {0, 1, 2}
    assert any(q[5] for q in pts) and not all(q[5] for q in pts)   # hay capas de adentro y de afuera
    assert A.cloud(e, radii) is pts          # memoizado y determinista
    # el oxígeno tiene nube p y el uranio no se sale de la pantalla
    o = BY_Z[8]
    px = [q for q in A.cloud(o, A.shell_radii(2, 0.1)) if q[3] == 1]
    assert px
    big = max(A.cloud(BY_Z[92], A.shell_radii(7, 0.3)), key=lambda q: q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
    assert math.sqrt(big[0] ** 2 + big[1] ** 2 + big[2] ** 2) < 3.0


def test_isotopo_elegido():
    iso = A.isotope(BY_Z[6], 14)
    assert (iso.z, iso.n, iso.a) == (6, 8, 14)
    assert len(A.pack_nucleus(iso.z, iso.n)) == 14


def test_opciones_de_isotopos():
    c = [n.a for n in A.isotope_options(6, 12)]
    assert c == [12, 13, 14]                       # sin los «estables» artificiales sin dato (C-21)
    u = [n.a for n in A.isotope_options(92, 238)]
    assert {234, 235, 238} <= set(u) and len(u) <= 12 and u == sorted(u)
    for z in range(1, 119):                        # todos tienen al menos uno y el típico entra si existe
        typ = A.isotope(BY_Z[z]).a
        opts = A.isotope_options(z, typ)
        assert opts, z
        assert all(n.z == z for n in opts)
    assert A.isotope_tag(next(n for n in A.isotope_options(6) if n.a == 12)).startswith("estable · 98,94")
    assert "vida media" in A.isotope_tag(next(n for n in A.isotope_options(6) if n.a == 14))


def test_escena_tamano_y_lugares():
    assert A.scene_size(BY_Z[55]) > A.scene_size(BY_Z[1])          # el cesio, más grande que el hidrógeno
    assert all(0.5 <= A.scene_size(e) <= 1.4 for e in ELEMENTS)
    for n in range(1, A.SCENE_MAX + 1):
        sizes = [A.scene_size(BY_Z[z]) for z in (1, 55, 92, 8)[:n]]
        xs = A.scene_layout(sizes)
        assert len(xs) == n and xs == sorted(xs)
        assert abs(xs[0] - sizes[0] + xs[-1] + sizes[-1]) < 1e-9      # centrada
        for i in range(n - 1):
            assert xs[i + 1] - xs[i] >= sizes[i] + sizes[i + 1]          # no se pisan
        hw, hh = A.scene_extent(sizes)
        assert hw >= xs[-1] + sizes[-1] - 1e-9 and hh == max(sizes)
    assert A.scene_layout([]) == []


def test_vibracion_con_la_temperatura():
    assert A.agitation(0, "solid", 23) == (0.0, 0.0, 0.0)          # cero absoluto: quietos
    frio, calor = A.agitation(100, "solid", 23), A.agitation(1000, "solid", 23)
    assert all(c > f for f, c in zip(frio, calor))
    assert A.agitation(300, "gas", 23)[0] > A.agitation(300, "solid", 23)[0]
    assert A.agitation(300, "gas", 238)[2] < A.agitation(300, "gas", 1)[2]     # los pesados, más lentos
    for state in ("solid", "liquid", "gas"):
        ax, ay, _ = A.agitation(1e9, state, 1)
        assert ax <= A.AGITATION_X and ay <= A.AGITATION_Y
        for i in range(200):
            x, y = A.jitter(i * 0.037, ax, ay, i % 4)
            assert abs(x) <= ax + 1e-9 and abs(y) <= ay + 1e-9
    assert 2 * A.AGITATION_X < 0.45                                # dos vecinos nunca se tocan
