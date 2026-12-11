# beau-finopsorg design system (bf), v1.0

This is the visual system for public pages in the `beau-finopsorg` GitHub repos. Hand this file to any agent or contributor who builds or restyles one of those pages. Everything here is used by the live focus-tools homepage, so if this file and `bf.css` disagree, `bf.css` wins.

- Live reference: https://beau-finopsorg.github.io/focus-tools/ (a real page)
- Component template: https://beau-finopsorg.github.io/focus-tools/design/ (every component on one page)
- Source: `design/bf.css`, `design/bf.js`, `design/index.html` in https://github.com/beau-finopsorg/focus-tools

## 1. Rules that are not optional

1. **Unofficial notice on every page.** Put a `.bf-notice` bar before the nav, and repeat the statement in the footer. Use this text, adjusted only for the project name:
   > **Unofficial community project.** A personal and community project by Beau Nelford, FOCUS Technical Community Architect, acting in a personal and community capacity. Not an official FOCUS, FinOps Foundation, or Linux Foundation publication. If a tool and the specification disagree, the specification is right.
2. **No official branding.** Do not use the FOCUS, FinOps Foundation, or Linux Foundation logos, marks, or trademark symbols, and do not imitate their palettes. In particular, avoid FOCUS purple `#BD3BFD`, blue `#0080AF`, orange `#FF6B00`, green `#00C693`, yellow `#FFB700`, and slate `#2B3F50` as brand colors. The bf palette is graphite, paper, and signal lime. Names such as "FOCUS" may appear in text when they describe what a tool does.
3. **Real imagery only.** Images are screenshots of the actual tools, cropped to remove third-party logos. No stock photos, no AI-generated art presented as product, no fake UI.
4. **Accurate claims.** Every number on a page (versions, column counts, dates) must be checked against its source before publishing.
5. **Accessible by default.** Text contrast of at least 4.5:1, visible focus, a skip link, real headings in order, `alt` text that says what the image shows, and nothing that only works with a mouse.
6. **Motion is optional.** Every effect must degrade to a still, complete page under `prefers-reduced-motion: reduce` or with JavaScript off. `bf.css` and `bf.js` already do this; do not add motion that bypasses them.

## 2. Adopt it

Copy `bf.css` and `bf.js` into the repo (for example `design/`), then start from `design/index.html`. Vendor the files rather than hot-linking them from focus-tools, so one repo's change cannot break another's page. Keep the version comment at the top of each file.

Every page's `<head>` needs these three lines, in this order:

```html
<script>document.documentElement.classList.add('bf-js')</script>
<link rel="stylesheet" href="design/bf.css">
<script src="design/bf.js" defer></script>
```

The first line lets reveal animations hide content only when JavaScript is running. There are no web fonts, frameworks, or build steps.

## 3. Page anatomy

Pages alternate dark and light full-width sections, the way a product launch page does. A typical page:

1. `a.bf-skip`, then `aside.bf-notice` (required)
2. `header.bf-nav` with `.bf-wordmark` and up to five links (`li.bf-keep` stays visible on phones)
3. Hero: `section.bf-dark.bf-hero`, with an optional `canvas[data-bf-field]` background
4. Proof: `section.bf-dark.bf-section--tight` with `.bf-stats`
5. One section per tool or idea, alternating `.bf-light`, `.bf-alt`, and `.bf-dark`. Each opens with eyebrow, headline, lede, and actions, then shows a product shot
6. Details: `.bf-bento` tiles
7. Closing call to action, dark
8. `footer.bf-footer` with the unofficial statement, licenses, and links

Every section needs exactly one theme class: `.bf-dark`, `.bf-light`, or `.bf-alt`. Components read theme variables (`--bf-fg`, `--bf-fg-2`, `--bf-line`, `--bf-card`, `--bf-accent-fg`), so the same markup works on any theme.

## 4. Tokens

| Token | Value | Use |
|---|---|---|
| `--bf-black` | `#0a0a0b` | Dark section background |
| `--bf-night` | `#121316` | Notice bar, dark tiles |
| `--bf-graphite` | `#1c1d21` | Cards on dark |
| `--bf-paper` | `#fbfbfa` | Light section background |
| `--bf-mist` | `#f2f2ef` | Alternate light background, footer |
| `--bf-ink` / `--bf-ink-2` | `#18181b` / `#55555c` | Text and secondary text on light |
| `--bf-snow` / `--bf-snow-2` | `#f5f5f4` / `#a3a3a8` | Text and secondary text on dark |
| `--bf-signal` | `#c5f24a` | The accent on dark: primary buttons, eyebrows, focus rings |
| `--bf-moss` | `#3b6a00` | The accent on light: links, eyebrows (passes AA on paper) |
| `--bf-ok` / `--bf-warn` / `--bf-bad` | `#2f9e6b` / `#c98a12` / `#d1493f` | Status only, never decoration |

Use one accent per view. Never put lime text on a light background; use moss there. Primary buttons are lime on dark sections and ink on light sections, which the theme variables handle.

Type is the system stack (SF Pro on Apple devices, Segoe UI or Roboto elsewhere) and `ui-monospace` for code and identifiers.

