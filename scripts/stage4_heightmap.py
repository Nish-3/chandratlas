"""Export the elevation model as a height texture for the 3D relief page.

Usage:
    python scripts/stage4_heightmap.py [label_path] [--size 950]

Height is written into the red and green channels of a PNG as a big-endian
16-bit unsigned value, so a shader reconstructs metres with

    height = (R * 256 + G) / 65535 * (max - min) + min

The blue channel carries the permanently shadowed mask, 255 where shadowed.
The range actually used is printed and must be copied into the page, which is
why it is also written to docs/map/heightmap.json next to the texture.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from chandratlas.terrain import load_dem  # noqa: E402

DEFAULT_LABEL = REPO / "data" / "raw" / "lola" / "ldem_80s_80m.lbl"
DEFAULT_PSR = REPO / "data" / "processed" / "psr_640m.npy"
OUT_DIR = REPO / "docs" / "map"


def block_mean(grid: np.ndarray, factor: int) -> np.ndarray:
    if factor == 1:
        return grid
    rows, cols = grid.shape
    return grid.reshape(rows // factor, factor, cols // factor, factor).mean(axis=(1, 3))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", nargs="?", type=Path, default=DEFAULT_LABEL)
    parser.add_argument("--psr", type=Path, default=DEFAULT_PSR)
    parser.add_argument("--size", type=int, default=950)
    args = parser.parse_args()

    if not args.label.exists():
        parser.error(f"{args.label} not found — see the README for the download command")

    heights, meta = load_dem(args.label)
    if meta.lines % args.size:
        parser.error(f"--size {args.size} does not divide {meta.lines} exactly")
    factor = meta.lines // args.size

    small = block_mean(heights, factor)
    low, high = float(small.min()), float(small.max())
    spacing = meta.map_scale_m_per_px * factor

    print(f"{args.size}x{args.size} at {spacing:g} m/post")
    print(f"height range {low:,.1f} to {high:,.1f} m above the 1737.4 km sphere")

    scaled = np.clip((small - low) / (high - low), 0.0, 1.0)
    as_u16 = (scaled * 65535.0).round().astype(np.uint16)

    rgb = np.zeros((args.size, args.size, 3), dtype=np.uint8)
    rgb[..., 0] = (as_u16 >> 8).astype(np.uint8)
    rgb[..., 1] = (as_u16 & 0xFF).astype(np.uint8)

    if args.psr.exists():
        psr = np.load(args.psr)
        if psr.shape[0] <= args.size and args.size % psr.shape[0] == 0:
            repeat = args.size // psr.shape[0]
            mask = np.repeat(np.repeat(psr, repeat, axis=0), repeat, axis=1)
        else:
            step = psr.shape[0] // args.size
            mask = psr[::step, ::step][: args.size, : args.size]
        rgb[..., 2] = np.where(mask, 255, 0).astype(np.uint8)
        print(f"permanent shadow in the blue channel, {mask.mean() * 100:.2f}% of the square")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "heightmap.png"
    Image.fromarray(rgb, mode="RGB").save(out, optimize=True)

    sidecar = {
        "size": args.size,
        "metres_per_post": spacing,
        "height_min_m": low,
        "height_max_m": high,
        "encoding": "height = (R*256 + G)/65535 * (max-min) + min; B=255 marks permanent shadow",
        "source": "NASA LOLA ldem_80s_80m, 80 m/pixel, polar stereographic, 80S to the pole",
    }
    (OUT_DIR / "heightmap.json").write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")

    print(f"  {out.relative_to(REPO)}  {out.stat().st_size / 1024:.0f} KB")
    print(f"  {(OUT_DIR / 'heightmap.json').relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
