# Data sources

Every source below was found via web search and **not yet verified by downloading**.
Stage 0 of the plan exists to check each one. Treat the coverage figures as claims
until confirmed from the files themselves.

## NASA — Lunar Reconnaissance Orbiter

| Product | What it gives | Access |
|---|---|---|
| **LOLA** | Laser altimetry → elevation, slope, roughness | [PDS Geosciences](https://pds-geosciences.wustl.edu/missions/lro/lola.htm), [ODE](https://ode.rsl.wustl.edu/) |
| **Diviner rock abundance** | Fraction of pixel covered by rocks >0.5 m | [UCLA Dataverse](https://dataverse.ucla.edu/dataset.xhtml?persistentId=doi%3A10.25346%2FS6%2FLFAVXU) (~302 MB, 128 px/deg) |
| **LROC NAC** | ~0.5 m/px images | ASU LROC, [PDS Imaging Node](https://pds-geosciences.wustl.edu/missions/lro/) |

**Critical unknown:** Diviner rock abundance is reported as covering 70°S–70°N
(one source said 80°). The Artemis candidate regions sit closer to the pole. The
exact cut-off determines how far the model must extrapolate — confirm it first.

## ISRO — Chandrayaan-2 and 3

**Verified in browser, 2026-12-27.**

Portal: <https://data.issdc.gov.in/> → Moon → Chandrayaan-2. Three routes:

1. **Data Directory List** — all nine payloads, browsable
2. **PRADAN** — now restricted: "Service is applicable for PI/POC and Proposers"
3. **MapBrowse** (<https://chmapbrowse.issdc.gov.in/>) — the imaging download app

**Registration is required.** MapBrowse states: "Users are required to register and
login for Chandrayaan-2 Orbiter imaging payload data download." Free, but an account
is needed for TMC, IIRS, OHRC and DFSAR — i.e. every instrument this project wants.

Also published: a **metadata JSON** for searching, and **SPICE kernels** — the latter
work directly with `spiceypy`, already installed.

### Instrument specifications (from ISSDC, verified)

| Instrument | Specification | Why it matters here |
|---|---|---|
| **OHRC** | **28 cm/px**, 3 km swath | Sharper than LROC NAC (~50 cm) — direct comparison |
| **TMC-2** | 5 m/px, 20 km swath, 0.5–0.8 µm | Stereo elevation, independent check on LOLA |
| **IIRS** | 80 m spatial, ~20 nm spectral, 0.8–5.0 µm | Minerals and hydroxyl |
| **DFSAR** | Stripmap, 10 km swath, 2–75 m slant range | L- and S-band; polar ice and subsurface |

**Chandrayaan-3** landed near 69.4°S — usable as a ground-truth point.

### Licence — read before designing the architecture

ISRO data is **not** public domain, unlike NASA's. Exact wording from the ISSDC
Chandrayaan-2 page:

- "CH-2 data sharing is open and free of charge for **non-profit scientific use**."
- "**The users do not have the right to copy, lease or loan the satellite data
  without the prior permission of ISRO/DOS.**"
- "Ownership and copyright of the data lie with ISRO... it should not be used for any
  commercial purposes."
- "Commercial use is defined as that involving the sale or resale of data, **as well
  as data derived therefrom**."
- "Any print of the data/data products supplied by ISRO should carry the mark
  **© reserved ISRO** in legible letters."

Required acknowledgement when publishing — mention "Chandrayaan-II" in the abstract,
and include:

> "We acknowledge the use of data from the Chandrayaan-II, second lunar mission of the
> Indian Space Research Organisation (ISRO), archived at the Indian Space Science Data
> Centre (ISSDC)."

**Consequence for this project:** serving ISRO imagery from a public website is
plausibly "copying" and needs prior permission. Design for it:

- Public site ships NASA data and model outputs only.
- ISRO comparison runs **locally**, against data the user downloads with their own
  account.
- Ask before publishing any ISRO-derived view: `issdc[at]istrac.gov.in`.
- Never monetise, and carry the © mark on any ISRO-derived figure.

This is a plain reading of the stated terms, not legal advice. When in doubt, ask
ISSDC — they publish a contact address for exactly this.

## Supporting catalogues

- **IAU/USGS Gazetteer of Planetary Nomenclature** — official feature names
  ([search](https://planetarynames.wr.usgs.gov/SearchResults?Target=16_Moon&Feature+Type=9_Crater%2C+craters)).
  Over 9,000 approved lunar names as of 2013. Includes rejected names, flagged as such.
- **Robbins crater database** —
  [USGS Astropedia](https://astrogeology.usgs.gov/search/map/moon_crater_database_v1_robbins),
  ~92 MB. Sources disagree on the crater count (1.3 M vs 384 k vs 2 M) — check the CSV.
- **Global boulder map** (Aussel et al. 2025) —
  [Zenodo](https://zenodo.org/records/15520275). Covers 60°S–60°N only.
- **Artemis III candidate regions** — nine as of NASA's October 2024 update:
  Peak near Cabeus B, Haworth, Malapert Massif, Mons Mouton Plateau, Mons Mouton,
  Nobile Rim 1, Nobile Rim 2, de Gerlache Rim 2, Slater Plain. Verify against
  nasa.gov for later revisions.

## Prior work to cite, not absorb

Existing landing-site navigators — study the UX, credit them, copy no code:

- [Lunar-Landing-Site-Navigator](https://github.com/MichalSzaumkesel/Lunar-Landing-Site-Navigator)
- [lunar-landing-site-navigator](https://github.com/EngHlaa46/lunar-landing-site-navigator) (MIT)
- [MoonSite](https://github.com/K4zzu/MoonSite)
- [Lunar Insight](https://github.com/lunar-insight) (MPL-2.0)

Published ML work on the same problem:

- Aussel et al. 2025, *JGR Planets* — global boulder map via deep learning
- [BoulderNet / rock abundance extrapolation](https://agupubs.onlinelibrary.wiley.com/doi/full/10.1029/2024JE008769), 2026
- [LunarFM](https://arxiv.org/html/2607.22408) — lunar foundation model. Warns that
  Diviner rock abundance reconstructions can simply track temperature inputs.
- [SomBench](https://arxiv.org/pdf/2609.13277) — lunar ML benchmark
- [MCDM landing site evaluation](https://arxiv.org/pdf/2406.19863) — 1,247 sites assessed
