"""The longitude convention that pairs LOLA with Diviner.

Both grids are simple cylindrical at 128 pixels per degree and both labels
carry SAMPLE_PROJECTION_OFFSET 23039.5, but they do not mean the same thing:

    LOLA  ldem_128          CENTER_LONGITUDE 180, running 0 to 360 east
    Diviner dgdr_ra_avg     CENTER_LONGITUDE 0,   running -180 to 180 east

Pairing them by index therefore marries every terrain sample to rock
abundance 180 degrees away. Both halves are plausible lunar terrain, so the
error is invisible in the output. These tests pin the convention so it
cannot be quietly broken.
"""

from __future__ import annotations

import numpy as np
import pytest

PPD = 128
SAMPLES = 360 * PPD
SAMPLE_OFFSET = 23039.5


def lola_longitude(sample: np.ndarray | float) -> np.ndarray | float:
    """East longitude in [0, 360) of a LOLA ldem_128 sample index."""
    return (180.0 + (sample - SAMPLE_OFFSET) / PPD) % 360.0


def diviner_longitude(sample: np.ndarray | float) -> np.ndarray | float:
    """East longitude in [0, 360) of a Diviner dgdr_ra_avg_cyl_128 sample index."""
    return ((sample - SAMPLE_OFFSET) / PPD) % 360.0


def test_the_two_grids_disagree_about_where_zero_is():
    assert lola_longitude(0) == pytest.approx(0.0039, abs=1e-3)
    assert diviner_longitude(0) == pytest.approx(180.0039, abs=1e-3)


def test_the_offset_is_exactly_half_the_grid():
    samples = np.arange(0, SAMPLES, 997)
    lola = lola_longitude(samples)
    diviner = diviner_longitude((samples + SAMPLES // 2) % SAMPLES)
    np.testing.assert_allclose(lola, diviner, atol=1e-9)


def test_rolling_by_half_aligns_a_marked_column():
    """A value planted at a known longitude in LOLA indexing must land on the
    same longitude after the roll that the loader applies."""
    lola_row = np.zeros(SAMPLES)
    marked = 1234
    lola_row[marked] = 1.0

    rolled = np.roll(lola_row, SAMPLES // 2)
    landed = int(np.argmax(rolled))

    assert diviner_longitude(landed) == pytest.approx(lola_longitude(marked), abs=1e-9)


def test_the_roll_is_its_own_inverse():
    """Half a grid either way is the same shift, so the loader cannot get the
    direction wrong even in principle."""
    row = np.arange(SAMPLES, dtype=float)
    np.testing.assert_array_equal(
        np.roll(row, SAMPLES // 2), np.roll(row, -(SAMPLES // 2))
    )


def test_latitude_rows_offset_by_ten_degrees():
    """LOLA spans 90 N to 90 S, Diviner only 80 N to 80 S, both at 128 ppd, so
    Diviner row k is LOLA row k + 1280."""
    for lola_row in (19200, 20000, 21759):
        lola_lat = 90.0 - (lola_row + 0.5) / PPD
        diviner_row = lola_row - 10 * PPD
        diviner_lat = 80.0 - (diviner_row + 0.5) / PPD
        assert lola_lat == pytest.approx(diviner_lat, abs=1e-12)
