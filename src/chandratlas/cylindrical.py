"""Horizon geometry on a simple cylindrical grid.

`illumination.horizon_angle` marches in whole pixels and multiplies the pixel
distance by one ground spacing. That holds on the polar stereographic grids it
was written for, where a pixel is nearly square. It does not hold here: on a
simple cylindrical grid a degree of longitude is `cos(latitude)` shorter than a
degree of latitude, and across 60 S to 80 S that factor runs from 0.50 to 0.17.
Marching east with the polar code would overstate ground distance threefold at
the southern edge, which understates every horizon angle.

The physics is unchanged and comes from the same place: a blocker's elevation
angle is `arctan(rise / distance)` with `rise` reduced by the curvature drop
`d^2 / 2R`. Only the mapping from pixels to metres differs.

Azimuth is measured from north, increasing toward the east: 0 walks toward
smaller row indices, 90 toward larger column indices.
"""

from __future__ import annotations

import numpy as np

from .illumination import curvature_drop_m
from .terrain import MOON_RADIUS_M

__all__ = [
    "ew_spacing_m",
    "ground_radii_m",
    "horizon_angle_cylindrical",
    "ns_spacing_m",
    "solar_azimuth_half_width_deg",
]

SUN_INCLINATION_DEG = 1.54  # how far the sub-solar point leaves the lunar equator


def ns_spacing_m(ppd: float, planet_radius_m: float = MOON_RADIUS_M) -> float:
    """Ground metres between rows. Latitude spacing does not vary."""
    return planet_radius_m * np.radians(1.0 / ppd)


def ew_spacing_m(
    latitude_deg: np.ndarray | float, ppd: float, planet_radius_m: float = MOON_RADIUS_M
) -> np.ndarray | float:
    """Ground metres between columns at a latitude, shorter by cos(latitude)."""
    return ns_spacing_m(ppd, planet_radius_m) * np.cos(np.radians(latitude_deg))


def solar_azimuth_half_width_deg(latitude_deg: np.ndarray | float) -> np.ndarray | float:
    """Half-width of the wedge of azimuths the Sun can occupy, about equatorward.

    The sub-solar point stays within 1.54 degrees of the equator, so seen from
    colatitude `c` the Sun is confined to `arcsin(1.54 / c)` either side of the
    equatorward direction. The wedge widens toward the pole: about 3 degrees at
    60 S, about 9 at 80 S. Poleward of 1.54 degrees' colatitude the Sun can
    stand in any direction and the half-width is 180.
    """
    colatitude = 90.0 - np.abs(np.asarray(latitude_deg, dtype=np.float64))
    ratio = np.divide(
        SUN_INCLINATION_DEG,
        colatitude,
        out=np.full_like(colatitude, np.inf),
        where=colatitude > 0,
    )
    return np.where(ratio >= 1.0, 180.0, np.degrees(np.arcsin(np.minimum(ratio, 1.0))))


def ground_radii_m(
    max_radius_m: float, base_step_m: float, dense: int = 32, steps: int = 32
) -> np.ndarray:
    """Distances to sample, in metres: close in every step, then logarithmic.

    The same ladder at every latitude, which is the point. Near ground is
    sampled exhaustively because it subtends the largest angles, and a gap
    there understates the horizon — the direction a shadow survey cannot
    afford to err in.
    """
    if max_radius_m <= 0 or base_step_m <= 0:
        raise ValueError("max_radius_m and base_step_m must both be positive")

    near = base_step_m * np.arange(1, dense + 1, dtype=np.float64)
    near = near[near <= max_radius_m]
    if near.size == 0:
        return np.array([float(max_radius_m)])
    if near[-1] >= max_radius_m:
        return near

    far = np.geomspace(near[-1] * 1.05, max_radius_m, num=max(1, steps))
    return np.unique(np.concatenate([near, far]))


def _shift(grid: np.ndarray, d_row: int, d_col: int, fill: float) -> np.ndarray:
    out = np.full_like(grid, fill)
    rows_dst = slice(max(0, d_row), grid.shape[0] + min(0, d_row))
    cols_dst = slice(max(0, d_col), grid.shape[1] + min(0, d_col))
    rows_src = slice(max(0, -d_row), grid.shape[0] + min(0, -d_row))
    cols_src = slice(max(0, -d_col), grid.shape[1] + min(0, -d_col))
    out[rows_dst, cols_dst] = grid[rows_src, cols_src]
    return out


def horizon_angle_cylindrical(
    heights: np.ndarray,
    azimuth_deg: float,
    ppd: float,
    latitude_deg: float,
    max_radius_m: float,
    steps: int = 32,
    planet_radius_m: float | None = MOON_RADIUS_M,
) -> np.ndarray:
    """Highest terrain angle along one azimuth, in degrees, never negative.

    `latitude_deg` sets the east-west spacing, so this is meant to be called on
    a block narrow enough in latitude that cos(latitude) is nearly constant
    across it. The caller is responsible for that; `stage2_illumination.py`
    walks the band in blocks and supplies each block's middle latitude.
    """
    if heights.ndim != 2:
        raise ValueError(f"expected a 2-D grid, got shape {heights.shape}")

    spacing_ns = ns_spacing_m(ppd, planet_radius_m or MOON_RADIUS_M)
    spacing_ew = float(ew_spacing_m(latitude_deg, ppd, planet_radius_m or MOON_RADIUS_M))

    theta = np.radians(azimuth_deg)
    north, east = np.cos(theta), np.sin(theta)

    base = heights.astype(np.float32)
    highest = np.zeros_like(base)

    # Walk a ladder of ground distances, not of pixels. A pixel step samples
    # the ground every 237 m going east at 60 S but every 82 m at 80 S, so the
    # same terrain gets measured at a different scale at every latitude and the
    # feature carries a latitude trend of its own making. The row pitch is the
    # one spacing that does not vary, so it sets the rung.
    for distance in ground_radii_m(max_radius_m, spacing_ns, steps=steps):
        # The shift moves the grid, so it is the negative of the offset being
        # sampled: looking north means reading smaller row indices, which means
        # sliding the grid down.
        d_row = round(north * distance / spacing_ns)
        d_col = round(-east * distance / spacing_ew)
        if d_row == 0 and d_col == 0:
            continue
        if abs(d_row) >= heights.shape[0] or abs(d_col) >= heights.shape[1]:
            continue

        # The ladder only chooses which offsets to look at. Once they are
        # rounded to whole pixels the angle has to use the distance actually
        # stepped, not the rung that asked for it.
        distance = float(np.hypot(d_row * spacing_ns, d_col * spacing_ew))
        if distance <= 0.0 or distance > max_radius_m * 1.5:
            continue

        ahead = _shift(base, d_row, d_col, fill=-np.inf)
        rise = ahead - base
        if planet_radius_m is not None:
            rise = rise - float(curvature_drop_m(distance, planet_radius_m))

        with np.errstate(invalid="ignore"):
            angle = np.arctan2(rise, distance)
        np.maximum(highest, np.nan_to_num(angle, nan=0.0, neginf=0.0), out=highest)

    return np.degrees(highest)
