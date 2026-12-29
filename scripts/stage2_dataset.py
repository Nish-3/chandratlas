"""Assemble the Stage 2 training table: LOLA terrain against Diviner rock abundance.

Usage:
    python scripts/stage2_dataset.py --lola BAND.raw --diviner RA.jp2 [--ppd 32]

Both source grids are simple cylindrical at 128 pixels per degree, which is
the only reason this is tractable: the target and the features share a grid
and nothing has to be reprojected. They do not share a longitude convention.

    LOLA ldem_128          0 to 360 east,  CENTER_LONGITUDE 180
    Diviner dgdr_ra_...  -180 to 180 east, CENTER_LONGITUDE 0

Both labels carry SAMPLE_PROJECTION_OFFSET 23039.5, so pairing them by index
marries every sample to ground 180 degrees away. Both halves are plausible
lunar terrain, so the mistake does not look like one. The columns are rolled
by half the grid width to fix it, and `--check-alignment` reports the
correlation with and without the roll as evidence that it is the right way
round.

Latitude is deliberately not a feature. Stage 2 is judged by extrapolation
into latitudes it never saw, and a model given latitude will lean on it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from chandratlas.terrain import MOON_RADIUS_M  # noqa: E402

Image.MAX_IMAGE_PIXELS = None

NATIVE_PPD = 128
BAND_NORTH = -60.0  # the LOLA rows that were fetched
BAND_SOUTH = -80.0
DIVINER_NORTH = 80.0  # the Diviner grid's own top edge
RA_SCALING = 0.001
RA_MISSING_DN = -32768
LOLA_SCALING = 0.5


def block_mean(grid: np.ndarray, factor: int) -> np.ndarray:
    if factor == 1:
        return grid
    rows, cols = grid.shape
    return grid.reshape(rows // factor, factor, cols // factor, factor).mean(axis=(1, 3))


def load_lola_band(path: Path, ppd: int) -> np.ndarray:
    """The raw range-fetched rows, in metres above the 1737.4 km sphere."""
    rows = round((BAND_SOUTH - BAND_NORTH) * -NATIVE_PPD)
    cols = 360 * NATIVE_PPD
    raw = np.fromfile(path, dtype="<i2")
    if raw.size != rows * cols:
        raise SystemExit(f"{path}: expected {rows * cols} samples, read {raw.size}")
    heights = raw.reshape(rows, cols).astype(np.float32) * LOLA_SCALING
    return block_mean(heights, NATIVE_PPD // ppd)


def load_diviner(path: Path, ppd: int, min_valid: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """Rock abundance over the same band, and the fraction of each cell that is real.

    Decoded at full resolution on purpose. A reduced JPEG 2000 decode
    reconstructs from lower subbands, and next to the -32768 missing constant
    that rings badly: at quarter scale, 40% of the surviving pixels south of
    76 S fell outside the label's stated 0 to 2.954 range, and the mean went
    negative. Those artefacts multiply exactly where coverage thins, which is
    exactly where the decay curve is read, so they would have been mistaken
    for the result. Full resolution is lossless, so the missing constant stays
    exact and nothing rings.

    Cells are then averaged over valid pixels only, and a cell is kept when at
    least `min_valid` of it is real.
    """
    image = Image.open(path)
    image.load()
    full = np.asarray(image)  # uint16, level-shifted by the codec

    rows_per_deg = full.shape[0] / (2 * DIVINER_NORTH)
    top = round((DIVINER_NORTH - BAND_NORTH) * rows_per_deg)
    bottom = round((DIVINER_NORTH - BAND_SOUTH) * rows_per_deg)
    band = full[top:bottom].astype(np.int32) - 32768
    del full

    valid = band > RA_MISSING_DN // 2
    values = np.where(valid, band, 0).astype(np.float32) * RA_SCALING

    factor = NATIVE_PPD // ppd
    rows, cols = values.shape
    shape = (rows // factor, factor, cols // factor, factor)
    total = values.reshape(shape).sum(axis=(1, 3))
    count = valid.reshape(shape).sum(axis=(1, 3))

    fraction = count / (factor * factor)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.where(count > 0, total / np.maximum(count, 1), np.nan)
    mean[fraction < min_valid] = np.nan
    return mean.astype(np.float32), fraction.astype(np.float32)


def terrain_features(heights: np.ndarray, ppd: int, latitude: np.ndarray) -> dict:
    """Slope, roughness and curvature on a cylindrical grid.

    A degree of longitude shrinks as cos(latitude), so the east-west spacing
    is not the north-south spacing. Ignoring that inflates east-west slope by
    1/cos(lat) — a factor of nearly 6 at 80 S.
    """
    spacing_ns = MOON_RADIUS_M * np.radians(1.0 / ppd)
    spacing_ew = spacing_ns * np.cos(np.radians(latitude))[:, None]

    d_ns, d_ew = np.gradient(heights.astype(np.float64))
    slope = np.degrees(np.arctan(np.hypot(d_ew / spacing_ew, d_ns / spacing_ns)))

    pad = np.pad(heights, 1, mode="edge")
    stack = np.stack(
        [
            pad[r : r + heights.shape[0], c : c + heights.shape[1]]
            for r in range(3)
            for c in range(3)
        ]
    )
    roughness = stack.std(axis=0)

    laplacian = pad[0:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, 0:-2] + pad[1:-1, 2:] - 4 * heights
    curvature = laplacian / (spacing_ns * spacing_ew)

    return {
        "elevation": heights.astype(np.float32),
        "slope": slope.astype(np.float32),
        "roughness": roughness.astype(np.float32),
        "curvature": curvature.astype(np.float32),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lola", type=Path, required=True)
    parser.add_argument("--diviner", type=Path, required=True)
    parser.add_argument("--ppd", type=int, default=32)
    parser.add_argument("--out", type=Path, default=REPO / "data" / "processed" / "stage2_band.npz")
    args = parser.parse_args()

    if NATIVE_PPD % args.ppd or (NATIVE_PPD // args.ppd) & (NATIVE_PPD // args.ppd - 1):
        parser.error("--ppd must divide 128 by a power of two")

    heights = load_lola_band(args.lola, args.ppd)
    rock, coverage = load_diviner(args.diviner, args.ppd)
    print(f"LOLA band {heights.shape}, Diviner band {rock.shape}, at {args.ppd} pix/deg")
    if heights.shape != rock.shape:
        raise SystemExit("grids did not come out the same shape")

    half = heights.shape[1] // 2
    aligned = np.roll(heights, half, axis=1)

    rows = heights.shape[0]
    latitude = BAND_NORTH - (np.arange(rows) + 0.5) / args.ppd

    feats_ok = terrain_features(aligned, args.ppd, latitude)
    feats_bad = terrain_features(heights, args.ppd, latitude)

    valid = np.isfinite(rock)
    kept = rock[valid]
    print(f"rock abundance usable in {valid.mean() * 100:.1f}% of the band")
    print(
        f"  values: min {kept.min():.3f}  median {np.median(kept):.3f}  "
        f"mean {kept.mean():.4f}  max {kept.max():.3f}  "
        f"(label says 0 to 2.954)"
    )

    def corr(a):
        m = valid & np.isfinite(a)
        return float(np.corrcoef(a[m], rock[m])[0, 1])

    print("alignment check, slope against rock abundance:")
    print(f"  columns rolled by half the grid : r = {corr(feats_ok['slope']):+.3f}")
    print(f"  paired straight through         : r = {corr(feats_bad['slope']):+.3f}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.out,
        rock=rock.astype(np.float32),
        coverage=coverage.astype(np.float32),
        latitude=latitude.astype(np.float32),
        ppd=np.int32(args.ppd),
        **feats_ok,
    )
    print(f"  {args.out.relative_to(REPO)}  {args.out.stat().st_size / 1024 / 1024:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
