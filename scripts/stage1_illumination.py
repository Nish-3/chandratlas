"""Map terrain shadowing at the lunar south pole from a LOLA DEM.

Usage:
    python scripts/stage1_illumination.py [label] [--downsample N] [--azimuths N]

Sweeps the compass, asks in how many directions a grazing Sun would clear the
terrain horizon, and renders the result. Pixels lit from no direction are
permanently shadowed region candidates.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chandratlas.illumination import (  # noqa: E402
    MAX_POLAR_SUN_ELEVATION_DEG,
    max_solar_elevation_deg,
    heights_shape_meta,
    illuminated_fraction,
    permanently_shadowed,
)
from chandratlas.terrain import load_dem  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
DEFAULT_LABEL = REPO / "data" / "raw" / "lola" / "ldem_80s_80m.lbl"
DEFAULT_OUT = REPO / "docs" / "figures" / "south_pole_illumination.png"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", nargs="?", type=Path, default=DEFAULT_LABEL)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--downsample",
        type=int,
        default=4,
        help="take every Nth pixel before the sweep; cost scales with the square",
    )
    parser.add_argument("--azimuths", type=int, default=72)
    parser.add_argument(
        "--sun-elevation",
        type=float,
        default=None,
        help=(
            "fix solar elevation in degrees for every pixel; by default each "
            "pixel uses the yearly maximum at its own latitude, which is "
            f"{MAX_POLAR_SUN_ELEVATION_DEG} deg at the pole but ~11.5 deg at 80S"
        ),
    )
    args = parser.parse_args()

    if not args.label.exists():
        parser.error(f"label not found: {args.label}\nRun the Stage 0 download first.")

    heights, meta = load_dem(args.label)
    step = max(1, args.downsample)
    heights = heights[::step, ::step]
    meta = heights_shape_meta(heights, meta)

    if args.sun_elevation is None:
        sun = max_solar_elevation_deg(meta)
        sun_label = f"yearly peak per latitude ({sun.min():.2f} to {sun.max():.2f} deg)"
    else:
        sun = args.sun_elevation
        sun_label = f"fixed at {args.sun_elevation:.2f} deg"

    print(
        f"{heights.shape[0]}x{heights.shape[1]} grid at {meta.map_scale_m_per_px:.0f} m/px, "
        f"{args.azimuths} azimuths, Sun {sun_label}"
    )

    started = time.time()
    fraction = illuminated_fraction(
        heights,
        meta,
        sun_elevation_deg=sun,
        n_azimuths=args.azimuths,
        progress=True,
    )
    print(f"swept in {time.time() - started:.0f}s")

    shadowed = permanently_shadowed(fraction)
    pixel_area_km2 = (meta.map_scale_m_per_px / 1000.0) ** 2
    print(f"\nmean lit fraction      {fraction.mean():.3f}")
    print(f"always lit (all dirs)  {100.0 * (fraction >= 1.0).mean():.2f} % of grid")
    print(f"never lit (no dirs)    {100.0 * shadowed.mean():.2f} % of grid")
    print(f"never-lit area         {shadowed.sum() * pixel_area_km2:,.0f} km^2")

    fig, axes = plt.subplots(1, 2, figsize=(14, 7), facecolor="#101418")
    fig.suptitle(
        f"Lunar south pole, 80°S to 90°S — terrain shadowing, Sun {sun_label}",
        color="#e8eaed",
        fontsize=13,
    )

    im0 = axes[0].imshow(fraction, cmap="inferno", vmin=0, vmax=1)
    axes[0].set_title("Fraction of compass directions with a clear Sun", color="#e8eaed")
    fig.colorbar(im0, ax=axes[0], fraction=0.046)

    axes[1].imshow(heights / 1000.0, cmap="gray")
    # Mask the lit majority so only never-lit ground carries colour.
    axes[1].imshow(
        np.ma.masked_where(~shadowed, shadowed.astype(float)),
        cmap="cool",
        vmin=0,
        vmax=1,
        alpha=0.9,
    )
    axes[1].set_title("Permanently shadowed candidates over terrain", color="#e8eaed")

    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=130, bbox_inches="tight", facecolor=fig.get_facecolor())
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
