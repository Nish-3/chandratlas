# Moon Atlas — build plan

## What this is

A lunar south pole explorer with two things no existing project has:

1. **A side-by-side comparison of NASA and ISRO observations** of the same terrain.
2. **A trained hazard model** covering the polar region, where NASA's rock abundance
   map stops (Diviner reaches only ~70°S; the Artemis candidate regions are closer
   to the pole than that).

The 3D explorer is the presentation layer. The comparison and the model are the
contribution.

## What this is not

Not a rebuild of [Lunar QuickMap](https://quickmap.lroc.asu.edu/) or
[Moon Trek](https://trek.nasa.gov/moon/). Those hold petabytes and are maintained by
funded teams. We use their published tiles as a basemap rather than competing with them.

Not a clone of any existing landing-site navigator. Several exist (see
`DATA_SOURCES.md`). We study their UX and build our own.

## Honest positioning

Landing-site navigators have been built many times, including as hackathon entries.
ML extrapolation of rock abundance toward the poles has also been published. The
README must say so and cite prior work. The defensible claim is the NASA/ISRO
comparison plus a reproducible, honestly validated pipeline — not novelty.

## Stages

Each stage ends with something that works. Do not start the next until the current
one does.

### Stage 0 — Data spike (days)
Prove the data is reachable before building anything.

- [x] Download one LOLA polar elevation tile; compute and render slope (done 2026-12-27)
- [x] Confirm Diviner rock abundance coverage (done 2026-12-30, from PDS labels only —
      see "What Diviner actually covers" below)
- [x] Confirm ISRO data access route and licence terms (done 2026-12-27 — see
      `DATA_SOURCES.md`; PRADAN is PI/POC-only, use MapBrowse)
- [ ] Register at <https://chmapbrowse.issdc.gov.in/>; download one OHRC or DFSAR product

**Kill criterion:** if ISRO data cannot be obtained, the comparison angle dies and
the project needs rethinking. Find out now, not in month three.

#### What Diviner actually covers, 2026-12-30

The plan said "Diviner reaches only ~70S" and noted that one source said 80. Both are
right, for different products. Read off the PDS labels at the Geosciences Node, no
bulk download needed:

| Product | Grid | Latitude | Size |
|---|---|---|---|
| `dghrm_ra_sam_70s70n_tif` — high-resolution mosaic | 237 m/px | **70S to 70N** | 3.3 GB |
| `dgdr_ra_avg_cyl_128_jp2` — gridded average | 128 pix/deg | **80S to 80N** | 190 MB |
| `dgdr_ra_avg_cyl_032_jp2` — gridded average | 32 pix/deg | 60S to 60N | 20 MB |

Every Diviner GDR product in the archive is cylindrical. There is no polar
stereographic Diviner product at all.

**What this means for Stage 2.** The best southern limit anywhere in the archive is
80S, and the LOLA sheet this project works on *begins* at 80S. The two do not overlap:
there is no rock abundance measurement anywhere inside the region of interest, and the
measurements that sit closest to it are half missing. A model
trained on Diviner and applied here is not interpolating with thin coverage at the
edges — it is extrapolating across the whole area, with every training sample outside
it. That is still worth doing, but the honest framing of Stage 2 is a decay curve and
an error bar, not a map of rock abundance at the pole, and the validation plan of
holding out latitude bands and reporting how error grows matters more than ever.

**Checked, same day.** 80S is the grid's declared extent, and the worry was that
valid data would stop well short of it, since rock abundance comes from how the
surface cools at night. It does not stop short — but it thins badly. Measured over
`dgdr_ra_avg_cyl_128_jp2` (190 MB, decoded at quarter scale), counting a pixel as
present when it is not the -32768 missing constant:

| Latitude | Pixels with data |
|---|---|
| equator | 100 % |
| 60 S | 99.4 % |
| 65 S | 97.5 % |
| 70 S | 91.0 % |
| 74 S | 80.7 % |
| 78 S | 64.3 % |
| 79.98 S, the last row | 50.4 % |

Coverage is above 99 % only as far as 62.4 S, above 90 % to 72.3 S, and is half gone
by the time the grid ends.

This makes the extrapolation harder than a clean boundary would. The training samples
nearest the pole are the sparsest, and the gaps are unlikely to be random: the
retrieval needs a nighttime cooling signal, so the pixels it loses are plausibly the
cold and shadowed ones — the terrain that most resembles the target. That is a
hypothesis, not a measurement; nothing here shows *why* a given pixel is missing, and
checking it against topography would be worth doing before trusting any model fit
near the boundary.

Two caveats on the numbers. They come from a quarter-scale wavelet decode, so the
missing/present boundary is smeared by about 0.03 degrees, which does not matter at
this scale. And that decode rings near the boundary, throwing a small number of
pixels outside the label's stated 0 to 2.954 range; the median of 0.003 and 99th
percentile of 2.86 match the label, so the interpretation of the encoding is right.

**Architecture constraint found at Stage 0:** ISRO data may not be redistributed
without permission, so the public site carries NASA data and model outputs only, and
the ISRO comparison runs locally. See the licence section of `DATA_SOURCES.md`.

### Stage 1 — Something visible (1–2 weeks)
A plain map of the south pole with the nine Artemis candidate regions marked and
IAU-approved feature names from the USGS gazetteer. No 3D yet. Ugly is fine.

Purpose: a working thing to build on, and early proof the projection maths is right.

- [x] A pannable south polar sheet: shaded relief, elevation, slope, the permanently
      shadowed mask, and a graticule computed from the PDS projection, with a live
      latitude and longitude readout (`docs/atlas.html`, done 2026-12-29)
- [x] Projection maths proved: `src/chandratlas/projection.py`, 15 tests against
      hand-derivable answers and against the PDS catalogue's own worked example
- [ ] The nine Artemis III candidate regions marked
- [ ] IAU-approved feature names from the USGS gazetteer

#### Try later — two blocked data pulls, both checked 2026-12-29

Neither is a dead end. Both are waiting on someone else's server, and both have an
exact next command. Nothing goes on the map from a source that cannot be verified, so
until one of these clears, the sheet carries no named features and no regions.

**1. IAU feature names — host certificate expired.**
The USGS Gazetteer of Planetary Nomenclature is the only authoritative source, and
`planetarynames.wr.usgs.gov` is serving an expired TLS certificate
(`curl: (35) ... SEC_E_CERT_EXPIRED`). DNS resolves; the certificate is simply out of
date, so this is likely to fix itself. Checked alternatives: `data.nasa.gov` carries
only the 1:1M LAC sheet PDFs, the Astrogeology nomenclature page is a soft 404, and
the community compilations (planet4589.org, the LTVT CSVs) are unofficial merges last
revised around 2007.

    curl -sSI https://planetarynames.wr.usgs.gov/     # 200 means try again

When it returns, pull the MOON nomenclature table, keep rows poleward of 80 S, and add
them as a names layer on `docs/atlas.html`. Do not pass `-k`.

**2. Artemis III candidate regions — the clean file needs a sign-in.**
The right source exists and is properly licensed: USGS, *Down Selected Artemis III
Candidate Landing Site Navigational Grids*, 5 December 2024,
[doi:10.5066/P1MEQ6UK](https://doi.org/10.5066/P1MEQ6UK), ScienceBase item
`671a6fa8d34efed5620f89f8`, marked **CC0 1.0** (public domain). The regions in it were
sourced from LROC QuickMap.

The file to want is `A3_9regions-lonlat-simplified.zip`, 637 KB — all nine regions as
polygons already in longitude and latitude. Its ScienceBase record carries
`"published": false`, and its download URL redirects to the DOI / login.gov sign-in
page, so it cannot be fetched anonymously today.

    # the item's file list, no auth needed:
    curl -s "https://www.sciencebase.gov/catalog/item/671a6fa8d34efed5620f89f8?format=json"
    # then retry:
    curl -sSL "https://sciencebase.usgs.gov/manager/download/cm4aea2di00gx0uo7c1j7dlg3"

If that is still gated, the fallback is the eight per-region archives, which *are*
public under `catalog/file/get?f=__disk__...`. It is an expensive fallback: they run
67–237 MB each, the server sends no `Accept-Ranges` and ignores `Range` (a 64-byte
request returned the whole 67 MB), the ninth region, Mons Mouton Plateau, is 1.19 GB
on the same gated host, and what it yields is the extent of each navigational grid
rather than the region outline. Ask USGS for the simplified file before spending a
gigabyte on a worse answer.

NASA's own publications name the nine regions but publish no coordinates: the LPSC
abstract (NTRS 20250011660) and the 28 October 2024 news release both show them only
as a figure.

### Stage 2 — The hazard model (3–5 weeks)

**First decay curve, 2026-12-30. The premise does not hold at this resolution.**

Built the training set and the holdout the plan asks for: LOLA `ldem_128` terrain
against Diviner rock abundance, both simple cylindrical at 128 pix/deg so nothing
needs reprojecting, trained on 60–70 S and tested on two-degree strips marching
south. Skill is measured against predicting the training mean. Latitude is not a
feature, because a model handed latitude learns the trend and extrapolates it off a
cliff.

| Tested band | MAE | vs. predicting the mean | r |
|---|---|---|---|
| 60–70 S (in sample) | 0.0009 | **+4.3 %** | +0.230 |
| 70–72 S | 0.0009 | +0.2 % | +0.220 |
| 72–74 S | 0.0009 | −2.3 % | +0.184 |
| 74–76 S | 0.0012 | −3.9 % | +0.154 |
| 76–78 S | 0.0018 | −2.4 % | +0.181 |
| 78–80 S | 0.0021 | −4.1 % | +0.073 |

Even where it trained, the model beats a constant by 4 %. Everywhere south of 72 S it
is *worse* than a constant. The region this project exists for starts at 80 S, beyond
every row in that table.

**Resolution was the first suspect, and it is mostly cleared.** Rock abundance is a
metre-scale property, so averaging terrain to a kilometre should have removed the
roughness carrying the signal. Doubling the feature resolution to 64 pix/deg (474 m)
barely moved it:

| | 32 ppd (950 m) | 64 ppd (474 m) |
|---|---|---|
| in-sample skill | +4.3 % | +5.1 % |
| in-sample r | +0.230 | +0.242 |
| 70–72 S skill | +0.2 % | +0.6 % |
| 78–80 S skill | −4.1 % | −4.1 % |
| 78–80 S r | +0.073 | +0.071 |

Four times the pixels bought 0.8 points of in-sample skill and nothing at all out of
sample. A further step to 128 ppd (237 m) would plausibly buy about as little, and it
needs a chunked implementation — at full resolution the band does not fit in memory —
so it is no longer the priority it looked like.

**What is still untested is the feature set.** It is only elevation, slope, roughness
and curvature. The plan also calls for crater proximity from the Robbins catalogue and
illumination statistics, and with resolution largely ruled out those are now the
better explanation for why terrain alone cannot see rock abundance: fresh ejecta is
what makes a surface blocky, and freshness is not a shape.

#### Robbins crater catalogue — all three routes dead, 2026-12-30

Wanted for the crater-proximity feature. The Astropedia landing page is alive and
describes the product (1.3 million craters, complete to about 1–2 km, Robbins 2019),
but nothing serves the data:

- `pdsimage2.wr.usgs.gov/Individual_Investigations/moon_lro.kaguya_multi_craterdatabase_robbins_2018/`
  — linked from the page, now returns a GitHub Pages single-page-app 404.
- The CKAN resource behind the page's download control returns the same 2,069-byte
  `.vrt` whatever filename is requested. The CSV is not exposed, and
  `ckan/api/3/action/package_show` 404s.
- `astropedia.astrogeology.usgs.gov`, the host the page's own download link points at,
  **does not resolve in DNS**.

One useful thing did come out of the `.vrt`: the schema of the file to look for.
`Catalog_Moon_Release_20180815_1kmPlus.csv`, in Moon 2000 (`IAU2000:30100`), east
longitude, with `CRATER_ID`, `LAT_ELLI_IMG`, `LON_ELLI_IMG`, `DIAM_CIRC_IMG` and
companions. Retry the Astropedia host, or go to Robbins (2019, *JGR Planets*) and the
author directly. Note the catalogue is complete only to 1–2 km, so at 474 m postings
crater proximity will be a coarse feature however it arrives.

#### Illumination features — built, tested, and they make it worse

The last lever on the plan's list, and the only one needing no download. The horizon
search existed but assumed square pixels, so `src/chandratlas/cylindrical.py` redoes
the geometry: on a simple cylindrical grid a column is `cos(latitude)` narrower than a
row, which over 60–80 S runs from 0.50 to 0.17, and marching east with the polar code
would have overstated ground distance threefold at the southern edge and understated
every horizon angle with it. Twelve tests in `tests/test_cylindrical_horizon.py` pin
it against hand arithmetic, including that one mistake stated as a number: 3.29 times.

Three features over the band at 64 ppd with a 20 km search: `horizon_sun`, the highest
terrain inside the wedge of azimuths the Sun can occupy; `sky_horizon`, the mean
horizon over the four cardinals; and `sun_margin`, peak solar elevation minus
`horizon_sun`. The wedge widens from ±3.04° at 61 S to ±8.05° at 79 S, as the formula
says it should, and **2.37 % of this band never sees the Sun clear its own skyline** —
worth knowing on its own, against 6.78 % poleward of 80 S.

| features | in-sample r | 78–80 S skill |
|---|---|---|
| terrain only | +0.242 | **−4.1 %** |
| + illumination, pixel ladder | +0.316 | **−7.8 %** |
| + illumination, ground ladder | +0.312 | **−6.2 %** |
| + illumination minus the latitude proxy, ground ladder | +0.297 | **−8.0 %** |

They carry real information — in-sample correlation rises from 0.242 to about 0.31 —
and they make extrapolation worse at every band. Two reasons, one a plain mistake:

*`sun_margin` is a latitude proxy.* Peak solar elevation is exactly
`90 − |lat| + 1.54`, so subtracting a horizon of a few degrees leaves something a
model can read latitude off almost exactly. Latitude was deliberately excluded from
the feature set and this smuggled it back in. `--without sun_margin` drops it.

*The other two inherit a latitude trend, and part of it was my own sampling.* The
search originally stepped whole pixels, and a pixel east is 237 m of ground at 60 S
but 82 m at 80 S, so the same terrain was being measured at a different scale at every
latitude. Walking a ladder of ground distances instead — set by the row pitch, the one
spacing that does not vary — narrowed the trend in mean horizon from 0.48° across the
band (4.53 → 5.01) to 0.36° (4.44 → 4.80), and recovered about 1.6 points of
extrapolation skill at 78–80 S, from −7.8 % to −6.2 %.

**It did not change the verdict.** Illumination features still extrapolate worse than
terrain alone, −6.2 % against −4.1 %. So roughly two fifths of the damage was my
measurement and three fifths is real: the remaining trend is in the terrain and in the
physics, not in the ladder. The elevation model itself still resolves finer east-west
detail near the pole, which an equal-area regridding would fix and which is not done,
but on this evidence it would move the number rather than the conclusion.

#### Where Stage 2 stands

Every feature the plan lists has now been tried or found unobtainable. A model trained
equatorward of 70 S has no useful skill poleward of it — at best +0.6 % against
predicting a constant on the nearest strip, negative everywhere else — and adding
features makes the extrapolation worse rather than better. The ground this project
exists for begins at 80 S, beyond the last row of every table above, and has no rock
abundance measurement at all.

That is the decay curve the plan asked for, and it is an answer: Stage 2 as specified
does not reach the pole. What would change it is not more tuning. It is either a
target that exists at the pole, or features that are not themselves functions of
latitude, or an honest reframing of Stage 2 as a statement about how far rock
abundance can be carried and with what error bar — which is what the numbers above
already are.

**Two traps found on the way, both silent.**

*The grids disagree about longitude.* LOLA runs 0 to 360 with CENTER_LONGITUDE 180;
Diviner runs −180 to 180 with CENTER_LONGITUDE 0. Both labels say
SAMPLE_PROJECTION_OFFSET 23039.5, so pairing by index marries every sample to ground
180 degrees away, and since both halves are ordinary lunar terrain nothing looks
wrong. Confirmed empirically by scanning the correlation against column shift: it is
noise, about 0.002, at every shift except exactly half the grid, where it jumps to
0.10. Pinned by `tests/test_cylindrical_alignment.py`.

*A reduced JPEG 2000 decode rings.* Decoding the rock abundance at quarter scale
reconstructs from lower subbands, and beside the −32768 missing constant that throws
pixels far outside the label's 0 to 2.954 range — 3.6 % of them at 60–64 S rising to
**39.7 %** at 76–80 S, with the mean going negative. The contamination grows exactly
where coverage thins, which is exactly where the decay curve is read, so the first
curve built this way showed a convincing poleward decay that was almost entirely
decode artefact. Decoding at full resolution is lossless and fixes it; the correlation
also changes sign, from −0.10 to +0.10, the direction physics expects.

The ML core.

- Target: Diviner rock abundance
- Features: LOLA-derived slope, roughness, curvature; crater proximity from the
  Robbins catalogue; illumination statistics
- **Do not use Diviner temperature as a feature** — rock abundance is derived from
  it, so that is close to circular
- Validate by holding out latitude bands and measuring how error grows toward the
  pole. Report the decay curve, not a single accuracy figure.

### Stage 3 — NASA vs ISRO comparison (3–4 weeks)
Same terrain, both agencies' instruments, side by side.

- LROC NAC (~0.5 m) vs OHRC (~0.25 m) on identical features
- Diviner vs DFSAR radar where Diviner has no coverage
- Chandrayaan-3 landing site (~69.4°S) as a ground-truth check

### Stage 4 — The explorer UI (4–6 weeks)

**Started out of order, 2026-12-29, at the owner's request.** Stages 2 and 3 are still
untouched; this is presentation, and it does not make the science stronger. What now
exists is `docs/relief.html`, a WebGL2 height field of the elevation model with
adjustable vertical exaggeration and sun angle, the permanently shadowed mask drawn
over the terrain, and a provenance drawer showing the height texture the view reads.

- [x] A free camera over real measured terrain, craters and all
- [x] A provenance view: what the picture is made of, and what it is not
- [ ] Cast shadows. The view shades from the surface normal only, so no peak throws
      shade across a crater floor. Doing it honestly means marching the horizon in the
      shader, which is the same computation `illumination.py` already does carefully;
      until then the magenta mask is the answer and the page says so.
- [x] LROC imagery draped over the terrain (done 2026-12-30). Not the 5.5 GB
      equirectangular GeoTIFF: NASA Trek serves the same WAC mosaic as WMTS tiles, so
      `scripts/stage4_imagery.py` pulls the 512 tiles covering 78.75 S to the pole at
      zoom 6 and resamples them onto the polar grid through `projection.py`. The same
      script fetches `NAC_POLE_PSR_SOUTH_STRETCH_EQ`, the long-exposure mosaic of the
      insides of shadowed craters, which gave an independent check on the PSR result:
      91% of photographed shadow lands inside the computed mask, 99% within 2 km.
- [ ] Earth→Moon transit and lunar orbit camera stages
- [ ] Sun and Earth locators from the surface
- [ ] Progressive detail on zoom; tutorial overlay; explain toggle

The original list:

- Three camera stages: Earth→Moon transit, lunar orbit, surface view
- Free camera; Sun and Earth locators from the surface
- Progressive detail on zoom
- Tutorial overlay with a skip button
- Explain toggle and details panel

### Stage 5 — Polish
Accessibility, security review, tests, deployment, README. Written by hand, checked
with `unslop`, because the AI-generated look is the thing to avoid.

### Stage 6 — Optional
News feed pinned to map locations. Only if stages 0–5 are genuinely finished.

## Scope rules

- Nothing from a later stage starts before the earlier ones work.
- Every claim in the README is checkable or cited.
- Prior work is credited, not quietly absorbed.
