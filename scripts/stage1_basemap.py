"""Render the web map rasters for the atlas page.

Usage:
    python scripts/stage1_basemap.py [label_path] [--size 1900]

Writes square, chrome-free rasters to docs/map/. Chrome-free matters: the
atlas page overlays a graticule computed from the projection, so every output
pixel has to correspond to a grid pixel and nothing else. No axes, no
colourbars, no padding.

The default size of 1900 is 7600 / 4 exactly, so each output pixel is a clean
4x4 block of the elevation model and the ground sample distance is 320 m.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
from matplotlib import colormaps
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from chandratlas.projection import grid_edge_latitude  # noqa: E402
from chandratlas.terrain import compute_slope, load_dem  # noqa: E402

DEFAULT_LABEL = REPO / "data" / "raw" / "lola" / "ldem_80s_80m.lbl"
DEFAULT_PSR = REPO / "data" / "processed" / "psr_640m.npy"
OUT_DIR = REPO / "docs" / "map"


def block_mean(grid: np.ndarray, factor: int) -> np.ndarray:
    """Average grid over factor x factor blocks. Requires an exact division."""
    if factor == 1:
        return grid
    rows, cols = grid.shape
    if rows % factor or cols % factor:
        raise ValueError(f"{rows}x{cols} does not divide by {factor}")
    return grid.reshape(rows // factor, factor, cols // factor, factor).mean(axis=(1, 3))


def hillshade(
    heights_m: np.ndarray,
    spacing_m: float,
    azimuth_deg: float = 315.0,
    altitude_deg: float = 35.0,
) -> np.ndarray:
    """Lambertian relief shading, in 0..1.

    A cartographic convention, not a physical illumination result: the light
    comes from the upper left at 35 degrees so that relief reads. The real
    illumination of this terrain is what `stage1_illumination.py` computes,
    and it looks nothing like this.
    """
    d_dy, d_dx = np.gradient(heights_m.astype(np.float64), spacing_m)
    slope = np.arctan(np.hypot(d_dx, d_dy))
    aspect = np.arctan2(-d_dx, d_dy)

    azimuth = np.radians(450.0 - azimuth_deg) % (2 * np.pi)
    altitude = np.radians(altitude_deg)

    shaded = np.sin(altitude) * np.cos(slope) + np.cos(altitude) * np.sin(slope) * np.cos(
        azimuth - aspect
    )
    return np.clip(shaded, 0.0, 1.0)


def save_colormapped(
    values: np.ndarray, cmap_name: str, path: Path, vmin: float, vmax: float, quality: int = 86
) -> None:
    normalised = np.clip((values - vmin) / (vmax - vmin), 0.0, 1.0)
    rgba = colormaps[cmap_name](normalised)
    rgb = (rgba[..., :3] * 255).round().astype(np.uint8)
    Image.fromarray(rgb).save(path, quality=quality, optimize=True)
    print(f"  {path.relative_to(REPO)}  {path.stat().st_size / 1024:.0f} KB")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", nargs="?", type=Path, default=DEFAULT_LABEL)
    parser.add_argument("--psr", type=Path, default=DEFAULT_PSR)
    parser.add_argument("--size", type=int, default=1900)
    args = parser.parse_args()

    if not args.label.exists():
        parser.error(f"{args.label} not found — see the README for the download command")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    heights, meta = load_dem(args.label)
    factor = meta.lines // args.size
    if meta.lines % args.size:
        parser.error(f"--size {args.size} does not divide {meta.lines} exactly")

    print(f"{meta.lines}x{meta.lines} at {meta.map_scale_m_per_px:g} m/px")
    print(f"edge-centre latitude {grid_edge_latitude(meta):.4f}")
    print(
        f"downsampling by {factor} to {args.size}x{args.size} "
        f"({meta.map_scale_m_per_px * factor:g} m/px)"
    )

    slope_deg = compute_slope(heights, meta)
    small_heights = block_mean(heights, factor)
    small_slope = block_mean(slope_deg, factor)
    del slope_deg

    print("writing:")
    save_colormapped(
        small_heights / 1000.0, "cividis", OUT_DIR / "elevation.jpg", vmin=-6.0, vmax=6.0
    )
    save_colormapped(small_slope, "magma", OUT_DIR / "slope.jpg", vmin=0.0, vmax=30.0)

    shade = hillshade(small_heights, meta.map_scale_m_per_px * factor)
    grey = (np.clip(0.06 + 0.94 * shade, 0.0, 1.0) * 255).round().astype(np.uint8)
    Image.fromarray(grey, mode="L").convert("RGB").save(
        OUT_DIR / "relief.jpg", quality=88, optimize=True
    )
    print(
        f"  {(OUT_DIR / 'relief.jpg').relative_to(REPO)}  "
        f"{(OUT_DIR / 'relief.jpg').stat().st_size / 1024:.0f} KB"
    )

    if args.psr.exists():
        psr = np.load(args.psr)
        repeat = args.size // psr.shape[0]
        if psr.shape[0] * repeat != args.size:
            parser.error(f"PSR grid {psr.shape} does not scale to {args.size}")
        mask = np.repeat(np.repeat(psr, repeat, axis=0), repeat, axis=1)

        rgba = np.zeros((args.size, args.size, 4), dtype=np.uint8)
        rgba[mask] = (232, 95, 208, 255)  # the page's PSR magenta
        out = OUT_DIR / "psr.png"
        Image.fromarray(rgba, mode="RGBA").save(out, optimize=True)
        print(
            f"  {out.relative_to(REPO)}  {out.stat().st_size / 1024:.0f} KB "
            f"({mask.mean() * 100:.2f}% of the square)"
        )
    else:
        print(f"  (no PSR grid at {args.psr}, skipping overlay)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
