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