| Class | Size | Use |
|---|---|---|
| `.bf-display` | 48 to 116 px | The hero headline only, once per page |
| `.bf-h1` | 40 to 80 px | Section headlines |
| `.bf-h2` | 32 to 56 px | Subsection headlines |
| `.bf-h3` | 22 to 28 px | Tile and card titles |
| `.bf-lede` | 18 to 24 px | One or two sentences under a headline |
| `.bf-eyebrow` | 15 to 18 px | Short label above a headline, in the accent color |

Headlines are tight (negative letter spacing, line height near 1) and short. Prefer two or three short lines broken with `<br>` over one long line. Use `.bf-sheen` on at most one hero phrase.

Spacing: `--bf-gutter` (16 to 40 px) on the sides, `--bf-section` (88 to 180 px) between sections, `--bf-wide` 1240 px maximum content width, `--bf-text` 760 px for reading. Radii: 10, 18, 28 px.

## 5. Components

Each snippet assumes it sits inside a themed section and `.bf-wrap`.

**Section intro**
```html
<div class="bf-center">
  <span class="bf-eyebrow" data-bf-reveal>Spec compare</span>
  <h2 class="bf-h1" data-bf-reveal>See exactly<br>what changed.</h2>
  <p class="bf-lede" data-bf-reveal>One or two sentences that say what the tool does.</p>
  <div class="bf-actions" data-bf-reveal>
    <a class="bf-btn" href="...">Primary action</a>
    <a class="bf-link" href="...">Secondary action</a>
  </div>
</div>
```

**Buttons:** `.bf-btn` (primary pill), `.bf-btn--ghost` (outlined), `.bf-btn--sm`, and `.bf-link` (text link with a chevron). Use one primary button per section.

**Stats:** `ul.bf-stats > li > b + span`. Use three or four numbers, each with a plain-language label.

**Product shot:** `div.bf-frame > img`. Always set `width` and `height` on the image, and `loading="lazy"` below the fold. Wrap it in `.bf-grow[data-bf-scrub]` (scales up as it arrives) or `.bf-tilt[data-bf-scrub]` (stands up as it arrives). Add `p.bf-caption` for limits or context.

**Bento:** `div.bf-bento > article.bf-tile`. Tiles span half the row by default; add `.bf-tile--wide` (full row), `.bf-tile--third`, or `.bf-tile--tall` (two rows). Add `.bf-dark` to a tile for contrast. Put a cropped screenshot in `.bf-tile__bleed` to run it off the tile's bottom edge.

**Chips:** `ul.bf-chips > li > a.bf-chip`, with an optional `span.bf-dot` and `small` for the file type. Use them for downloads and version lists.

**Cards:** `ul.bf-cards > li > a.bf-card > b + span`. Use them for link lists of three or more items.

**Callout:** `div.bf-callout > span.bf-badge + p`. Use it for one dated announcement at a time.

**Wordmark:** `a.bf-wordmark` holding an inline SVG mark, the repo name, and `<span>unofficial</span>`. The mark is a lime rounded square with three ink bars. Keep "unofficial" in the wordmark.

## 6. Motion

`bf.js` turns attributes into scroll-linked CSS variables. CSS does the movement, so every effect has a still fallback.

| Attribute | Effect |
|---|---|
| `data-bf-reveal` | Fades up once on entering the viewport. Stagger with `style="--bf-delay:.08s"`. |
| `data-bf-scrub` | Writes `--bf-p` from 0 (entering at the bottom) to 1 (leaving the top). Pair with `.bf-grow` or `.bf-tilt`. |
| `data-bf-parallax` | Drifts against the scroll. Set the strength with `style="--bf-speed:.2"` (0.1 to 0.4). |
| `data-bf-pin` | A tall track (`--bf-pin-length`, default 260vh) whose `.bf-pin__stage` sticks while `--bf-p` runs 0 to 1. |
| `data-bf-pan` | Inside a pin, slides a wide image (or `.bf-pan__track`) fully across. Add `.bf-progress > i` for a progress bar. |
| `canvas[data-bf-field]` | Hero background of drifting monospace words from `data-words="A,B,C"`. Use the project's own vocabulary, such as column names or commands. |

Limits: one pinned section per page, one hero field, and a parallax speed of 0.4 at most. Reveal headlines and shots, not body paragraphs. Under reduced motion, pins collapse to normal flow, pans become horizontally scrollable, and nothing moves.

## 7. Writing

- Headlines make one claim in a few words ("The whole specification. One sheet."). Ledes say plainly what the tool does and for whom.
- Use sentence case, Chicago style, and no em dashes.
- State limits next to the claim they limit, such as "Covers 1.0 through 1.4" under the spec compare shot.
- Don't use superlatives you can't prove, and don't imply endorsement by the FOCUS project or the FinOps Foundation.

## 8. Checklist before publishing

- [ ] Notice bar and footer statement present
- [ ] No official logos, marks, or FOCUS brand colors used as branding
- [ ] Every number and date checked against its source
- [ ] Screenshots are current and cropped of third-party logos
- [ ] Images have `width`, `height`, and descriptive `alt`
- [ ] Checked at 390 px and 1440 px with no horizontal scroll
- [ ] Checked with reduced motion on and with JavaScript off
- [ ] Keyboard: skip link first, visible focus on every link and button
- [ ] No console errors
