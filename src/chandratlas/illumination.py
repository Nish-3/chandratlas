"""Terrain horizons and illumination for polar lunar DEMs.

At the lunar poles the Sun stays within about 1.54 degrees of the horizon — the
Moon's spin axis is nearly perpendicular to its orbit around the Sun. Whether a
patch of ground sees sunlight is therefore decided almost entirely by whether
surrounding terrain rises above that shallow line, not by the hour of the day.
That is why permanently shadowed regions exist in polar crater floors.

`horizon_angle` answers, for one compass direction, how high terrain rises above
each pixel. `illuminated_fraction` sweeps every direction and reports the share
of them in which the Sun at a given elevation would be visible.
"""

from __future__ import annotations

import numpy as np

from .terrain import (
    MOON_RADIUS_M,
    DemMetadata,
    pixel_latitudes,
    polar_stereographic_scale,
)

# The Moon's axial tilt to the ecliptic. Solar elevation at a pole oscillates
# between roughly plus and minus this value over a year.
MAX_POLAR_SUN_ELEVATION_DEG = 1.54


def log_spaced_radii(
    max_radius_px: int, steps: int = 48, dense_radius_px: int = 32
) -> np.ndarray:
    """Sample distances: every pixel nearby, logarithmically spaced far away.

    A near ridge and a distant massif can both block the Sun, but the distant
    one needs far less angular resolution to find.

    The near field is sampled exhaustively because skipping distances there
    biases the result. A blocker at 20 pixels found instead at 21 reports a
    smaller horizon angle, which overstates how much sunlight a pixel receives —
    the opposite of what a shadow survey can afford to get wrong. Nearby terrain
    subtends the largest angles, so that is exactly where gaps cost most.
    """
    if max_radius_px < 1:
        raise ValueError(f"max_radius_px must be at least 1, got {max_radius_px}")

    dense_limit = min(int(dense_radius_px), int(max_radius_px))
    near = np.arange(1, dense_limit + 1, dtype=int)
    if dense_limit >= max_radius_px:
        return near

    far = np.geomspace(dense_limit + 1, float(max_radius_px), num=max(1, steps))
    return np.unique(np.concatenate([near, np.round(far).astype(int)]))


def _shift(grid: np.ndarray, d_row: int, d_col: int, fill: float) -> np.ndarray:
    """Translate a grid by whole pixels, filling vacated edges with `fill`."""
    out = np.full_like(grid, fill)
    rows = slice(max(0, -d_row), grid.shape[0] - max(0, d_row))
    cols = slice(max(0, -d_col), grid.shape[1] - max(0, d_col))
    src_rows = slice(max(0, d_row), grid.shape[0] - max(0, -d_row))
    src_cols = slice(max(0, d_col), grid.shape[1] - max(0, -d_col))
    out[rows, cols] = grid[src_rows, src_cols]
    return out


def curvature_drop_m(distance_m: np.ndarray | float, radius_m: float = MOON_RADIUS_M) -> np.ndarray | float:
    """How far a sphere's surface falls away over a given ground distance.

    Approximately d^2 / 2R. On the Moon this is not a detail: 26 km of drop
    over 300 km. Ignoring it makes distant mountains appear to tower over the
    horizon when they are in fact well below it.
    """
    return np.square(distance_m) / (2.0 * radius_m)


def blocking_height_m(
    distance_m: float, sun_elevation_deg: float, radius_m: float = MOON_RADIUS_M
) -> float:
    """Height above the viewer that terrain needs in order to hide the Sun.

    Combines the straight line of sight to a Sun at `sun_elevation_deg` with the
    curvature drop. Used to bound how far it is worth searching: past the point
    where no real landform is tall enough, marching further only costs time.
    """
    return distance_m * np.tan(np.radians(sun_elevation_deg)) + curvature_drop_m(
        distance_m, radius_m
    )


