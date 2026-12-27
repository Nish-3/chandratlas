"""Render elevation and slope for the lunar south pole from a LOLA DEM.

Usage:
    python scripts/stage1_slope.py [label_path] [--out PATH] [--downsample N]

Writes a two-panel figure and prints slope statistics. Stage 1 of the plan:
proves the projection maths and the PDS3 reader before anything is built on top.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chandratlas.terrain import compute_slope, load_dem  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
DEFAULT_LABEL = REPO / "data" / "raw" / "lola" / "ldem_80s_80m.lbl"
DEFAULT_OUT = REPO / "docs" / "figures" / "south_pole_slope.png"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", nargs="?", type=Path, default=DEFAULT_LABEL)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--downsample",
        type=int,
        default=4,
        help="take every Nth pixel for display; statistics always use the full grid",
    )
    args = parser.parse_args()

    if not args.label.exists():
        parser.error(f"label not found: {args.label}\nRun the Stage 0 download first.")

    heights, meta = load_dem(args.label)
    print(
        f"loaded {args.label.name}: {heights.shape[0]}x{heights.shape[1]} "
        f"at {meta.map_scale_m_per_px:.1f} m/px"
    )

    slope = compute_slope(heights, meta)

    finite = slope[np.isfinite(slope)]
    print(f"\nslope over {finite.size:,} pixels")
    print(f"  median        {np.median(finite):6.2f} deg")
    print(f"  95th pct      {np.percentile(finite, 95):6.2f} deg")
    print(f"  max           {finite.max():6.2f} deg")
    for threshold in (5, 10, 15):
        print(f"  under {threshold:2d} deg    {100.0 * (finite < threshold).mean():6.1f} %")

    step = max(1, args.downsample)
    heights_view = heights[::step, ::step]
    slope_view = slope[::step, ::step]

    fig, axes = plt.subplots(1, 2, figsize=(14, 7), facecolor="#101418")
    fig.suptitle(
        "Lunar south pole, 80°S to 90°S — LOLA elevation model at 80 m/pixel",
        color="#e8eaed",
        fontsize=14,
    )

    elevation_km = heights_view / 1000.0
    im0 = axes[0].imshow(elevation_km, cmap="cividis")
    axes[0].set_title("Elevation above 1737.4 km sphere", color="#e8eaed")
    fig.colorbar(im0, ax=axes[0], fraction=0.046, label="km")

    # Clip at 30 deg: above that a few crater walls dominate the colour scale
    # and the gentle terrain that actually matters for landing becomes unreadable.
    im1 = axes[1].imshow(slope_view, cmap="magma", vmin=0, vmax=30)
    axes[1].set_title("Slope over an 80 m baseline", color="#e8eaed")
    fig.colorbar(im1, ax=axes[1], fraction=0.046, label="degrees")

    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=130, bbox_inches="tight", facecolor=fig.get_facecolor())
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
