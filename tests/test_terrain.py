"""Tests for the LOLA PDS3 reader and slope computation.

These build synthetic grids with analytically known answers, so a failure means
the maths is wrong rather than that a dataset changed.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from chandratlas.terrain import (
    MOON_RADIUS_M,
    DemMetadata,
    compute_slope,
    load_dem,
    parse_label,
    pixel_latitudes,
    polar_stereographic_scale,
)

MINIMAL_LABEL = """\
PDS_VERSION_ID            = "PDS3"
OBJECT                    = UNCOMPRESSED_FILE
FILE_NAME                 = "SYNTH.IMG"
^IMAGE                    = "SYNTH.IMG"
  OBJECT                  = IMAGE
    LINES                 = 4
    LINE_SAMPLES          = 4
    SAMPLE_TYPE           = LSB_INTEGER
    SAMPLE_BITS           = 16
    SCALING_FACTOR        = 0.5
    OFFSET                = 1737400.
  END_OBJECT              = IMAGE
END_OBJECT                = UNCOMPRESSED_FILE
MAP_RESOLUTION               = 379.042 <pix/deg>
CENTER_LATITUDE              = -90 <deg>
CENTER_LONGITUDE             = 0 <deg>
"""


def write_label(tmp_path, text=MINIMAL_LABEL, name="synth.lbl"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def synthetic_meta(lines=64, map_scale=80.0, center_latitude=-90.0) -> DemMetadata:
    return DemMetadata(
        lines=lines,
        line_samples=lines,
        sample_bits=16,
        sample_type="LSB_INTEGER",
        scaling_factor=0.5,
        offset=MOON_RADIUS_M,
        map_resolution_px_per_deg=379.042,
        map_scale_m_per_px=map_scale,
        center_latitude=center_latitude,
        center_longitude=0.0,
        image_filename="synth.img",
    )


class TestParseLabel:
    def test_reads_declared_fields(self, tmp_path):
        meta = parse_label(write_label(tmp_path))
        assert meta.lines == 4
        assert meta.line_samples == 4
        assert meta.sample_bits == 16
        assert meta.scaling_factor == 0.5
        assert meta.center_latitude == -90.0

    def test_strips_unit_annotation(self, tmp_path):
        """MAP_RESOLUTION carries a '<pix/deg>' suffix that must not break parsing."""
        meta = parse_label(write_label(tmp_path))
        assert meta.map_resolution_px_per_deg == pytest.approx(379.042)

    def test_derives_map_scale_when_absent(self, tmp_path):
        """80 m/px is what 379.042 pix/deg works out to on the lunar sphere."""
        meta = parse_label(write_label(tmp_path))
        expected = (math.pi / 180.0) * MOON_RADIUS_M / 379.042
        assert meta.map_scale_m_per_px == pytest.approx(expected)
        assert meta.map_scale_m_per_px == pytest.approx(80.0, abs=0.01)

    def test_explicit_map_scale_wins(self, tmp_path):
        text = MINIMAL_LABEL + "MAP_SCALE = 123.5 <m/pix>\n"
        meta = parse_label(write_label(tmp_path, text))
        assert meta.map_scale_m_per_px == pytest.approx(123.5)

    def test_missing_required_field_names_it(self, tmp_path):
        text = MINIMAL_LABEL.replace("    SCALING_FACTOR        = 0.5\n", "")
        with pytest.raises(ValueError, match="scaling_factor"):
            parse_label(write_label(tmp_path, text))


class TestDtype:
    def test_lsb_is_little_endian(self):
        assert synthetic_meta().dtype == np.dtype("<i2")

    def test_msb_is_big_endian(self):
        meta = DemMetadata(**{**synthetic_meta().__dict__, "sample_type": "MSB_INTEGER"})
        assert meta.dtype == np.dtype(">i2")

    def test_unknown_byte_order_rejected(self):
        meta = DemMetadata(**{**synthetic_meta().__dict__, "sample_type": "IEEE_REAL"})
        with pytest.raises(ValueError, match="byte order"):
            _ = meta.dtype

    def test_non_16_bit_rejected(self):
        meta = DemMetadata(**{**synthetic_meta().__dict__, "sample_bits": 32})
        with pytest.raises(NotImplementedError):
            _ = meta.dtype


class TestLoadDem:
    def test_applies_scaling_factor(self, tmp_path):
        label = write_label(tmp_path)
        counts = np.arange(16, dtype="<i2").reshape(4, 4)
        (tmp_path / "synth.img").write_bytes(counts.tobytes())

        heights, _ = load_dem(label)
        assert heights.shape == (4, 4)
        # DN * 0.5, per the label's own conversion note.
        np.testing.assert_allclose(heights, counts.astype(np.float32) * 0.5)

    def test_wrong_sample_count_is_an_error(self, tmp_path):
        label = write_label(tmp_path)
        (tmp_path / "synth.img").write_bytes(np.zeros(9, dtype="<i2").tobytes())
        with pytest.raises(ValueError, match="expected 16 samples"):
            load_dem(label)

    def test_missing_image_is_an_error(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_dem(write_label(tmp_path))


class TestPolarStereographicScale:
    def test_unity_at_the_pole(self):
        assert polar_stereographic_scale(-90.0, -90.0) == pytest.approx(1.0)

    def test_known_stretch_at_80_south(self):
        """Ten degrees from the pole the map stretches by about 0.8 per cent."""
        k = polar_stereographic_scale(-80.0, -90.0)
        assert k == pytest.approx(2.0 / (1.0 + math.sin(math.radians(80.0))))
        assert k == pytest.approx(1.0077, abs=1e-4)

    def test_grows_away_from_the_pole(self):
        lats = np.array([-90.0, -85.0, -80.0, -75.0])
        k = polar_stereographic_scale(lats, -90.0)
        assert np.all(np.diff(k) > 0)

    def test_north_aspect_mirrors_south(self):
        south = polar_stereographic_scale(-80.0, -90.0)
        north = polar_stereographic_scale(80.0, 90.0)
        assert south == pytest.approx(north)


class TestPixelLatitudes:
    def test_pole_at_grid_centre(self):
        meta = synthetic_meta(lines=64)
        lat = pixel_latitudes(meta)
        # Pixel centres straddle the pole, so the nearest is just short of -90.
        assert lat.min() == pytest.approx(-90.0, abs=0.01)

    def test_matches_real_product_geometry(self):
        """ldem_80s_80m is 7600 px at 80 m/px and must span 80S to the pole."""
        meta = synthetic_meta(lines=7600, map_scale=80.0)
        lat = pixel_latitudes(meta)
        assert lat[3800, 3800] == pytest.approx(-90.0, abs=0.01)
        assert lat[3800, 0] == pytest.approx(-80.0, abs=0.01)

    def test_latitudes_are_southern(self):
        lat = pixel_latitudes(synthetic_meta(lines=128))
        assert np.all(lat < 0)


class TestComputeSlope:
    @pytest.mark.parametrize("angle_deg", [1.0, 5.0, 15.0, 30.0, 45.0])
    def test_constant_ramp_recovers_its_angle(self, angle_deg):
        """A plane tilted by a known angle must read back as that angle."""
        meta = synthetic_meta(lines=32, map_scale=80.0)
        columns = np.arange(meta.line_samples, dtype=np.float64)
        row = columns * meta.map_scale_m_per_px * math.tan(math.radians(angle_deg))
        heights = np.broadcast_to(row, (meta.lines, meta.line_samples)).copy()

        slope = compute_slope(heights.astype(np.float32), meta, correct_projection=False)
        assert slope == pytest.approx(angle_deg, abs=0.01)

    def test_flat_ground_is_zero_slope(self):
        meta = synthetic_meta(lines=16)
        heights = np.full((16, 16), 1234.0, dtype=np.float32)
        slope = compute_slope(heights, meta, correct_projection=False)
        assert np.all(slope == pytest.approx(0.0))

    def test_direction_does_not_change_magnitude(self):
        """Slope is the steepest gradient, so a ramp reads the same either way."""
        meta = synthetic_meta(lines=32)
        ramp = np.arange(32, dtype=np.float64) * 10.0
        along_columns = np.broadcast_to(ramp, (32, 32)).copy().astype(np.float32)
        along_rows = along_columns.T.copy()

        a = compute_slope(along_columns, meta, correct_projection=False)
        b = compute_slope(along_rows, meta, correct_projection=False)
        np.testing.assert_allclose(a, b.T, rtol=1e-5)

    def test_projection_correction_increases_slope(self):
        """Dividing spacing by k>1 shortens ground distance, so slope rises."""
        meta = synthetic_meta(lines=64, map_scale=80.0)
        rng = np.random.default_rng(0)
        heights = rng.normal(scale=50.0, size=(64, 64)).astype(np.float32)

        uncorrected = compute_slope(heights, meta, correct_projection=False)
        corrected = compute_slope(heights, meta, correct_projection=True)
        assert corrected.mean() > uncorrected.mean()

    def test_correction_is_negligible_at_the_pole(self):
        """Near the pole k is about 1, so both paths should almost agree."""
        meta = synthetic_meta(lines=8, map_scale=80.0)
        rng = np.random.default_rng(1)
        heights = rng.normal(scale=20.0, size=(8, 8)).astype(np.float32)

        uncorrected = compute_slope(heights, meta, correct_projection=False)
        corrected = compute_slope(heights, meta, correct_projection=True)
        np.testing.assert_allclose(corrected, uncorrected, rtol=1e-3)

    def test_rejects_non_2d_input(self):
        with pytest.raises(ValueError, match="2-D"):
            compute_slope(np.zeros(10, dtype=np.float32), synthetic_meta())
