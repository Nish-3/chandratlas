# Design

Derived from the shipped page, not from intentions: every value below was read out of
`docs/assets/sheet.css` and `docs/index.html` after the finish review.

## The world

A published lunar map sheet. Plates with their explanation keyed in the margin beside
them, booktabs rules on every table, a numbered correction ledger carrying a change bar,
and a credit block at the foot. It refuses the dark-space product page the category
ships — star field, glowing hero metric, feature-card row — and equally refuses the white
LaTeX preprint that is its obvious opposite. The idea the sheet owns: the wrong answers
stay on it, at full size and full contrast, because the correction record is the evidence.

Mode: Read. The reader came to find out whether a number is trustworthy.

## Colour

Dark is fixed, not switched on `prefers-color-scheme`. The two plates are rendered on a
`#101418` ground; a light sheet would fight them. The page ground sits one notch below the
plates so each figure reads as pasted onto the sheet.

| Token | Value | Job |
|---|---|---|
| `--ink` | `#0c1014` | the sheet |
| `--ink-up` | `#11161b` | inline code ground |
| `--bone` | `#c9d1d8` | running text, 12.2:1 |
| `--bone-lit` | `#e4e9ed` | emphasis, headings, the statement |
| `--bone-dim` | `#9aa4ad` | captions, notes, secondary, 7.4:1 |
| `--slate` | `#828c96` | small-caps labels and rail marks, 5.6:1 |
| `--rule` | `#232a31` | hairlines inside a group, the rail rule |
| `--rule-lit` | `#3b444e` | hairlines that open and close a group |
| `--psr` | `#e85fd0` | **permanently shadowed quantities only**, 6.3:1 |
| `--terrain` | `#efa743` | **terrain and slope quantities only**, 9.3:1 |

Two accents, no more. Each is lifted from one of the plates and each holds exactly one
job, so colour on this page is information rather than decoration. Magenta is the PSR
overlay colour from Plate 1 and appears only on `19,535 km²` in the statement, the
chandratlas row of Table 1, the settled row of Table 2, the Plate 1 legend swatch, and
the change bar. Amber is the magma slope ramp from Plate 2 and appears only on the five
terrain figures in §2. Links take no accent: bone text with a `--rule-lit` hairline
underline that lights to `currentColor` on hover.

Browser surfaces are themed from the palette: selection `rgba(232,95,208,.28)`, caret and
`accent-color` magenta, `scrollbar-color: var(--rule-lit) var(--ink)`, focus ring a 2px
`--bone-lit` outline at 3px offset, `text-underline-offset: .18em`.

## Type

Two families, both self-hosted as woff2 in `docs/assets/fonts/`, latin and latin-ext
subsets scoped by `unicode-range` so only the three latin files are ever fetched.

- **Archivo** (variable, 400–700) carries the frame: wordmark, product-label line, margin
  rail, section heads, every table, the spec list, captions and legends. Always
  `font-variant-numeric: tabular-nums lining-nums` on figures.
- **Literata** (variable, 400–700, plus italic) carries the reading column and journal
  titles in italic. Chosen over a finer-contrast text serif because its low stroke
  contrast holds up on a dark ground.
- `ui-monospace` appears twice, for a shell command and a filename. Nowhere else: no
  monospace as a technical costume.

| Role | Setting |
|---|---|
| Statement (`.lede`) | Literata 400, `clamp(1.4rem, 1.02rem + 1.3vw, 2.05rem)`/1.36, max 34ch |
| Wordmark | Archivo 600, `clamp(1.4rem, 1.1rem + .9vw, 1.75rem)`, `-0.018em` |
| Section head (h2) | Archivo 600, `clamp(1.25rem, 1.08rem + .55vw, 1.5rem)`/1.22, `-0.016em` |
| Sub-head (h3) | Archivo 600, 1.0625rem/1.35 |
| Body | Literata 400, 1.0625rem/1.68, measure 35rem, 73ch median |
| Table | Archivo 400, 0.9375rem/1.45, tabular |
| Ledger value | Archivo, 1.5rem/1.1 at ≥621px — display scale, so the fall reads |
| Small-caps label (`--label`) | Archivo 500, 0.6875rem/1.4, `0.13em`, uppercase |
| Caption, legend | Archivo 400, 0.875rem / 0.8125rem |

