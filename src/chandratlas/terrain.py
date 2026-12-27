"""Read LOLA polar elevation models and derive slope.

The LOLA gridded products are PDS3: a detached ASCII label (.lbl) beside a raw
binary image (.img). Heights are stored as 16-bit integers that must be
multiplied by SCALING_FACTOR to give metres relative to a 1737.4 km sphere.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# LOLA products are referenced to a sphere, not an ellipsoid.
MOON_RADIUS_M = 1_737_400.0


@dataclass(frozen=True)
class DemMetadata:
    """The parts of a PDS3 label needed to read and georeference the grid."""

    lines: int
    line_samples: int
    sample_bits: int
    sample_type: str
    scaling_factor: float
    offset: float
    map_resolution_px_per_deg: float
    map_scale_m_per_px: float
    center_latitude: float
    center_longitude: float
    image_filename: str

    @property
    def dtype(self) -> np.dtype:
        """NumPy dtype implied by SAMPLE_TYPE and SAMPLE_BITS."""
        if self.sample_bits != 16:
            raise NotImplementedError(f"only 16-bit samples handled, got {self.sample_bits}")
        if "LSB" in self.sample_type:
            return np.dtype("<i2")
        if "MSB" in self.sample_type:
            return np.dtype(">i2")
        raise ValueError(f"cannot infer byte order from SAMPLE_TYPE={self.sample_type!r}")


def _label_value(text: str, key: str) -> str | None:
    """Return the raw value of a PDS label keyword, or None if absent."""
    match = re.search(rf"^\s*{re.escape(key)}\s*=\s*(.+?)\s*$", text, re.MULTILINE)
    if match is None:
        return None
    return match.group(1).strip().strip('"')


def _numeric(text: str, key: str) -> float | None:
    """Return a numeric label value, ignoring any trailing <unit> annotation."""
    raw = _label_value(text, key)
    if raw is None:
        return None
    match = re.match(r"[-+0-9.eE]+", raw)
    return float(match.group(0)) if match else None


def parse_label(label_path: str | Path) -> DemMetadata:
    """Parse the fields of a LOLA PDS3 label that reading the grid depends on."""
    text = Path(label_path).read_text(encoding="utf-8", errors="replace")

    required = {
        "lines": _numeric(text, "LINES"),
        "line_samples": _numeric(text, "LINE_SAMPLES"),
        "sample_bits": _numeric(text, "SAMPLE_BITS"),
        "scaling_factor": _numeric(text, "SCALING_FACTOR"),
        "map_resolution": _numeric(text, "MAP_RESOLUTION"),
    }
    missing = [name for name, value in required.items() if value is None]
    if missing:
        raise ValueError(f"{label_path}: label is missing {', '.join(missing)}")

    sample_type = _label_value(text, "SAMPLE_TYPE")
    if sample_type is None:
        raise ValueError(f"{label_path}: label is missing SAMPLE_TYPE")

    image_filename = _label_value(text, "FILE_NAME") or Path(label_path).with_suffix(".img").name
    resolution = required["map_resolution"]

    # MAP_SCALE is sometimes absent; derive it from pixels-per-degree at the
    # reference sphere, which is exact for a polar stereographic grid.
    map_scale = _numeric(text, "MAP_SCALE")
    if map_scale is None:
        map_scale = (math.pi / 180.0) * MOON_RADIUS_M / resolution

    return DemMetadata(
        lines=int(required["lines"]),
        line_samples=int(required["line_samples"]),
        sample_bits=int(required["sample_bits"]),
        sample_type=sample_type,
        scaling_factor=required["scaling_factor"],
        offset=_numeric(text, "OFFSET") or 0.0,
        map_resolution_px_per_deg=resolution,
        map_scale_m_per_px=map_scale,
        center_latitude=_numeric(text, "CENTER_LATITUDE") or -90.0,
        center_longitude=_numeric(text, "CENTER_LONGITUDE") or 0.0,
        image_filename=image_filename,
    )


def load_dem(label_path: str | Path) -> tuple[np.ndarray, DemMetadata]:
    """Load a LOLA polar DEM as heights in metres above the reference sphere.

    Returns the height grid and the label metadata. The grid is float32; raw
    integer DNs are multiplied by SCALING_FACTOR, per the label's own note.
    """
    label_path = Path(label_path)
    meta = parse_label(label_path)

    image_path = label_path.parent / meta.image_filename
    if not image_path.exists():
        # PDS labels name the image in upper case; the filesystem may hold lower.
        candidate = label_path.with_suffix(".img")
        if not candidate.exists():
            raise FileNotFoundError(f"image for {label_path.name} not found at {image_path}")
        image_path = candidate

    expected = meta.lines * meta.line_samples
    raw = np.fromfile(image_path, dtype=meta.dtype)
    if raw.size != expected:
        raise ValueError(
            f"{image_path.name}: expected {expected} samples "
            f"({meta.lines}x{meta.line_samples}), read {raw.size}"
        )

    heights = raw.reshape(meta.lines, meta.line_samples).astype(np.float32)
    heights *= np.float32(meta.scaling_factor)
    return heights, meta


def polar_stereographic_scale(
    latitude_deg: np.ndarray | float, center_latitude_deg: float = -90.0
) -> np.ndarray | float:
    """Map scale factor of a polar stereographic grid that is true at the pole.

    Map distances are stretched by this factor relative to the sphere, so a
    pixel spanning `map_scale` metres on the map covers `map_scale / k` metres
    of ground. Ten degrees from the pole the stretch is about 0.8 per cent —
    small, but it biases slope if ignored.
    """
    lat = np.radians(latitude_deg)
    if center_latitude_deg < 0:
        return 2.0 / (1.0 - np.sin(lat))
    return 2.0 / (1.0 + np.sin(lat))


def pixel_latitudes(meta: DemMetadata) -> np.ndarray:
    """Latitude of every pixel centre in the grid, in degrees.

    Uses the inverse polar stereographic formula for a sphere: a pixel's
    distance from the grid centre gives its colatitude.
    """
    half = meta.line_samples / 2.0
    coords = (np.arange(meta.line_samples, dtype=np.float64) - half + 0.5) * meta.map_scale_m_per_px
    x, y = np.meshgrid(coords, coords)
    radius = np.hypot(x, y)

    # r = 2 R tan(colatitude / 2)  =>  colatitude = 2 arctan(r / 2R)
    colatitude_deg = np.degrees(2.0 * np.arctan(radius / (2.0 * MOON_RADIUS_M)))
    if meta.center_latitude < 0:
        return colatitude_deg - 90.0
    return 90.0 - colatitude_deg


def compute_slope(
    heights: np.ndarray, meta: DemMetadata, correct_projection: bool = True
) -> np.ndarray:
    """Slope in degrees for every pixel of a polar DEM.

    Slope is the steepest gradient of the surface, from central differences in
    both grid directions. With `correct_projection`, pixel spacing is divided by
    the local map scale factor, so gradients are taken over true ground distance
    rather than map distance.
    """
    if heights.ndim != 2:
        raise ValueError(f"expected a 2-D grid, got shape {heights.shape}")

    spacing = np.full(heights.shape, meta.map_scale_m_per_px, dtype=np.float64)
    if correct_projection:
        spacing /= polar_stereographic_scale(pixel_latitudes(meta), meta.center_latitude)

    # np.gradient uses central differences inside the grid and one-sided
    # differences at the edges, returning d/d(row) then d/d(column).
    d_row, d_col = np.gradient(heights.astype(np.float64))
    gradient = np.hypot(d_row / spacing, d_col / spacing)
    return np.degrees(np.arctan(gradient)).astype(np.float32)
