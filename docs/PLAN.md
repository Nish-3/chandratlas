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
