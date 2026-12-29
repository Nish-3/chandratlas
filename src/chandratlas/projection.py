"""Polar stereographic geometry for the LOLA polar grids.

The transformation is defined by the PDS data set map projection catalogue
that every LOLA polar label points at, `DSMAP_POLAR.CAT`, archived with the
LRO LOLA RDR data set at the PDS Geosciences Node.

That document states the convention in prose:

    In the south, Longitude 0 extends straight up from the center, and
    Longitude 90 East extends to the right.

and gives a forward transformation (line and sample to latitude and
longitude) that agrees with it:

    X = (I - N/2 - 0.5)*MAP_SCALE
    Y = (J - N/2 - 0.5)*MAP_SCALE*NS      NS = -1 in the south
    R = SQRT(X^2 + Y^2)
    LON = ATAN2(X,Y) * 180/PI
    LAT = -90 + 180/PI * 2*ATAN(0.5 * R/1737400)

The inverse transformation printed in the same document does not agree with
either. It carries the hemisphere sign on R rather than on Y:

    R = 2*1737400*TAN((90-ABS(LAT)) * PI/360) * SIGN(LAT)
    I = NINT(X/MAP_SCALE + N/2 + 0.5)
    J = NINT(Y/MAP_SCALE + N/2 + 0.5)

Worked through for the south, that places longitude 0 at the bottom of the
image and 90 East on the left — mirrored from the prose, and from the forward
equations, in longitude. Two of the three statements agree, so the pair
implemented here is the forward transformation as printed and an inverse
derived by inverting it. `test_projection.py` pins the prose directly: 0
degrees up, 90 East right, 180 down, 90 West left.

Pixel coordinates follow the PDS convention used in those equations: `I` is
the sample (column) and `J` the line (row), both one-based, measured at pixel
centres. Subtract one for a NumPy index.
"""

from __future__ import annotations

import numpy as np

from .terrain import MOON_RADIUS_M, DemMetadata

__all__ = [
    "grid_edge_latitude",
    "latitude_from_radius",
    "lonlat_to_pixel",
    "pixel_to_lonlat",
    "radius_from_latitude_m",
]


def radius_from_latitude_m(
    latitude_deg: np.ndarray | float, radius_m: float = MOON_RADIUS_M
) -> np.ndarray | float:
    """Map distance from the pole, in metres, for a latitude.

    R = 2 R_moon tan(colatitude / 2), where colatitude is measured from the
    pole the grid is centred on. The result is always positive: which pole it
    is measured from is the caller's business.
    """
    colatitude_deg = 90.0 - np.abs(latitude_deg)
    return 2.0 * radius_m * np.tan(np.radians(colatitude_deg) / 2.0)


def latitude_from_radius(
    distance_m: np.ndarray | float,
    southern: bool = True,
    radius_m: float = MOON_RADIUS_M,
) -> np.ndarray | float:
    """Latitude at a map distance from the pole, inverting `radius_from_latitude_m`."""
    colatitude_deg = np.degrees(2.0 * np.arctan(distance_m / (2.0 * radius_m)))
    return colatitude_deg - 90.0 if southern else 90.0 - colatitude_deg


def lonlat_to_pixel(
    longitude_deg: np.ndarray | float,
    latitude_deg: np.ndarray | float,
    meta: DemMetadata,
) -> tuple[np.ndarray | float, np.ndarray | float]:
    """East longitude and latitude to (sample, line), one-based, unrounded.

    Returns fractional pixel coordinates; the PDS equations round to the
    nearest pixel, which is left to the caller so that interpolation and
    sub-pixel placement stay available.
    """
    southern = meta.center_latitude < 0
    radius = radius_from_latitude_m(latitude_deg)
    lon = np.radians(longitude_deg)

    x = radius * np.sin(lon)
    y = radius * np.cos(lon)

    half = meta.line_samples / 2.0 + 0.5
    sample = x / meta.map_scale_m_per_px + half
    line = (-y if southern else y) / meta.map_scale_m_per_px + half
    return sample, line


def pixel_to_lonlat(
    sample: np.ndarray | float,
    line: np.ndarray | float,
    meta: DemMetadata,
) -> tuple[np.ndarray | float, np.ndarray | float]:
    """(sample, line), one-based, to east longitude in [0, 360) and latitude."""
    southern = meta.center_latitude < 0
    half = meta.line_samples / 2.0 + 0.5

    x = (sample - half) * meta.map_scale_m_per_px
    y = (line - half) * meta.map_scale_m_per_px * (-1.0 if southern else 1.0)

    radius = np.hypot(x, y)
    longitude_deg = np.degrees(np.arctan2(x, y)) % 360.0
    return longitude_deg, latitude_from_radius(radius, southern=southern)


def grid_edge_latitude(meta: DemMetadata) -> float:
    """Latitude at the centre of an edge of the grid.

    The label's MINIMUM_LATITUDE describes this circle, not the corners, which
    reach further from the pole. Useful as a check that a grid is the one the
    label claims.
    """
    half_width_m = (meta.line_samples / 2.0) * meta.map_scale_m_per_px
    return float(latitude_from_radius(half_width_m, southern=meta.center_latitude < 0))
