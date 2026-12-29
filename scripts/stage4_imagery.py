"""Fetch real LROC imagery and reproject it onto the south polar sheet.

Usage:
    python scripts/stage4_imagery.py [--zoom 6] [--size 1900]

LOLA measures range, not light, so nothing in the elevation model is a
photograph. This pulls one from NASA Trek's WMTS service and resamples it
from equirectangular onto the same polar stereographic grid the rest of the
project uses, through `chandratlas.projection` — the transformation pinned by
tests against the PDS catalogue.

Two layers, both NASA/GSFC/Arizona State University:

  LRO_WAC_Mosaic_Global_303ppd_v02   the Wide Angle Camera basemap, the
                                     ordinary sunlit view of the ground
  NAC_POLE_PSR_SOUTH_STRETCH_EQ      long-exposure Narrow Angle Camera frames
                                     of the insides of permanently shadowed
                                     regions, contrast-stretched. Mostly empty
                                     by design: it only covers the shadows.
"""

from __future__ import annotations

import argparse
import io
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from chandratlas.projection import pixel_to_lonlat  # noqa: E402
from chandratlas.terrain import MOON_RADIUS_M, DemMetadata  # noqa: E402

OUT_DIR = REPO / "docs" / "map"
BASE = "https://trek.nasa.gov/tiles/Moon/EQ/{layer}/1.0.0//default/default028mm/{z}/{row}/{col}.png"
AGENT = "chandratlas-basemap/1.0 (static site build; one-off tile fetch)"

LAYERS = {
    "photo": "LRO_WAC_Mosaic_Global_303ppd_v02",
    "psrphoto": "NAC_POLE_PSR_SOUTH_STRETCH_EQ",
}

TILE = 256
EDGE_LATITUDE = -78.75  # the top of the tile row that first crosses 80 S at zoom 6


def fetch(layer: str, z: int, row: int, col: int) -> tuple[int, int, np.ndarray | None]:
    url = BASE.format(layer=layer, z=z, row=row, col=col)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            raw = response.read()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
        return row, col, None
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except (OSError, ValueError):
        return row, col, None
    if image.mode in ("LA", "RGBA"):
        flat = Image.new(image.mode[:-1] if image.mode != "LA" else "L", image.size, 0)
        flat.paste(image, mask=image.split()[-1])
        image = flat
    return row, col, np.asarray(image.convert("L"), dtype=np.uint8)


def grid_meta(size: int) -> DemMetadata:
    return DemMetadata(
        lines=size,
        line_samples=size,
        sample_bits=16,
        sample_type="LSB_INTEGER",
        scaling_factor=1.0,
        offset=MOON_RADIUS_M,
        map_resolution_px_per_deg=0.0,
        map_scale_m_per_px=608_000.0 / size,
        center_latitude=-90.0,
        center_longitude=0.0,
        image_filename="synthetic",
    )


def build(layer_key: str, zoom: int, size: int, workers: int) -> np.ndarray:
    layer = LAYERS[layer_key]
    rows_total = 2**zoom
    cols_total = 2 ** (zoom + 1)
    degrees = 180.0 / rows_total

    first_row = round((90.0 - EDGE_LATITUDE) / degrees)
    rows = list(range(first_row, rows_total))
    strip = np.zeros((len(rows) * TILE, cols_total * TILE), dtype=np.uint8)

    jobs = [(r, c) for r in rows for c in range(cols_total)]
    print(
        f"{layer}: {len(jobs)} tiles at zoom {zoom} "
        f"({cols_total * TILE} x {len(rows) * TILE} px, {EDGE_LATITUDE}\u00b0 to the pole)"
    )

    done = missing = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for row, col, tile in pool.map(lambda j: fetch(layer, zoom, j[0], j[1]), jobs):
            done += 1
            if tile is None:
                missing += 1
            else:
                r0 = (row - first_row) * TILE
                c0 = col * TILE
                strip[r0 : r0 + TILE, c0 : c0 + TILE] = tile
            if done % 128 == 0:
                print(f"  {done}/{len(jobs)}")
    print(f"  {done} fetched, {missing} empty or missing")

    # equirectangular strip -> polar stereographic, through the tested geometry
    meta = grid_meta(size)
    axis = np.arange(1, size + 1, dtype=np.float64)
    sample, line = np.meshgrid(axis, axis)
    longitude, latitude = pixel_to_lonlat(sample, line, meta)

    lon180 = np.where(longitude >= 180.0, longitude - 360.0, longitude)
    x = (lon180 + 180.0) / 360.0 * (strip.shape[1] - 1)
    y = (EDGE_LATITUDE - latitude) / (EDGE_LATITUDE + 90.0) * (strip.shape[0] - 1)

    inside = (latitude <= EDGE_LATITUDE) & (latitude >= -90.0)
    x = np.clip(x, 0, strip.shape[1] - 1)
    y = np.clip(y, 0, strip.shape[0] - 1)

    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    x1 = np.minimum(x0 + 1, strip.shape[1] - 1)
    y1 = np.minimum(y0 + 1, strip.shape[0] - 1)
    fx = (x - x0)[..., None][..., 0]
    fy = (y - y0)[..., None][..., 0]

    top = strip[y0, x0] * (1 - fx) + strip[y0, x1] * fx
    bottom = strip[y1, x0] * (1 - fx) + strip[y1, x1] * fx
    out = top * (1 - fy) + bottom * fy
    return np.where(inside, out, 0).round().astype(np.uint8)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zoom", type=int, default=6)
    parser.add_argument("--size", type=int, default=1900)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--layers", nargs="*", default=["photo"], choices=sorted(LAYERS))
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for key in args.layers:
        image = build(key, args.zoom, args.size, args.workers)
        out = OUT_DIR / f"{key}.jpg"
        Image.fromarray(image, mode="L").save(out, quality=86, optimize=True)
        filled = float((image > 0).mean()) * 100
        print(
            f"  {out.relative_to(REPO)}  {out.stat().st_size / 1024:.0f} KB, {filled:.1f}% covered"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