URLs carry `.url`, which drops `text-transform` — a path a reader might type is never
case-transformed.

## Grid

One named-line grid, repeated on the masthead, every section and the footer, so the
columns line up down the whole page without a wrapper.

```
[full-start] minmax(gutter,1fr)
[rail-start] 10.5rem          /* --rail */
[col-start]  minmax(0, 35rem) /* --col, ~73ch median for Literata at 17px */
[col-end]    21rem            /* --aside */
[aside-end]  minmax(gutter,1fr) [full-end]
```

`--gutter: clamp(1.25rem, 4.5vw, 3.5rem)`. Placement classes: default `col-start/col-end`;
`.rail`, `.aside`, `.wide` (col→aside-end), `.span-all` (rail→aside-end), `.bleed`
(full-start→full-end).

- **≤1140px** the aside collapses to 0, the rail narrows to 9rem, `.aside` folds into the
  column and the reading measure stays capped at `--col`.
- **≤760px** the rail collapses to 0 and rail marks become an inline, hairline-ruled line
  above their section.
- **≤620px** table headers may wrap; **≤420px** cell padding tightens.

Verified at 320, 360, 414, 480, 560, 620, 640, 700, 768, 900, 1024, 1139, 1141, 1280 and
1920: no document-level horizontal overflow at any of them.

## Components

Everything is a rule. No cards, no boxes, no rounded corners, no shadows anywhere on the
page.

- **Rail rule.** A 1px `--rule` hairline at the rail's right edge, drawn as
  `main > section::before` so it runs continuously through section padding from the
  masthead hairline to the colophon rule, where it stops rather than running off the
  sheet. Set one rem inside the column line so it has optical clearance on both sides,
  and nothing on the page crosses it. Off below 760px and in print.
- **Tables.** Booktabs: `--rule-lit` above the header and below the last row, `--rule`
  between rows, no vertical rules, no zebra. Numeric columns right-aligned, tabular, with
  `padding-left` rather than `padding-right` so columns separate.
- **Change bar.** A 1px magenta rule in the left gutter of the correction ledger — the
  revision bar a technical document puts beside a passage that changed.
- **Spec list.** A `<dl>` of rule-separated rows, label in small caps left, amber tabular
  value right.
- **Plate.** `<figure>` → bordered `.plate-frame` (overflow-x auto, `min-width: 40rem` so
  two panels stay legible, hairline lightens to `--bone-dim` on hover or focus-within,
  the image never dims) → `.plate-foot`, a two-column grid putting the caption under the
  plate and a keyed legend in the margin, both landing on the page's own grid lines.
- **Note.** Hairline above and below, a small-caps label, no ground and no inset.
- **Icon.** One: an authored SVG diagonal arrow at 1.4 stroke, in a `<symbol>`, used for
  every external link. No glyphs or emoji standing in for icons.

## Motion

One authored moment on the whole page. The change bar beside Table 2 draws downward once
as the ledger enters view: `scaleY(0) → 1`, 1100 ms, `cubic-bezier(.16, 1, .3, 1)`. The
table is readable without it; with JavaScript off the bar is simply present, and
`prefers-reduced-motion: reduce` shows it already drawn. Everything else is a 140–160 ms
ease-out on link colour and the plate frame.

## JavaScript

`docs/assets/sheet.js`, 60 lines, no dependencies, two jobs that CSS cannot do: fire the
change bar through an `IntersectionObserver`, and give a plate or table a `tabindex`,
`role="group"`, `aria-label` and an `is-scrollable` class **only while it actually
overflows**, so sideways scrolling is reachable from the keyboard and no viewport gets a
tab stop it does not need. An inline script in `<head>` sets `.js` on `<html>` so the
no-JS state is the complete one.

## Accessibility

WCAG AA holds at 1440, 834, 390 and 360 with no element below 4.5:1 (3:1 for large text).
`<main>` landmark, named contents `<nav>`, heading outline h1→h2→h3 with no skips, no
duplicate ids, `scope` on every table header, descriptive alt on both plates, keyboard
tab order matching reading order, and a `@media (forced-colors: active)` block that keeps
the headline underline, the change bar and the colour-key swatch alive in Windows high
contrast. A print stylesheet inverts to ink on white and drops the chrome.
