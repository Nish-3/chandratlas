# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

static HTML/CSS, no build step, served by GitHub Pages from `docs/`; must also open correctly from `file://`. (Inferred from the explicit brief — no answer mechanism available in this run.)

## Users

Primary: a planetary scientist or remote-sensing engineer who follows a link from GitHub or a thread, on a laptop, and wants to know in under two minutes whether the number is trustworthy and how it was checked. Secondary: a hiring engineer or research-group lead reading the same page as evidence of the author's competence. Both arrive sceptical of a one-person reimplementation of published science. (Inferred from the explicit brief.)

## Product Purpose

chandratlas computes, from NASA Lunar Reconnaissance Orbiter laser altimetry, where sunlight never reaches the Moon's south pole and where the terrain is gentle enough to land. The page exists to publish the Stage 1 result, state how far it is from the literature, and show the reasoning that got it there. Success is a reader who believes the 19,535 km² figure and can see why.

## Positioning

A reproducible, hand-checked pipeline whose output is compared against four published studies, including the record of three errors that made the first run wrong by 5x. Not a landing-site viewer; several of those exist. The planned NASA/ISRO instrument comparison is the eventual differentiator and is explicitly not built.

## Operating Context

The reader's own world is published planetary science: Icarus and Planetary Science Journal papers, USGS Astrogeology map sheets, NASA PDS data products and their keyword labels, mission anomaly reports. They read figures before text and check tables against sources they already know.

## Capabilities and Constraints

Built and validated: LOLA elevation ingest, slope at an 80 m baseline, horizon-search illumination at 640 m, permanently shadowed region extraction, the polar stereographic transformation, the pannable south polar sheet at `docs/atlas.html`, the WebGL relief view at `docs/relief.html`, and real LROC imagery resampled onto the polar grid; 97 tests against hand-derivable answers, plus an independent check of the shadow mask against NASA's long-exposure imaging of shadowed craters. Not built: the Artemis candidate regions and IAU feature names Stage 1 also calls for (the USGS gazetteer host's certificate has expired), the 3D explorer, the hazard model, the NASA/ISRO comparison. Part of Stage 1 of 6.

Technical constraints: plain HTML and CSS; vanilla JS only if it earns its place; no npm, no framework, no compile step; relative asset paths only; must work opened from disk.

File constraint from the brief: only `docs/index.html` and `docs/assets/**` may be written. No other file in the repository may be created or modified.

## Brand Commitments

Name is lowercase `chandratlas`. Two figures already exist and must be used, referenced relatively: `figures/south_pole_slope.png` and `figures/south_pole_illumination.png`. Both are rendered on a `#101418` ground in matplotlib's magma/cividis ranges; the page must sit with them rather than fight them. Repository: https://github.com/Nish-3/chandratlas

Voice, stated by the client as binding: plain declarative sentences, no exclamation marks, no marketing superlatives, no "empowering X with Y" copy. Explicitly rejected: purple-blue gradient heroes, three identical emoji feature cards, glassmorphism, centred-everything layouts, stock iconography. A dark palette is allowed and wanted, but earned through restraint and typography rather than glow.

## Evidence on Hand

Real, verified in the repository README and `docs/PLAN.md`:
- PSR area poleward of 80°S: 19,535 km², 6.78% of the region, at 640 m; against Mazarico et al. 2011 (240 m, 16,055 km², 5.8%), O'Brien & Byrne 2022 (30 m, 20,900 km², 7.26%), Barker et al. 2023 (20,800 km²). Within 6.6% of the modern high-resolution studies.
- Terrain: median slope 8.0° at an 80 m baseline, 95th percentile 21.7°, maximum 66.5°; 29.8% of ground gentler than 5°, 61.4% gentler than 10°.
- Error sequence: 71,000 km² first run, 46,889 km² after a curvature term, 4,038 km² after latitude-dependent solar elevation, 19,535 km² after confining the Sun to its real azimuth wedge.
- Rejected hypothesis: 640 m to 320 m moved the answer 5%, not the 3x required.
- 82 tests against hand-derivable answers (tilted planes to 0.01°, a 1 km wall to arctan(h/d) at four decimals, curvature as d²/2R, peak solar elevation 1.54°/6.54°/11.54° at 90/85/80°S).
- Data: NASA LOLA `ldem_80s_80m`, 7600 x 7600 at 80 m/pixel, public domain. ISRO Chandrayaan-2 data is not public domain and none is redistributed.

Absent, not to be fabricated: any 3D explorer, any ISRO imagery, any benchmark or user count, any publication of this work.

## Product Principles

1. The number and the two figures carry the page; prose supports them.
2. Every claim on the page is checkable against the repository or a cited paper.
3. Wrong answers are shown with their values, not summarised away; the correction record is the strongest evidence of method.
4. Unbuilt stages are named as unbuilt, in the same voice as the built ones.
5. Nothing is redistributed that the licence does not allow.

## Accessibility & Inclusion

No stated standard. Treat WCAG AA contrast as binding on a dark ground, keep a real reading measure, and make the figures legible and openable at full size.