def horizon_angle(
    heights: np.ndarray,
    ground_spacing: np.ndarray | float,
    azimuth_deg: float,
    max_radius_px: int,
    steps: int = 48,
    planet_radius_m: float | None = MOON_RADIUS_M,
) -> np.ndarray:
    """Elevation angle of the highest terrain along one compass direction.

    For every pixel, marches outward along `azimuth_deg` and returns the largest
    angle above horizontal subtended by terrain ahead, in degrees. Zero means
    nothing along that direction rises above the local horizontal; the result is
    never negative, so a downhill view reports a flat horizon.

    `ground_spacing` is metres per pixel on the ground, scalar or per-pixel.
    `planet_radius_m` enables the curvature correction; pass None to treat the
    surface as a plane, which is only appropriate over short distances.
    """
    if heights.ndim != 2:
        raise ValueError(f"expected a 2-D grid, got shape {heights.shape}")

    theta = np.radians(azimuth_deg)
    unit_row, unit_col = -np.cos(theta), np.sin(theta)

    spacing = np.asarray(ground_spacing, dtype=np.float64)
    base = heights.astype(np.float64)
    highest = np.zeros_like(base)

    for radius in log_spaced_radii(max_radius_px, steps=steps):
        d_row = int(round(unit_row * radius))
        d_col = int(round(unit_col * radius))
        if d_row == 0 and d_col == 0:
            continue

        # Terrain below the viewer can never block the Sun, so -inf is a safe
        # fill for pixels whose ray has walked off the grid.
        ahead = _shift(base, d_row, d_col, fill=-np.inf)
        distance = np.hypot(d_row, d_col) * spacing

        rise = ahead - base
        if planet_radius_m is not None:
            rise = rise - curvature_drop_m(distance, planet_radius_m)

        with np.errstate(invalid="ignore"):
            angle = np.arctan2(rise, distance)
        highest = np.maximum(highest, np.nan_to_num(angle, nan=0.0, neginf=0.0))

    return np.degrees(highest)


def ground_spacing_metres(meta: DemMetadata) -> np.ndarray:
    """True ground distance per pixel, correcting for projection stretch."""
    scale = polar_stereographic_scale(pixel_latitudes(meta), meta.center_latitude)
    return meta.map_scale_m_per_px / scale


def max_solar_elevation_deg(
    meta: DemMetadata, obliquity_deg: float = MAX_POLAR_SUN_ELEVATION_DEG
) -> np.ndarray:
    """Highest the Sun ever climbs above the horizon, per pixel, over a year.

    For a sub-solar latitude d, the Sun's peak elevation at latitude p is
    90 - |p - d|. Taking d at the solstice extreme gives the yearly maximum.

    The 1.54 degree figure applies *only at the pole*. Ten degrees away, at
    80 S, the Sun reaches 11.5 degrees — so using the polar value across a whole
    polar grid declares vast areas shadowed that are lit for part of every year.
    """
    latitudes = pixel_latitudes(meta)
    subsolar = -abs(obliquity_deg) if meta.center_latitude < 0 else abs(obliquity_deg)
    return 90.0 - np.abs(latitudes - subsolar)


def physical_search_radius_px(
    meta: DemMetadata,
    sun_elevation_deg: float = MAX_POLAR_SUN_ELEVATION_DEG,
    max_relief_m: float = 8000.0,
    radius_m: float = MOON_RADIUS_M,
) -> int:
    """How far it is worth looking for something that could hide the Sun.

    Past a certain distance, curvature means a blocker would have to be taller
    than any real lunar landform. Solving `blocking_height_m(d) = max_relief_m`
    for d gives that limit; searching beyond it only costs time. At a grazing
    1.54 degree Sun with 8 km of allowed relief this lands near 126 km.
    """
    if max_relief_m <= 0:
        raise ValueError(f"max_relief_m must be positive, got {max_relief_m}")

    slope = np.tan(np.radians(sun_elevation_deg))
    # d^2 / 2R + d*tan(e) - relief = 0, taking the positive root.
    distance_m = radius_m * (np.sqrt(slope**2 + 2.0 * max_relief_m / radius_m) - slope)
    return max(2, int(round(distance_m / float(np.mean(meta.map_scale_m_per_px)))))


