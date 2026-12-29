"""Checks on the polar stereographic transformation.

Every expected value here is derivable by hand or is quoted from the PDS
projection catalogue, never read back out of this code.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from chandratlas.projection import (
    grid_edge_latitude,
    latitude_from_radius,
    lonlat_to_pixel,
    pixel_to_lonlat,
    radius_from_latitude_m,
)
from chandratlas.terrain import MOON_RADIUS_M, DemMetadata

N = 7600
SCALE = 80.0
CENTRE = N / 2.0 + 0.5  # 3800.5, the pole, at a pixel corner for an even grid


def south_grid(lines: int = N, scale: float = SCALE) -> DemMetadata:
    """A stand-in for the ldem_80s_80m label, with only the geometry filled in."""
    return DemMetadata(
        lines=lines,
        line_samples=lines,
        sample_bits=16,
        sample_type="LSB_INTEGER",
        scaling_factor=0.5,
        offset=MOON_RADIUS_M,
        map_resolution_px_per_deg=379.042,
        map_scale_m_per_px=scale,
        center_latitude=-90.0,
        center_longitude=0.0,
        image_filename="synthetic.img",
    )


# --------------------------------------------------------------- radii


def test_pole_is_at_zero_radius():
    assert radius_from_latitude_m(-90.0) == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize(
    "latitude, expected_m",
    [
        (-80.0, 2 * MOON_RADIUS_M * math.tan(math.radians(5.0))),
        (-85.0, 2 * MOON_RADIUS_M * math.tan(math.radians(2.5))),
        (-89.0, 2 * MOON_RADIUS_M * math.tan(math.radians(0.5))),
    ],
)
def test_radius_is_two_r_tan_half_colatitude(latitude, expected_m):
    assert radius_from_latitude_m(latitude) == pytest.approx(expected_m, rel=1e-12)


def test_eighty_south_sits_just_outside_the_grid_edge():
    """304,006 m against a half-width of 304,000 m: the label's -80 is approximate."""
    assert radius_from_latitude_m(-80.0) == pytest.approx(304_005.6, abs=0.1)
    assert grid_edge_latitude(south_grid()) == pytest.approx(-80.0002, abs=1e-4)


def test_corners_reach_further_than_the_edges_by_root_two():
    """A square grid's corner is sqrt(2) half-widths from the pole, so its
    latitude is 90 - 2 arctan(sqrt(2) tan(colatitude_edge / 2)). For an edge
    at 60 degrees that is 90 - 2 arctan(sqrt(2) tan 15) = 48.4929 degrees."""
    edge_radius = radius_from_latitude_m(60.0)
    corner = latitude_from_radius(edge_radius * math.sqrt(2.0), southern=False)

    by_hand = 90.0 - 2.0 * math.degrees(math.atan(math.sqrt(2.0) * math.tan(math.radians(15.0))))
    assert corner == pytest.approx(by_hand, rel=1e-12)
    assert corner == pytest.approx(48.4929, abs=1e-4)


def test_corner_latitude_is_close_to_the_pds_worked_example():
    """DSMAP_POLAR.CAT says a 60 degree map "will extend to latitude 48.48755
    degrees at the corners and to 59.996 degrees at the edges".

    Those two figures are not exactly consistent with each other: an edge at
    59.996 gives a corner at 48.4830, and a corner at 48.48755 implies an edge
    at 59.9979. Both are prose approximations for one particular grid, so this
    is a sanity check on the shape of the formula, to a hundredth of a degree
    — about 300 m on the ground — not an equality.
    """
    edge_radius = radius_from_latitude_m(60.0)
    corner = latitude_from_radius(edge_radius * math.sqrt(2.0), southern=False)
    assert corner == pytest.approx(48.48755, abs=0.01)


def test_radius_and_latitude_round_trip():
    latitudes = np.linspace(-89.9, -80.0, 25)
    recovered = latitude_from_radius(radius_from_latitude_m(latitudes))
    np.testing.assert_allclose(recovered, latitudes, atol=1e-10)


# ------------------------------------------------- the prose convention
#
# DSMAP_POLAR.CAT: "In the south, Longitude 0 extends straight up from the
# center, and Longitude 90 East extends to the right."


def test_pole_lands_on_the_grid_centre():
    meta = south_grid()
    for longitude in (0.0, 90.0, 180.0, 270.0):
        sample, line = lonlat_to_pixel(longitude, -90.0, meta)
        assert sample == pytest.approx(CENTRE)
        assert line == pytest.approx(CENTRE)


def test_zero_longitude_runs_straight_up():
    sample, line = lonlat_to_pixel(0.0, -85.0, south_grid())
    assert sample == pytest.approx(CENTRE)
    assert line < CENTRE  # smaller line index is higher in the image


def test_ninety_east_runs_to_the_right():
    sample, line = lonlat_to_pixel(90.0, -85.0, south_grid())
    assert line == pytest.approx(CENTRE)
    assert sample > CENTRE


def test_one_eighty_runs_down_and_ninety_west_runs_left():
    meta = south_grid()
    sample, line = lonlat_to_pixel(180.0, -85.0, meta)
    assert sample == pytest.approx(CENTRE)
    assert line > CENTRE

    sample, line = lonlat_to_pixel(270.0, -85.0, meta)
    assert line == pytest.approx(CENTRE)
    assert sample < CENTRE


def test_eighty_five_south_sits_half_way_out_along_each_axis():
    """151,713 m / 80 m = 1,896.4 pixels from the centre, by hand."""
    offset_px = 2 * MOON_RADIUS_M * math.tan(math.radians(2.5)) / SCALE
    assert offset_px == pytest.approx(1896.41, abs=0.01)

    sample, _ = lonlat_to_pixel(90.0, -85.0, south_grid())
    assert sample == pytest.approx(CENTRE + offset_px, abs=1e-6)


# ------------------------------------------------------------ round trip


def test_pixel_and_lonlat_round_trip():
    meta = south_grid()
    rng = np.random.default_rng(20261229)
    longitudes = rng.uniform(0.0, 360.0, 500)
    latitudes = rng.uniform(-89.5, -80.5, 500)

    sample, line = lonlat_to_pixel(longitudes, latitudes, meta)
    back_lon, back_lat = pixel_to_lonlat(sample, line, meta)

    np.testing.assert_allclose(back_lat, latitudes, atol=1e-9)
    np.testing.assert_allclose(back_lon, longitudes, atol=1e-9)


def test_latitude_agrees_with_the_validated_pixel_latitudes():
    """Cross-check against terrain.pixel_latitudes, which the slope and
    illumination results already rest on."""
    from chandratlas.terrain import pixel_latitudes

    meta = south_grid(lines=200, scale=SCALE * N / 200)
    existing = pixel_latitudes(meta)

    rows = np.arange(1, 201, dtype=float)
    sample, line = np.meshgrid(rows, rows)
    _, latitude = pixel_to_lonlat(sample, line, meta)

    np.testing.assert_allclose(latitude, existing, atol=1e-9)
