# chandratlas

Mapping where sunlight never reaches the Moon's south pole, and where it is flat
enough to land — from NASA laser altimetry, with Chandrayaan-2 comparison to follow.

**[Read the results →](https://nish-3.github.io/chandratlas/)**
&nbsp;·&nbsp;
**[Open the south polar sheet →](https://nish-3.github.io/chandratlas/atlas.html)**
&nbsp;·&nbsp;
**[See it in relief →](https://nish-3.github.io/chandratlas/relief.html)**
&nbsp;·&nbsp;
[![tests](https://github.com/Nish-3/chandratlas/actions/workflows/tests.yml/badge.svg)](https://github.com/Nish-3/chandratlas/actions/workflows/tests.yml)

> **Status: part of Stage 1 of 6.** The terrain and illumination engine works
> and is validated against published science, and the south polar sheet puts its
> layers on a pannable graticule. The Artemis candidate regions and the IAU
> feature names that Stage 1 also calls for are not on the map yet — the USGS
> gazetteer is served from a host with an expired certificate. The hazard model,
> the NASA/ISRO comparison and the 3D explorer are not built.
> See [docs/PLAN.md](docs/PLAN.md).

![South pole elevation and slope](docs/figures/south_pole_slope.png)

## The result so far

Permanently shadowed regions computed from scratch, compared against the
literature for the same area — everything poleward of 80°S:

| Source | Resolution | PSR area | Share of region |
|---|---|---|---|
| Mazarico et al. 2011 | 240 m | 16,055 km² | 5.8 % |
| **chandratlas** | **640 m** | **19,535 km²** | **6.78 %** |
| O'Brien & Byrne 2022 | 30 m | 20,900 km² | 7.26 % |
| Barker et al. 2023 | — | 20,800 km² | — |

Within 6.6 % of the two modern high-resolution studies, from a coarser grid.

Terrain, over the same area:

- Median slope **8.0°** at an 80 m baseline; 95th percentile 21.7°; maximum 66.5°
- **29.8 %** of ground is gentler than 5°, **61.4 %** gentler than 10°

## Getting the right answer was the hard part

The first illumination run returned 71,000 km² of permanent shadow — roughly
five times the published figure. Three errors, found by checking against known
values rather than by the map looking plausible:

**1. A flat Moon.** The horizon search treated the surface as a plane. Over
300 km, lunar curvature drops the surface by 25.9 km, so distant mountains were
counted as blocking a Sun they sit far below. Adding a `d²/2R` term and bounding
the search at the distance where a blocker would need to be 8 km tall cut the
answer to 46,889 km² — and made it faster.

**2. Polar solar elevation applied everywhere.** The Sun stays within 1.54° of
the lunar equator, so at the pole it never climbs higher than that. But at 80°S
it reaches 11.5°. Using the polar value across the whole grid declared vast
areas shadowed that are sunlit for part of every year. Fixing this overshot, to
4,038 km².

**3. Sunlight from directions the Sun never occupies.** The model asked whether
the Sun could clear the horizon in *any* compass direction. It cannot appear in
any direction: from a point at colatitude `c`, the Sun is confined to a wedge of
half-angle `arcsin(1.54 / c)` around the poleward direction — about 18° wide at
80°S. Walking the sub-solar point through its real path, and checking the
horizon *in the direction the Sun is actually in*, gave 19,535 km².

A resolution hypothesis was tested and rejected along the way: doubling
resolution from 640 m to 320 m moved the answer by 5 %, not the 3× needed. That
matches Barker et al., who find PSRs under 1 km² hold only 15 % ± 5 % of total
PSR area.

## The south polar sheet

[`docs/atlas.html`](https://nish-3.github.io/chandratlas/atlas.html) draws the same
ground as a map rather than a figure: shaded relief, elevation and slope as
switchable grounds, the permanently shadowed mask over the top, a graticule computed
from the projection in the PDS label, and a latitude and longitude readout under the
cursor. Plain HTML, CSS and one 290-line script; no build step, and it opens from
disk as readily as from the web.

The geometry comes from `src/chandratlas/projection.py`. Regenerate the rasters with:

```bash
python scripts/stage1_basemap.py          # writes docs/map/*.jpg and psr.png
```

## The same ground in relief

[`docs/relief.html`](https://nish-3.github.io/chandratlas/relief.html) is a WebGL2
height field of the elevation model: real craters, because the shape is measured
rather than drawn. The mesh carries the silhouette and the surface normal is taken
per-pixel from the height texture, so craters stay sharp between mesh posts. Vertical
exaggeration and sun angle are adjustable, with one button that drops the Sun to
**1.54°**, the highest it ever gets at the pole — the whole reason this place holds
permanent shadow.

The surface can be a regolith tone over measured shape, or the real **LROC Wide Angle
Camera mosaic** draped on the terrain. An altimeter measures range and not light, so
the photograph is a separate NASA product, pulled from NASA Trek and resampled from
equirectangular onto this polar grid through the same tested projection.
NASA/GSFC/Arizona State University.

One thing the view does not do, said plainly on the page: it casts no shadows. The
lighting is local shading from the surface normal, so no peak throws shade across a
crater floor. The magenta is the real answer, carried in from the validated horizon
search.

A "where this picture comes from" drawer shows the actual height texture the view
reads, pixel for pixel, with the numbers that decode it.

```bash
python scripts/stage4_heightmap.py        # writes docs/map/heightmap.png and .json
python scripts/stage4_imagery.py --layers photo psrphoto   # fetches LROC tiles
```

## The photograph checks the shadow

LROC has photographed the insides of many polar craters with long Narrow Angle Camera
exposures — an answer reached by pointing a camera, not by running a horizon search.
Resampled onto the same grid:

- **91 %** of the ground in that mosaic falls inside the permanently shadowed mask
  computed here, and **99 %** falls within 2 km of it
- only **44 %** of the computed mask has been imaged that way, because NASA has
  targeted some shadowed craters and not others

It is a consistency check rather than an area comparison — the mosaic's edge is where
the imaging stopped, not where the shadow does. Both layers can be switched on together
on the sheet.

Unlike the other two pages this one must be served, not opened from disk: browsers
refuse to upload a `file://` image into a WebGL texture.

## What is checked

97 tests, each against an answer derivable by hand rather than against the code's
own output:

- A plane tilted 1°, 5°, 15°, 30°, 45° reads back to within 0.01°
- A 1 km wall at a known distance subtends `arctan(h/d)` to four decimals
- Curvature drop matches `d²/2R`; a blocker at 100 km needs 5,566 m
- Peak solar elevation is 1.54° at the pole, 6.54° at 85°S, 11.54° at 80°S
- Grid area poleward of 80°S lands within 0.8 % of the spherical cap
- Longitude 0 runs straight up the sheet and 90°E to the right, as the PDS
  projection catalogue describes it, and a square grid's corners reach
  90 − 2·arctan(√2·tan(colatitude/2))

```bash
python -m pytest -q
```

## Running it

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Linux/macOS: .venv/bin/pip

# Fetch the elevation model (111 MB, NASA PDS, no account needed)
BASE=https://pds-geosciences.wustl.edu/lro/lro-l-lola-3-rdr-v1/lrolol_1xxx/data/lola_gdr/polar/img
curl -o data/raw/lola/ldem_80s_80m.lbl $BASE/ldem_80s_80m.lbl
curl -o data/raw/lola/ldem_80s_80m.img $BASE/ldem_80s_80m.img

python scripts/stage1_slope.py
python scripts/stage1_illumination.py --downsample 8
```

## Data

**NASA LOLA** — [PDS Geosciences Node](https://pds-geosciences.wustl.edu/missions/lro/lola.htm).
`ldem_80s_80m`: 7600 × 7600 at 80 m/pixel, polar stereographic, 80°S to the pole.
US government work, public domain.

**ISRO Chandrayaan-2** — not yet integrated. Its data is **not** public domain:
ISSDC permits non-profit scientific use but states users "do not have the right
to copy, lease or loan the satellite data without the prior permission of
ISRO/DOS". No ISRO data is redistributed here, and none ever will be without
written permission. See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

## Stage 2: what the hazard model can and cannot do

The plan's Stage 2 trains a rock-abundance model on LOLA terrain and extrapolates it
toward the pole. The first thing built was not the model but the thing that judges it:
train on 60–70°S, test on two-degree strips marching south, score against predicting
the training mean, and report the curve rather than one number.

The curve says the idea does not reach the pole.

| Tested band | vs. predicting a constant |
|---|---|
| 60–70°S (in sample) | +5.1 % |
| 70–72°S | +0.6 % |
| 72–74°S | −2.4 % |
| 74–76°S | −4.3 % |
| 76–78°S | −3.1 % |
| 78–80°S | −4.1 % |

Two explanations were tested and neither rescued it. Quadrupling the feature
resolution, from 950 m to 474 m, bought 0.8 points in sample and nothing out of it.
Adding illumination features — horizon inside the Sun's azimuth wedge, sky openness —
raised in-sample correlation from 0.24 to 0.32 and made **every** held-out band worse.

The reason is the honest part. Features computed on this grid carry latitude trends:
one of them, peak solar elevation minus horizon, is `90 − |lat| + 1.54` minus a few
degrees and so is very nearly latitude itself. A latitude-band holdout is exactly the
test that punishes that, which is why the holdout was built first.

Underneath all of it: Diviner rock abundance stops at 80°S and this project's ground
starts at 80°S, so there is no measurement anywhere in the region of interest, and the
nearest data is half missing — coverage falls from 99 % at 62°S to 50 % in the last
row. Full detail, including two silent data traps that nearly became results, is in
[docs/PLAN.md](docs/PLAN.md).

## Prior work

Lunar landing-site viewers have been built before — several exist on GitHub, some
as hackathon entries. This project does not claim to be the first. What it adds
is a reproducible, tested pipeline whose numbers are checked against published
science, and a planned NASA/ISRO instrument comparison that those viewers do not
attempt.

The illumination physics follows the approach of Mazarico et al. (2011),
*Illumination conditions of the lunar polar regions using LOLA topography*,
Icarus 211. Comparison figures are from that paper, O'Brien & Byrne (2022,
*Planetary Science Journal*) and Barker et al. (2023, *Planetary Science
Journal*).

## Limitations

- The Sun is treated as a point, so penumbral softening is ignored
- The orbit is idealised rather than taken from an ephemeris; SPICE kernels are
  installed but not yet used
- 640 m resolution under-resolves small shadowed craters
- "Permanently shadowed" here means never lit over one idealised year

## Licence

Code: MIT, in [LICENSE](LICENSE). Figures derived from NASA data are public
domain. Nothing here redistributes ISRO data — the data terms for both agencies
are in [NOTICE](NOTICE).
