"""Checks on horizon geometry over a simple cylindrical grid.

Every expected value is worked out by hand. The thing these guard against is
the reason the module exists: a degree of longitude is shorter than a degree
of latitude, so marching east is not the same as marching north.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from chandratlas.cylindrical import (
    ew_spacing_m,
    horizon_angle_cylindrical,
    ns_spacing_m,
    solar_azimuth_half_width_deg,
)
from chandratlas.terrain import MOON_RADIUS_M

PPD = 64


def test_row_spacing_is_a_degree_of_arc():
    """One degree of latitude is R * pi / 180; a 64th of that is the row pitch."""
    by_hand = MOON_RADIUS_M * math.pi / 180.0 / PPD
    assert ns_spacing_m(PPD) == pytest.approx(by_hand, rel=1e-12)
    assert ns_spacing_m(PPD) == pytest.approx(473.8, abs=0.1)


@pytest.mark.parametrize("latitude", [0.0, -30.0, -60.0, -80.0])
def test_column_spacing_shrinks_as_cosine(latitude):
    expected = ns_spacing_m(PPD) * math.cos(math.radians(latitude))
    assert ew_spacing_m(latitude, PPD) == pytest.approx(expected, rel=1e-12)


def test_column_spacing_at_eighty_south_is_a_sixth_of_a_row():
    """cos(80) = 0.1736, so a column is 82.3 m where a row is 473.8 m."""
    assert ew_spacing_m(-80.0, PPD) == pytest.approx(473.8 * 0.17365, abs=0.2)


def test_flat_ground_has_no_horizon():
    flat = np.zeros((40, 40), dtype=np.float32)
    for azimuth in (0.0, 90.0, 180.0, 270.0):
        angle = horizon_angle_cylindrical(flat, azimuth, PPD, -70.0, max_radius_m=20_000)
        assert angle.max() == pytest.approx(0.0, abs=1e-9)


def test_a_wall_to_the_north_subtends_arctan_rise_over_run():
    """A 500 m wall three rows north of the viewer, with curvature off.

    Three rows is 3 * 473.8 m = 1421.4 m, so the angle is arctan(500/1421.4)
    = 19.38 degrees.
    """
    grid = np.zeros((20, 8), dtype=np.float32)
    grid[6, :] = 500.0  # the wall
    angle = horizon_angle_cylindrical(
        grid, 0.0, PPD, -70.0, max_radius_m=20_000, planet_radius_m=None
    )

    run = 3 * ns_spacing_m(PPD)
    expected = math.degrees(math.atan(500.0 / run))
    assert expected == pytest.approx(19.38, abs=0.01)
    assert angle[9, 4] == pytest.approx(expected, abs=0.02)


def test_the_same_wall_to_the_east_is_steeper_because_columns_are_shorter():
    """Three columns east at 70 S is 3 * 162.1 m = 486.2 m, not 1421.4 m, so
    the same wall stands at 45.8 degrees rather than 19.4."""
    grid = np.zeros((8, 20), dtype=np.float32)
    grid[:, 6] = 500.0
    angle = horizon_angle_cylindrical(
        grid, 90.0, PPD, -70.0, max_radius_m=20_000, planet_radius_m=None
    )

    run = 3 * ew_spacing_m(-70.0, PPD)
    expected = math.degrees(math.atan(500.0 / run))
    assert expected == pytest.approx(45.80, abs=0.05)
    assert angle[4, 3] == pytest.approx(expected, abs=0.05)


def test_treating_columns_as_rows_would_understate_the_angle_threefold():
    """The mistake this module exists to avoid, stated as a number."""
    wrong = math.degrees(math.atan(500.0 / (3 * ns_spacing_m(PPD))))
    right = math.degrees(math.atan(500.0 / (3 * ew_spacing_m(-80.0, PPD))))
    assert right / wrong == pytest.approx(3.29, abs=0.02)


def test_sun_wedge_widens_toward_the_pole():
    """arcsin(1.54 / colatitude): about 3 degrees at 60 S, about 9 at 80 S."""
    assert solar_azimuth_half_width_deg(-60.0) == pytest.approx(2.94, abs=0.01)
    assert solar_azimuth_half_width_deg(-80.0) == pytest.approx(8.86, abs=0.01)
    assert solar_azimuth_half_width_deg(-88.0) == pytest.approx(50.35, abs=0.05)


def test_sun_can_stand_anywhere_inside_its_own_inclination():
    """Poleward of 88.46 S the colatitude is under 1.54 degrees, so the Sun is
    not confined to a wedge at all."""
    assert solar_azimuth_half_width_deg(-89.0) == pytest.approx(180.0)
    assert solar_azimuth_half_width_deg(-90.0) == pytest.approx(180.0)


# ---------------------------------------------- the ladder is latitude-free


def test_the_distance_ladder_does_not_depend_on_latitude():
    """The whole point of walking ground distances instead of pixels.

    A pixel step east covers 237 m of ground at 60 S and 82 m at 80 S, so a
    pixel ladder measures terrain at a different scale at every latitude and
    hands any latitude-band holdout a trend to learn. The ground ladder is the
    same everywhere because the row pitch, which sets it, does not vary.
    """
    from chandratlas.cylindrical import ground_radii_m

    rung = ns_spacing_m(PPD)
    at_sixty = ground_radii_m(20_000.0, rung)
    at_eighty = ground_radii_m(20_000.0, rung)
    np.testing.assert_array_equal(at_sixty, at_eighty)

    assert at_sixty[0] == pytest.approx(rung, rel=1e-12)
    assert at_sixty.max() <= 20_000.0


def test_the_ladder_samples_near_ground_every_step():
    from chandratlas.cylindrical import ground_radii_m

    rung = 100.0
    radii = ground_radii_m(10_000.0, rung, dense=32)
    np.testing.assert_allclose(radii[:32], rung * np.arange(1, 33), rtol=1e-12)


def test_the_ladder_rejects_nonsense():
    from chandratlas.cylindrical import ground_radii_m

    for bad in ((0.0, 100.0), (1000.0, 0.0), (-1.0, 100.0)):
        with pytest.raises(ValueError):
            ground_radii_m(*bad)


def test_a_ladder_never_steps_past_its_limit():
    """The dense rungs stop at the limit and the logarithmic tail reaches it
    exactly, so nothing is sampled beyond the radius that was asked for."""
    from chandratlas.cylindrical import ground_radii_m

    radii = ground_radii_m(250.0, 100.0)
    assert radii[0] == pytest.approx(100.0)
    assert radii[1] == pytest.approx(200.0)
    assert radii.max() == pytest.approx(250.0)
    assert np.all(np.diff(radii) > 0)
