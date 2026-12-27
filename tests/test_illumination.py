"""Tests for terrain horizons and illumination.

Every case has an answer that can be worked out by hand, so a failure points at
the geometry rather than at a changed dataset.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from chandratlas.illumination import (
    MAX_POLAR_SUN_ELEVATION_DEG,
    blocking_height_m,
    curvature_drop_m,
    ever_illuminated,
    ground_spacing_metres,
    heights_shape_meta,
    horizon_angle,
    horizon_stack,
    illuminated_fraction,
    log_spaced_radii,
    max_solar_elevation_deg,
    permanently_shadowed,
    physical_search_radius_px,
    pixel_longitudes,
)
from chandratlas.terrain import MOON_RADIUS_M, DemMetadata


def meta_at(map_scale: float = 80.0, lines: int = 64) -> DemMetadata:
    return DemMetadata(
        lines=lines,
        line_samples=lines,
        sample_bits=16,
        sample_type="LSB_INTEGER",
        scaling_factor=0.5,
        offset=MOON_RADIUS_M,
        map_resolution_px_per_deg=379.042,
        map_scale_m_per_px=map_scale,
        center_latitude=-90.0,
        center_longitude=0.0,
        image_filename="synth.img",
    )


class TestCurvature:
    @pytest.mark.parametrize("distance_km", [1, 10, 100, 300])
    def test_matches_closed_form(self, distance_km):
        d = distance_km * 1000.0
        assert curvature_drop_m(d) == pytest.approx(d * d / (2 * MOON_RADIUS_M))

    def test_drop_over_300_km_is_tens_of_kilometres(self):
        """The reason a flat-surface horizon badly overestimates shadowing."""
        assert curvature_drop_m(300_000.0) == pytest.approx(25_900, rel=0.01)

    def test_grows_quadratically(self):
        assert curvature_drop_m(200_000.0) == pytest.approx(4 * curvature_drop_m(100_000.0))

    def test_zero_at_zero_distance(self):
        assert curvature_drop_m(0.0) == 0.0


class TestBlockingHeight:
    def test_combines_line_of_sight_and_curvature(self):
        d, elevation = 100_000.0, 1.54
        expected = d * math.tan(math.radians(elevation)) + curvature_drop_m(d)
        assert blocking_height_m(d, elevation) == pytest.approx(expected)

    def test_about_5_6_km_at_100_km(self):
        """Taller than almost any lunar landform, which is why the search ends."""
        assert blocking_height_m(100_000.0, 1.54) == pytest.approx(5566, rel=0.01)

    def test_increases_with_sun_elevation(self):
        low = blocking_height_m(50_000.0, 0.5)
        high = blocking_height_m(50_000.0, 1.54)
        assert high > low


class TestMaxSolarElevation:
    def test_equals_the_obliquity_at_the_pole(self):
        """Only at the pole is the Sun confined to 1.54 degrees."""
        peak = max_solar_elevation_deg(meta_at(map_scale=80.0, lines=7600))
        assert peak[3800, 3800] == pytest.approx(1.54, abs=0.02)

    @pytest.mark.parametrize("column,expected_deg", [(1900, 6.54), (0, 11.54)])
    def test_rises_away_from_the_pole(self, column, expected_deg):
        """90 - |latitude - subsolar|, so 85S sees 6.5 deg and 80S sees 11.5."""
        peak = max_solar_elevation_deg(meta_at(map_scale=80.0, lines=7600))
        assert peak[3800, column] == pytest.approx(expected_deg, abs=0.05)

    def test_monotonic_from_pole_outwards(self):
        peak = max_solar_elevation_deg(meta_at(map_scale=80.0, lines=512))
        row = peak[256, :256]
        assert np.all(np.diff(row) < 0)

    def test_never_below_the_obliquity(self):
        peak = max_solar_elevation_deg(meta_at(map_scale=80.0, lines=256))
        assert peak.min() >= MAX_POLAR_SUN_ELEVATION_DEG - 1e-6


class TestPhysicalSearchRadius:
    def test_about_127_km_for_a_grazing_sun(self):
        radius_px = physical_search_radius_px(meta_at(map_scale=640.0))
        assert radius_px * 640.0 == pytest.approx(127_000, rel=0.02)

    def test_scales_inversely_with_pixel_size(self):
        coarse = physical_search_radius_px(meta_at(map_scale=640.0))
        fine = physical_search_radius_px(meta_at(map_scale=80.0))
        assert fine == pytest.approx(coarse * 8, rel=0.02)

    def test_solves_its_own_equation(self):
        """At the returned distance, a blocker needs exactly max_relief_m."""
        radius_px = physical_search_radius_px(meta_at(map_scale=100.0), 1.54, max_relief_m=8000.0)
        assert blocking_height_m(radius_px * 100.0, 1.54) == pytest.approx(8000, rel=0.01)

    def test_rejects_non_positive_relief(self):
        with pytest.raises(ValueError, match="max_relief_m"):
            physical_search_radius_px(meta_at(), max_relief_m=0.0)


class TestRadiusSampling:
    def test_near_field_has_no_gaps(self):
        """Skipping near distances underestimates horizon angle, so it must not."""
        radii = log_spaced_radii(200, dense_radius_px=32)
        np.testing.assert_array_equal(radii[:32], np.arange(1, 33))

    def test_is_sorted_and_unique(self):
        assert np.all(np.diff(log_spaced_radii(500)) > 0)

    def test_never_exceeds_the_maximum(self):
        assert log_spaced_radii(97).max() <= 97

    def test_short_range_is_fully_dense(self):
        np.testing.assert_array_equal(log_spaced_radii(10), np.arange(1, 11))

    def test_rejects_zero_radius(self):
        with pytest.raises(ValueError, match="at least 1"):
            log_spaced_radii(0)


class TestHorizonAngle:
    def test_flat_ground_has_a_flat_horizon(self):
        flat = np.zeros((64, 64), dtype=np.float32)
        assert horizon_angle(flat, 80.0, 90.0, 32).max() == 0.0

    @pytest.mark.parametrize("probe_col,wall_col", [(10, 40), (20, 40), (30, 40)])
    def test_wall_subtends_its_geometric_angle(self, probe_col, wall_col):
        """A 1 km wall at a known distance must read back as arctan(h/d)."""
        wall = np.zeros((64, 64), dtype=np.float32)
        wall[:, wall_col:] = 1000.0

        angles = horizon_angle(wall, 80.0, 90.0, 32, planet_radius_m=None)
        expected = math.degrees(math.atan(1000.0 / ((wall_col - probe_col) * 80.0)))
        assert angles[32, probe_col] == pytest.approx(expected, abs=0.001)

    def test_curvature_lowers_the_horizon(self):
        wall = np.zeros((64, 64), dtype=np.float32)
        wall[:, 40:] = 1000.0

        flat_surface = horizon_angle(wall, 80.0, 90.0, 32, planet_radius_m=None)
        curved = horizon_angle(wall, 80.0, 90.0, 32)
        assert curved[32, 20] < flat_surface[32, 20]

    def test_downhill_view_is_not_negative(self):
        """Ground that falls away leaves a flat horizon, never a negative one."""
        ramp = np.tile(np.linspace(0, -500, 64, dtype=np.float32), (64, 1))
        assert horizon_angle(ramp, 80.0, 90.0, 32).min() >= 0.0

    def test_rejects_non_2d_input(self):
        with pytest.raises(ValueError, match="2-D"):
            horizon_angle(np.zeros(8, dtype=np.float32), 80.0, 0.0, 4)


class TestIlluminatedFraction:
    def test_flat_ground_is_lit_from_everywhere(self):
        flat = np.zeros((48, 48), dtype=np.float32)
        fraction = illuminated_fraction(flat, meta_at(lines=48), n_azimuths=12)
        assert fraction.min() == pytest.approx(1.0)

    def test_pit_floor_is_permanently_shadowed(self):
        pit = np.zeros((64, 64), dtype=np.float32)
        rows, cols = np.mgrid[0:64, 0:64]
        pit[np.hypot(rows - 32, cols - 32) < 12] = -400.0

        fraction = illuminated_fraction(pit, meta_at(), n_azimuths=24)
        assert fraction[32, 32] == pytest.approx(0.0)
        assert fraction[2, 2] == pytest.approx(1.0)

    def test_higher_sun_lights_more_ground(self):
        pit = np.zeros((64, 64), dtype=np.float32)
        rows, cols = np.mgrid[0:64, 0:64]
        pit[np.hypot(rows - 32, cols - 32) < 12] = -200.0

        low = illuminated_fraction(pit, meta_at(), sun_elevation_deg=0.5, n_azimuths=16)
        high = illuminated_fraction(pit, meta_at(), sun_elevation_deg=20.0, n_azimuths=16)
        assert high.mean() > low.mean()

    def test_rejects_silly_azimuth_counts(self):
        flat = np.zeros((8, 8), dtype=np.float32)
        with pytest.raises(ValueError, match="n_azimuths"):
            illuminated_fraction(flat, meta_at(lines=8), n_azimuths=0)

    def test_polar_sun_elevation_default_is_the_lunar_tilt(self):
        assert MAX_POLAR_SUN_ELEVATION_DEG == pytest.approx(1.54)


class TestPixelLongitudes:
    def test_zero_points_up_the_array(self):
        lon = pixel_longitudes(meta_at(lines=64))
        assert lon[10, 32] == pytest.approx(0.0, abs=2.0)

    @pytest.mark.parametrize("row,col,expected", [(32, 60, 90.0), (60, 32, 180.0), (32, 4, 270.0)])
    def test_increases_clockwise_in_array_space(self, row, col, expected):
        lon = pixel_longitudes(meta_at(lines=64))
        assert lon[row, col] == pytest.approx(expected, abs=2.0)

    def test_covers_the_full_circle(self):
        lon = pixel_longitudes(meta_at(lines=64))
        assert lon.min() < 5.0
        assert lon.max() > 355.0


class TestHorizonStack:
    def test_one_layer_per_azimuth(self):
        flat = np.zeros((32, 32), dtype=np.float32)
        stack = horizon_stack(flat, meta_at(lines=32), n_azimuths=12)
        assert stack.shape == (12, 32, 32)

    def test_layers_match_horizon_angle(self):
        rng = np.random.default_rng(3)
        heights = rng.normal(scale=100.0, size=(32, 32)).astype(np.float32)
        meta = meta_at(lines=32)

        stack = horizon_stack(heights, meta, n_azimuths=4)
        direct = horizon_angle(
            heights,
            ground_spacing_metres(meta),
            90.0,
            max_radius_px=stack.shape[1] // 2,
        )
        # Layer 1 of 4 is azimuth 90 degrees.
        np.testing.assert_allclose(stack[1], direct, rtol=1e-5)


class TestEverIlluminated:
    def test_flat_ground_is_always_reached(self):
        flat = np.zeros((48, 48), dtype=np.float32)
        lit = ever_illuminated(flat, meta_at(lines=48), n_azimuths=12, n_sun_longitudes=24)
        assert lit.all()

    def test_deep_pit_floor_is_never_reached(self):
        pit = np.zeros((64, 64), dtype=np.float32)
        rows, cols = np.mgrid[0:64, 0:64]
        pit[np.hypot(rows - 32, cols - 32) < 10] = -600.0

        lit = ever_illuminated(pit, meta_at(), n_azimuths=24, n_sun_longitudes=36)
        assert not lit[32, 32]
        assert lit[2, 2]

    def test_finds_more_shadow_than_the_screening_model(self):
        """The screening model lets the Sun shine from directions it never occupies."""
        rng = np.random.default_rng(5)
        heights = rng.normal(scale=300.0, size=(64, 64)).astype(np.float32)
        meta = meta_at()

        coupled_shadow = ~ever_illuminated(heights, meta, n_azimuths=24, n_sun_longitudes=36)
        screened_shadow = permanently_shadowed(
            illuminated_fraction(heights, meta, n_azimuths=24)
        )
        assert coupled_shadow.sum() >= screened_shadow.sum()

    def test_rejects_silly_azimuth_counts(self):
        flat = np.zeros((8, 8), dtype=np.float32)
        with pytest.raises(ValueError, match="n_azimuths"):
            ever_illuminated(flat, meta_at(lines=8), n_azimuths=0)

    def test_returns_a_boolean_grid(self):
        flat = np.zeros((16, 16), dtype=np.float32)
        lit = ever_illuminated(flat, meta_at(lines=16), n_azimuths=8, n_sun_longitudes=12)
        assert lit.dtype == bool
        assert lit.shape == (16, 16)


class TestShadowMask:
    def test_marks_only_never_lit_pixels(self):
        fraction = np.array([[0.0, 0.01], [0.5, 1.0]], dtype=np.float32)
        np.testing.assert_array_equal(
            permanently_shadowed(fraction), [[True, False], [False, False]]
        )

    def test_tolerance_admits_near_misses(self):
        fraction = np.array([[0.0, 0.01], [0.5, 1.0]], dtype=np.float32)
        np.testing.assert_array_equal(
            permanently_shadowed(fraction, tolerance=0.02), [[True, True], [False, False]]
        )


class TestDownsampledMetadata:
    def test_unchanged_when_shape_matches(self):
        meta = meta_at(lines=64)
        assert heights_shape_meta(np.zeros((64, 64)), meta) is meta

    def test_pixel_size_grows_with_downsampling(self):
        adjusted = heights_shape_meta(np.zeros((16, 16)), meta_at(map_scale=80.0, lines=64))
        assert adjusted.map_scale_m_per_px == pytest.approx(320.0)
        assert adjusted.line_samples == 16

    def test_ground_spacing_shrinks_away_from_the_pole(self):
        """Projection stretch means a map pixel covers less ground off-pole."""
        spacing = ground_spacing_metres(meta_at(map_scale=80.0, lines=64))
        assert spacing.max() <= 80.0
        assert spacing[32, 32] > spacing[0, 0]