def illuminated_fraction(
    heights: np.ndarray,
    meta: DemMetadata,
    sun_elevation_deg: np.ndarray | float | None = None,
    n_azimuths: int = 72,
    max_radius_px: int | None = None,
    steps: int = 48,
    progress: bool = False,
) -> np.ndarray:
    """Share of compass directions in which the Sun would be visible.

    Sweeps `n_azimuths` directions and counts those where the terrain horizon
    sits below the Sun. Returns values from 0 (never lit from any direction, a
    permanently shadowed candidate) to 1 (lit from all of them).

    `sun_elevation_deg` may be a scalar or a per-pixel grid. Left as None it
    defaults to `max_solar_elevation_deg`, the yearly peak at each pixel's own
    latitude, so the result reads as "could this ground ever see the Sun".

    This still ignores the Sun's angular width and treats each azimuth
    independently of when the Sun is actually in that direction. It is a
    screening tool, not an ephemeris-grade shadow model.
    """
    if not 0 < n_azimuths <= 1440:
        raise ValueError(f"n_azimuths must be in 1..1440, got {n_azimuths}")

    if sun_elevation_deg is None:
        sun_elevation_deg = max_solar_elevation_deg(meta)

    if max_radius_px is None:
        # Bound the search by the most generous Sun anywhere in the grid: a
        # higher Sun needs a taller, and therefore nearer, blocker.
        lowest_sun = float(np.min(sun_elevation_deg))
        max_radius_px = physical_search_radius_px(meta, lowest_sun)
        max_radius_px = max(2, min(max_radius_px, min(heights.shape) // 2))

    spacing = ground_spacing_metres(heights_shape_meta(heights, meta))
    visible = np.zeros(heights.shape, dtype=np.float32)

    azimuths = np.linspace(0.0, 360.0, n_azimuths, endpoint=False)
    for index, azimuth in enumerate(azimuths, start=1):
        horizon = horizon_angle(heights, spacing, azimuth, max_radius_px, steps=steps)
        visible += (horizon < sun_elevation_deg).astype(np.float32)
        if progress:
            print(f"  azimuth {index}/{n_azimuths} ({azimuth:5.1f} deg)", end="\r")

    if progress:
        print()
    return visible / float(n_azimuths)


def heights_shape_meta(heights: np.ndarray, meta: DemMetadata) -> DemMetadata:
    """Return metadata matching `heights`, adjusting scale if it was downsampled.

    Downsampling a DEM by taking every Nth pixel leaves the metadata describing
    the original grid. This rebuilds it so ground spacing stays truthful.
    """
    if heights.shape[0] == meta.lines and heights.shape[1] == meta.line_samples:
        return meta
    factor = meta.line_samples / heights.shape[1]
    return DemMetadata(
        lines=heights.shape[0],
        line_samples=heights.shape[1],
        sample_bits=meta.sample_bits,
        sample_type=meta.sample_type,
        scaling_factor=meta.scaling_factor,
        offset=meta.offset,
        map_resolution_px_per_deg=meta.map_resolution_px_per_deg / factor,
        map_scale_m_per_px=meta.map_scale_m_per_px * factor,
        center_latitude=meta.center_latitude,
        center_longitude=meta.center_longitude,
        image_filename=meta.image_filename,
    )


def pixel_longitudes(meta: DemMetadata) -> np.ndarray:
    """Longitude of every pixel, in degrees, under this grid's own convention.

    Zero points towards decreasing row index and angles increase towards
    increasing column index, matching the azimuth convention `horizon_angle`
    uses. The absolute zero is arbitrary: the Sun sweeps every longitude, so
    results do not depend on where it is placed.

    A useful consequence of this choice is that at any pixel the direction away
    from the pole — true north in the southern hemisphere — lies at exactly this
    azimuth.
    """
    half = meta.line_samples / 2.0
    offsets = np.arange(meta.line_samples, dtype=np.float64) - half + 0.5
    d_col, d_row = np.meshgrid(offsets, offsets)
    return np.degrees(np.arctan2(d_col, -d_row)) % 360.0


def horizon_stack(
    heights: np.ndarray,
    meta: DemMetadata,
    n_azimuths: int = 36,
    max_radius_px: int | None = None,
    steps: int = 48,
    progress: bool = False,
) -> np.ndarray:
    """Horizon elevation angle for every azimuth bin, shape (n_azimuths, H, W).

    Computing these once and reusing them is what makes stepping the Sun through
    its orbit affordable: the horizon never changes, only where the Sun is.
    """
    if max_radius_px is None:
        max_radius_px = physical_search_radius_px(meta, MAX_POLAR_SUN_ELEVATION_DEG)
        max_radius_px = max(2, min(max_radius_px, min(heights.shape) // 2))

    spacing = ground_spacing_metres(meta)
    stack = np.empty((n_azimuths, *heights.shape), dtype=np.float32)
    for index in range(n_azimuths):
        azimuth = 360.0 * index / n_azimuths
        stack[index] = horizon_angle(heights, spacing, azimuth, max_radius_px, steps=steps)
        if progress:
            print(f"  horizon {index + 1}/{n_azimuths}", end="\r")
    if progress:
        print()
    return stack


def ever_illuminated(
    heights: np.ndarray,
    meta: DemMetadata,
    n_azimuths: int = 36,
    n_sun_longitudes: int = 72,
    n_declinations: int = 9,
    obliquity_deg: float = MAX_POLAR_SUN_ELEVATION_DEG,
    progress: bool = False,
) -> np.ndarray:
    """Whether each pixel sees the Sun at any point in the lunar year.

    Walks the sub-solar point through every longitude and through the yearly
    swing of declination, and at each step asks whether the Sun clears the
    horizon *in the direction the Sun actually is*.

    This is the correction that matters near a pole. Because the Sun never
    strays more than about 1.54 degrees from the lunar equator, a point at
    colatitude c only ever sees it within roughly arcsin(1.54/c) of the poleward
    direction — a wedge about 18 degrees wide at 80S. Granting a pixel the Sun's
    peak elevation in all 360 degrees, as `illuminated_fraction` does, hands it
    light from directions the Sun never occupies and badly understates shadow.

    Returns a boolean grid: True where sunlight reaches at some point.
    """
    if not 0 < n_azimuths <= 1440:
        raise ValueError(f"n_azimuths must be in 1..1440, got {n_azimuths}")

    stack = horizon_stack(heights, meta, n_azimuths=n_azimuths, progress=progress)

    colatitude = np.radians(90.0 - np.abs(pixel_latitudes(meta)))
    longitude = pixel_longitudes(meta)
    sin_c, cos_c = np.sin(colatitude), np.cos(colatitude)

    bin_width = 360.0 / n_azimuths
    lit = np.zeros(heights.shape, dtype=bool)

    declinations = (
        np.linspace(-obliquity_deg, obliquity_deg, n_declinations)
        if n_declinations > 1
        else np.array([obliquity_deg])
    )
    sun_longitudes = np.linspace(0.0, 360.0, n_sun_longitudes, endpoint=False)

    total = len(declinations) * len(sun_longitudes)
    done = 0
    for declination in declinations:
        sin_d, cos_d = np.sin(np.radians(declination)), np.cos(np.radians(declination))
        for sun_longitude in sun_longitudes:
            delta_lon = np.radians(sun_longitude - longitude)
            cos_dl = np.cos(delta_lon)

            # Elevation: 90 - (angular distance to the sub-solar point).
            sin_elevation = -cos_c * sin_d + sin_c * cos_d * cos_dl
            elevation = np.degrees(np.arcsin(np.clip(sin_elevation, -1.0, 1.0)))

            # Bearing from true north, then rotated into grid azimuth. North at
            # a pixel sits at its own longitude, by construction above.
            bearing = np.degrees(
                np.arctan2(cos_d * np.sin(delta_lon), sin_c * sin_d + cos_c * cos_d * cos_dl)
            )
            azimuth_bin = np.rint(((longitude + bearing) % 360.0) / bin_width).astype(np.intp)
            np.mod(azimuth_bin, n_azimuths, out=azimuth_bin)

            horizon = np.take_along_axis(stack, azimuth_bin[None], axis=0)[0]
            lit |= elevation > horizon

            done += 1
            if progress and done % 20 == 0:
                print(f"  sun step {done}/{total}", end="\r")

    if progress:
        print()
    return lit


def permanently_shadowed(fraction: np.ndarray, tolerance: float = 0.0) -> np.ndarray:
    """Pixels never reached by the Sun from any direction.

    With `tolerance` above zero, allows a small share of lit directions, which
    is useful when grid resolution makes a hard zero too strict.
    """
    return fraction <= tolerance
