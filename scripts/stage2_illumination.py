"""Illumination features for the Stage 2 band, the last lever the plan lists.

Usage:
    python scripts/stage2_illumination.py --lola BAND.raw [--ppd 64] [--stride 2]

Terrain shape alone cannot see rock abundance, and resolution turned out not
to be why. What terrain shape leaves out is whether the ground is ever lit:
rock abundance is retrieved from how a surface cools at night, so how much
sky and Sun a place sees is plausibly tied both to the quantity and to
whether the retrieval works there at all.

Three features, all from the elevation model, none needing a download:

  horizon_sun   the highest terrain inside the wedge of azimuths the Sun can
                actually occupy, which is narrow and equatorward
  sun_margin    peak solar elevation for that latitude minus horizon_sun;
                negative means the Sun never clears the local skyline
  sky_horizon   mean horizon over the four cardinal directions, a plain
                measure of how enclosed a place is

The band is walked in latitude blocks because a column's ground width changes
with cos(latitude); each block is given its own middle latitude, and read with
a halo so the horizon search can see past the block edge.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from chandratlas.cylindrical import (  # noqa: E402
    horizon_angle_cylindrical,
    ns_spacing_m,
    solar_azimuth_half_width_deg,
)

NATIVE_PPD = 128
BAND_NORTH = -60.0
BAND_SOUTH = -80.0
LOLA_SCALING = 0.5
SUN_INCLINATION_DEG = 1.54
CARDINALS = (0.0, 90.0, 180.0, 270.0)


def peak_solar_elevation_deg(latitude_deg: np.ndarray | float) -> np.ndarray | float:
    """How high the Sun ever gets: 11.54 degrees at 80 S, 1.54 at the pole."""
    return 90.0 - np.abs(latitude_deg) + SUN_INCLINATION_DEG


def block_mean(grid: np.ndarray, factor: int) -> np.ndarray:
    if factor == 1:
        return grid
    rows, cols = grid.shape
    return grid.reshape(rows // factor, factor, cols // factor, factor).mean(axis=(1, 3))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lola", type=Path, required=True)
    parser.add_argument("--ppd", type=int, default=64)
    parser.add_argument("--stride", type=int, default=2)
    parser.add_argument("--radius-km", type=float, default=20.0)
    parser.add_argument("--block-rows", type=int, default=128)
    parser.add_argument("--out", type=Path, default=REPO / "data/processed/stage2_illum.npz")
    args = parser.parse_args()

    rows_native = round((BAND_SOUTH - BAND_NORTH) * -NATIVE_PPD)
    cols_native = 360 * NATIVE_PPD
    raw = np.fromfile(args.lola, dtype="<i2")
    heights = raw.reshape(rows_native, cols_native).astype(np.float32) * LOLA_SCALING
    heights = block_mean(heights, NATIVE_PPD // args.ppd)
    heights = np.roll(heights, heights.shape[1] // 2, axis=1)  # match Diviner longitudes
    del raw

    rows, cols = heights.shape
    latitude = BAND_NORTH - (np.arange(rows) + 0.5) / args.ppd
    halo = int(np.ceil(args.radius_km * 1000.0 / ns_spacing_m(args.ppd)))
    print(f"{rows} x {cols} at {args.ppd} pix/deg, {args.radius_km:g} km search, {halo}-row halo")

    horizon_sun = np.zeros((rows, cols), dtype=np.float32)
    sky_horizon = np.zeros((rows, cols), dtype=np.float32)

    for start in range(0, rows, args.block_rows):
        stop = min(start + args.block_rows, rows)
        lo, hi = max(0, start - halo), min(rows, stop + halo)
        block = heights[lo:hi]
        mid = float(latitude[(start + stop) // 2])
        keep = slice(start - lo, start - lo + (stop - start))

        half_width = float(solar_azimuth_half_width_deg(mid))
        wedge = (-half_width, 0.0, half_width) if half_width < 180.0 else CARDINALS

        best = None
        for azimuth in wedge:
            angle = horizon_angle_cylindrical(
                block, azimuth, args.ppd, mid, args.radius_km * 1000.0
            )
            best = angle if best is None else np.maximum(best, angle)
        horizon_sun[start:stop] = best[keep]

        total = None
        for azimuth in CARDINALS:
            angle = horizon_angle_cylindrical(
                block, azimuth, args.ppd, mid, args.radius_km * 1000.0
            )
            total = angle if total is None else total + angle
        sky_horizon[start:stop] = (total / len(CARDINALS))[keep]

        print(
            f"  rows {start:5d}-{stop:5d}  lat {mid:7.2f}  "
            f"wedge +-{half_width:5.2f}  mean horizon {sky_horizon[start:stop].mean():.2f} deg"
        )

    sun_margin = peak_solar_elevation_deg(latitude)[:, None] - horizon_sun

    step = max(1, args.stride)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.out,
        horizon_sun=horizon_sun[::step, ::step],
        sun_margin=sun_margin[::step, ::step].astype(np.float32),
        sky_horizon=sky_horizon[::step, ::step],
        latitude=latitude[::step].astype(np.float32),
        ppd=np.int32(args.ppd),
        stride=np.int32(step),
    )
    never = (sun_margin < 0).mean() * 100
    print(f"\nground whose Sun never clears the skyline: {never:.2f}%")
    print(f"  {args.out}  {args.out.stat().st_size / 1024 / 1024:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
