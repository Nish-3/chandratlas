"""Stage 2's actual deliverable: how fast the model decays toward the pole.

Usage:
    python scripts/stage2_decay.py [--bands 2.0]

The plan asks for a decay curve rather than an accuracy figure, and the
reason is now measured rather than assumed. Diviner rock abundance stops at
80 S; this project's ground starts at 80 S. Any model of rock abundance over
the polar region is extrapolating with every training sample outside the
target area, so the only honest question is how badly error grows with
distance from the training data.

Method: train on the northern part of the band, then test on successive
two-degree strips marching south, each further from anything the model saw.
Skill is measured against the dumbest defensible baseline — predicting the
training mean — because an R squared near zero against that baseline is the
result, not a bug to be tuned away.

Latitude is not a feature. A model handed latitude learns the trend and
then extrapolates it off a cliff, which would flatter the curve and mean
nothing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

FEATURES = ("elevation", "slope", "roughness", "curvature")
DEFAULT_DATA = REPO / "data" / "processed" / "stage2_band.npz"


EXTRA_FEATURES = ("horizon_sun", "sun_margin", "sky_horizon")


def load(path: Path, extra: Path | None = None):
    d = np.load(path)
    rows = d["rock"].shape[0]
    latitude = np.repeat(d["latitude"][:, None], d["rock"].shape[1], axis=1)
    names = list(FEATURES)
    columns = [d[name].ravel() for name in FEATURES]
    if extra is not None:
        e = np.load(extra)
        if e["horizon_sun"].shape != d["rock"].shape:
            raise SystemExit(
                f"{extra.name} is {e['horizon_sun'].shape} but {path.name} is "
                f"{d['rock'].shape}; rebuild both at the same --ppd and --stride"
            )
        for name in EXTRA_FEATURES:
            names.append(name)
            columns.append(e[name].ravel())
    X = np.column_stack(columns)
    y = d["rock"].ravel()
    lat = latitude.ravel()
    keep = np.isfinite(y) & np.isfinite(X).all(axis=1)
    print(f"{rows} rows at {int(d['ppd'])} pix/deg; {keep.sum():,} usable samples of {y.size:,}")
    print(f"features: {', '.join(names)}")
    return X[keep], y[keep], lat[keep], names


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--extra", type=Path, default=None)
    parser.add_argument(
        "--without",
        nargs="*",
        default=(),
        help="feature names to drop. sun_margin is peak solar elevation minus the "
        "horizon, and peak solar elevation is exactly 90 - |lat| + 1.54, so leaving "
        "it in hands the model the latitude this holdout exists to withhold.",
    )
    parser.add_argument("--train-north", type=float, default=-60.0)
    parser.add_argument("--train-south", type=float, default=-70.0)
    parser.add_argument("--bands", type=float, default=2.0)
    parser.add_argument("--trees", type=int, default=120)
    args = parser.parse_args()

    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.metrics import mean_absolute_error

    X, y, lat, names = load(args.data, args.extra)
    if args.without:
        drop = set(args.without)
        unknown = drop - set(names)
        if unknown:
            raise SystemExit(f"no such feature(s): {', '.join(sorted(unknown))}")
        keep_cols = [i for i, n in enumerate(names) if n not in drop]
        X = X[:, keep_cols]
        names = [names[i] for i in keep_cols]
        print(f"dropped {', '.join(sorted(drop))}; left with {', '.join(names)}")

    train = (lat <= args.train_north) & (lat > args.train_south)
    print(
        f"training on {args.train_north:.0f} to {args.train_south:.0f} S: {train.sum():,} samples"
    )

    model = HistGradientBoostingRegressor(max_iter=args.trees, random_state=0)
    model.fit(X[train], y[train])

    baseline = float(y[train].mean())
    print(f"baseline, the training mean: {baseline:.4f}\n")

    held = np.arange(args.train_south, -80.0 - 1e-9, -args.bands)
    print(f"{'band':>14}  {'n':>9}  {'MAE':>7}  {'base MAE':>8}  {'skill':>7}  {'r':>7}")
    rows = []
    for north in held:
        south = max(north - args.bands, -80.0)
        sel = (lat <= north) & (lat > south)
        if sel.sum() < 500:
            continue
        pred = model.predict(X[sel])
        mae = mean_absolute_error(y[sel], pred)
        base = mean_absolute_error(y[sel], np.full(sel.sum(), baseline))
        skill = 1.0 - mae / base if base else float("nan")
        r = float(np.corrcoef(pred, y[sel])[0, 1]) if sel.sum() > 2 else float("nan")
        rows.append((north, south, int(sel.sum()), mae, base, skill, r))
        print(
            f"{north:6.0f} to {south:3.0f} S  {sel.sum():9,}  {mae:7.4f}  "
            f"{base:8.4f}  {skill:+7.1%}  {r:+7.3f}"
        )

    print("\nin-sample, for scale:")
    pred = model.predict(X[train])
    mae = mean_absolute_error(y[train], pred)
    base = mean_absolute_error(y[train], np.full(train.sum(), baseline))
    print(
        f"  training band MAE {mae:.4f} against baseline {base:.4f}, "
        f"skill {1 - mae / base:+.1%}, r {np.corrcoef(pred, y[train])[0, 1]:+.3f}"
    )

    if rows:
        first, last = rows[0], rows[-1]
        print(f"\nskill at {first[0]:.0f} S: {first[5]:+.1%}; at {last[1]:.0f} S: {last[5]:+.1%}")
        print("the region this project cares about begins at 80 S, beyond every row above.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
