"""Pruebas del motor del experimento de Rutherford (core/rutherford.py)."""
import math

import pytest

from mendeleev_app.core import rutherford as ru

AU, E = 79, 7.7


def test_closest_approach_gold():
    # d = 1,44 · 2 · 79 / 7,7 ≈ 29,5 fm
    assert ru.closest_approach(AU, E) == pytest.approx(29.55, abs=0.05)


def test_head_on_bounces_back_and_far_goes_straight():
    assert ru.deflection_angle(0, AU, E) == pytest.approx(math.pi)
    assert ru.deflection_angle(1e6, AU, E) < 1e-4


def test_b_equal_half_d_gives_90_degrees():
    d = ru.closest_approach(AU, E)
    assert math.degrees(ru.deflection_angle(d / 2, AU, E)) == pytest.approx(90)
    assert ru.impact_parameter(math.pi / 2, AU, E) == pytest.approx(d / 2)


def test_cross_section_scales_as_inverse_sin4():
    r = ru.cross_section(math.radians(30), AU, E) / ru.cross_section(math.radians(150), AU, E)
    expected = (math.sin(math.radians(75)) / math.sin(math.radians(15))) ** 4
    assert r == pytest.approx(expected)


def test_numeric_trajectory_matches_formula():
    d = ru.closest_approach(AU, E)
    for b in (d * 0.3, d, d * 3):
        pts = ru.trajectory(b, AU, E, extent=40 * d, samples=400)
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        theta = math.atan2(y2 - y1, x2 - x1)
        assert theta == pytest.approx(ru.deflection_angle(b, AU, E), abs=0.03)
        rmin = min(math.hypot(x, y) for x, y in pts)
        assert rmin == pytest.approx(ru.min_distance(b, AU, E), rel=0.05)


def test_histogram_follows_theory():
    n = 40000
    shots = ru.shoot_many(n, ru.RUTHERFORD, AU, E, seed=1)
    beyond = sum(1 for s in shots if s.theta > math.pi / 2)
    expected = n * ru.fraction_beyond(math.pi / 2, ru.RUTHERFORD, AU, E)
    assert beyond == pytest.approx(expected, rel=0.35)
    edges = list(range(0, 181, 10))
    counts = ru.histogram(shots, edges)
    assert sum(counts) == n
    theory = ru.expected_counts(edges, n, ru.RUTHERFORD, AU, E)
    assert sum(theory) == pytest.approx(n, rel=1e-6)
    assert counts[0] == pytest.approx(theory[0], rel=0.02)


def test_thomson_almost_never_bounces():
    shots = ru.shoot_many(20000, ru.THOMSON, AU, E, seed=2)
    assert max(s.theta_deg for s in shots) < 10
    assert ru.fraction_beyond(math.pi / 2, ru.THOMSON, AU, E) < 1e-100


def test_thomson_trajectory_ends_deflected():
    pts = ru.thomson_trajectory(50, math.radians(5), 1, extent=1000, atom_radius=800)
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    assert math.degrees(math.atan2(y2 - y1, x2 - x1)) == pytest.approx(5, abs=0.01)


def test_tally_counts():
    t = ru.Tally()
    for s in ru.shoot_many(5000, ru.RUTHERFORD, AU, 5.0, seed=3):
        t.add(s)
    assert t.n == 5000 == sum(t.counts)
    assert t.over90 <= t.over10 <= t.n
    assert t.one_in(0) is None
    t.reset()
    assert t.n == 0 and sum(t.counts) == 0
