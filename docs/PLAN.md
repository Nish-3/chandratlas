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
- [ ] Download the Diviner rock abundance map; confirm its real latitude coverage
- [x] Confirm ISRO data access route and licence terms (done 2026-12-27 — see
      `DATA_SOURCES.md`; PRADAN is PI/POC-only, use MapBrowse)
- [ ] Register at <https://chmapbrowse.issdc.gov.in/>; download one OHRC or DFSAR product

**Kill criterion:** if ISRO data cannot be obtained, the comparison angle dies and
the project needs rethinking. Find out now, not in month three.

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

**Blocked, 2026-12-29:** both remaining items need the USGS Gazetteer of Planetary
Nomenclature, and `planetarynames.wr.usgs.gov` is serving an expired TLS certificate
(`SEC_E_CERT_EXPIRED`). The names are only mirrored elsewhere as unofficial
compilations. Nothing goes on the map from a source that cannot be verified; retry the
host, or write to USGS.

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
Only now the parts you liked:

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
