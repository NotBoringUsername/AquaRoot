# AquaRoot — Design Direction: "Scientific Modern Minimalism"

Source: three health-dashboard references (pastel glass dashboard, lime-and-beige heart-rate app,
mint/sky mobile tiles). Wireframe: `docs/design_wireframe.png` (General Solver, desktop).

**Precedence:** this file overrides SPEC section 5.4 (palette) and any other *visual* styling.
Behaviour, data, statuses, tests and layout contracts in `docs/SPEC.md` are unchanged.
Water theme stays; the look becomes calm, spacious and instrument-like.

## 1. What we take from the references, and what we leave

| Seen in the references | AquaRoot uses | Left out |
|---|---|---|
| Large rounded cards on a soft off-white canvas | Cards radius 24 px on a cool off-white page | Heavy shadows, borders |
| Tinted tiles (mint, sky, lime) holding one number | Four result tiles; the **Root** tile is the lime hero | More than one lime element per screen |
| Oversized numerals with tiny unit/label | Values in a monospace face, label above in muted small text | Decorative icons beside every value |
| Smooth line charts, one highlighted point with a tooltip bubble | Function plot with a dark bubble "x = 0.739085" at the root and a lime vertical band | Spline smoothing (see section 5) |
| Pill chips and a segmented control (All / Hourly / Daily) | Preset chips under the heading; segmented control "Function / Convergence / Table" | Chips that do nothing |
| Stats row with hairline dividers (Average / Min / Max) | "Final step / Relative error / Stopping rule" under the graph | — |
| Black pill buttons | Navy pill "Solve" button | — |
| Frosted glass, 3D brain, gradients, avatars | Nothing | All of it. It adds noise and hurts contrast |

## 2. Design tokens

### Colour (all text pairs pass WCAG AA; ratios computed)
| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--bg` | `#F3F7F7` | Page background | ink on bg 11.0 : 1 |
| `--card` | `#FFFFFF` | Cards, table | ink on card 11.9 : 1 |
| `--ink` | `#083D48` | Text, primary button, graph line | white on ink 11.9 : 1 |
| `--muted` | `#5A6A70` | Labels, captions, axis text | on card 5.6 : 1 |
| `--teal` | `#087E8B` | Links, active states, iterate markers | on card 4.8 : 1 |
| `--aqua` | `#48B9CC` | Tangent lines, accents. **Never as text.** | — |
| `--tile-aqua` | `#DCF1F5` | Status tile | ink on tile 10.1 : 1 |
| `--tile-mint` | `#E2F5E8` | Updates tile | ink on tile 10.4 : 1 |
| `--lime` | `#D6F25B` | **Hero only**: Root tile, root band, "Converged" text on navy | ink on lime 9.4 : 1 |
| `--hairline` | `#DCE6E8` | Dividers, gridlines | decorative |
| `--warn-bg / --warn-tx` | `#FFF1CC / #7A4B00` | Not converged, zero derivative, diverging | 6.6 : 1 |
| `--err-bg / --err-tx` | `#FDE4E1 / #9B1C14` | Invalid input, domain error | 6.8 : 1 |
| `--ok-tx` | `#14633A` on `--tile-mint` | Converged text on light surfaces | 6.4 : 1 |

Rules: lime and aqua are fills or lines only, never text on white. Status is always colour **plus** a
word and an icon character (✓ ! ✕). One lime element per view at most (the hero Root tile; on
non-converged runs the Root tile turns neutral white and shows "—").

### Type (system fonts only, no webfont downloads)
- UI: `"Inter", "Segoe UI", system-ui, -apple-system, Roboto, sans-serif`
- Numbers, f(x) input, table, code: `ui-monospace, "JetBrains Mono", "Cascadia Mono", Consolas, monospace`
  with `font-variant-numeric: tabular-nums`.
- Scale: page heading 32/36 px bold; card title 16 px semibold; tile value 28–32 px bold mono;
  body 14–15 px; labels and captions 12 px, muted. Sentence case everywhere, no all-caps.

### Shape, space, depth
- Radius: cards 24 px, tiles 20 px, inputs 14 px, pills 999 px.
- Spacing scale 4 / 8 / 12 / 16 / 24 / 32. Card padding 24. Gap between cards 16.
- Shadow: `0 1px 2px rgba(8,61,72,.06), 0 8px 24px rgba(8,61,72,.05)`. No borders on cards.
- Motion: none beyond Streamlit defaults. No animated gradients.

## 3. Components

1. **Navigation.** Streamlit sidebar, white, slim. Pill-styled items; active item filled navy with
   white text. A small "AquaRoot" wordmark at the top. (A true icon rail is not required.)
2. **Page header.** Small muted breadcrumb ("General Solver"), then a 32 px heading in plain
   language: General Solver "Where does f(x) = 0?"; Wastewater "When is the water clean enough?";
   Pollutant Decay "How long until it fades?"; River "How far downstream?".
3. **Preset chips** (`st.pills` or a row of buttons): the six presets from SPEC 5.2. Selected chip
   is navy with white text; others white with a hairline border.
4. **Inputs card.** White card, title "Inputs". Labels above fields in muted 12 px. Fields are
   `--bg` filled with 14 px radius, no visible border; the f(x) field uses the mono font.
   Advanced items (derivative override, restrict-to-window) in an expander. Navy pill **Solve** button
   full width at the bottom; secondary text button "Reset".
5. **Result tiles** (row of four, equal height): Status (tint aqua, navy pill chip with lime text for
   converged, warn/err tints otherwise), **Root** (lime hero, 30 px mono), Updates (mint), Residual
   (white). Labels 12 px muted above the value.
6. **Graph card.** Title "Function and tangent steps" (model pages: "Concentration over time").
   Top-right segmented control: **Function | Convergence | Table**. Below the chart a stats row of three
   values separated by hairline vertical dividers: final step, relative error %, stopping rule.
   Caption under it in muted 12 px: "Fig. 1  f(x) = …, x₀ = …" (use `st.caption`, not HTML).
7. **Iteration table.** In the Table view and also below the graph card on wide screens. No zebra,
   hairline row dividers, mono tabular numerals right-aligned, header row muted 12 px. The final row
   gets a `--tile-mint` background; for converged runs its x_{n+1} cell is bold.
8. **Conclusion card.** Plain-language sentence at 16 px. Warning/error messages use the warn/err
   tints with an icon character and a one-line fix tip.
9. **Method card** (How to use page and an expander on solver pages): the update rule via
   `st.latex(r"x_{n+1}=x_n-\frac{f(x_n)}{f'(x_n)}")`, three-sentence explanation.
10. **Assumptions banner** (model pages): `--tile-aqua` strip, 13 px, always visible.

## 4. Layout rules
- Desktop: inputs card on the left (about 30% width), results on the right (tiles, then graph card).
  Tablet and phone: single column in this order: heading, chips, inputs, tiles, graph, table, conclusion.
- Tiles wrap to 2 × 2 below about 700 px. Tables scroll inside their own container.
- Maximum content width about 1200 px, centred on very wide screens.
- Stale results: dim the tiles and graph to 50% opacity and show the amber "Inputs changed — press
  Solve" strip above them.

## 5. Plotly style (function_figure and concentration_figure)
- Template: transparent paper and plot backgrounds; font = the UI stack, 12 px, colour `--muted`.
- Gridlines: horizontal only, `--hairline`, 1 px. No vertical gridlines, no zero-line box, no mode bar
  (`displayModeBar=False`), no chart border.
- f(x) curve: `--ink`, 2.5 px, **linear** interpolation over 1000 samples. Do **not** use
  `line_shape="spline"` on f(x): smoothing can invent curvature near asymptotes and discontinuities.
  The curve looks smooth because of the sample density.
- Zero line: dashed `--muted`, 1 px. Tangent segments: `--aqua`, 1.5 px. Vertical drops: dotted
  `--hairline`-dark (`#9FB3B8`). Iterates: hollow circles with `--teal` outline, numbered labels in
  `--teal`, 11 px.
- Root: hollow circle (white fill, `--ink` outline 2 px) plus a lime band (`--lime`, 8 px wide,
  from the axis to the zero line) and a dark rounded annotation "x = {fmt(root)}" (white text on
  `--ink`). For non-converged runs the last iterate is a hollow diamond with the label "last
  approximation", never the root styling.
- Concentration plot: C(x) line `--ink` with a very light area fill below (`rgba(72,185,204,.12)`),
  target as a dashed `--teal` horizontal line labelled "Target {T} mg/L", root marker as above.
  Area fill is only for concentration plots, never for f(x).
- Convergence view: error `|x_{n+1} − x_n|` and residual vs n on a log y-axis, markers plus thin
  lines, legend inline at the top, only shown when there are 2 or more rows.
- Hover: compact tooltip, mono font. Use shapes as well as colours (circle = iterate, diamond =
  candidate, ring = root) for colour-blind safety.

## 6. Streamlit implementation notes
- Theme via `.streamlit/config.toml` (`base = "light"`, primary `#083D48`, background `#F3F7F7`,
  secondary background `#FFFFFF`, text `#083D48`). Check the installed Streamlit version's theme
  options before using any key not listed here.
- Use native widgets wherever possible: `st.container(border=True)` for cards, `st.pills`,
  `st.segmented_control`, `st.tabs`, `st.metric`-like custom tiles. Confirm each exists in the pinned
  Streamlit version; if one is missing, fall back to `st.radio(horizontal=True)` or buttons and say so
  in the report.
- Put all CSS in one string constant in `ui/theme.py` (new file), injected once with
  `st.markdown(CSS, unsafe_allow_html=True)`. Keep it under about 150 lines. Prefer stable hooks
  (`st.container(key="...")` classes, `.st-key-...`) over generated class names. Streamlit's internal
  `data-testid` selectors can change between versions, so keep them few and commented.
- Result tiles are built by a helper `ui/theme.tile(label, value, kind)` that returns static HTML.
  Only **numbers formatted by `fmt`, fixed status words and fixed labels** may enter that HTML, escaped
  with `html.escape`. The user's f(x) text, derivative text and error messages go through `st.code`,
  `st.text` or `st.caption`, never through HTML. (This keeps AGENTS.md rule 6 and the security tests intact.)
- Do not add dependencies or load fonts, scripts or images from the network.

## 7. Do and don't
**Do:** leave generous whitespace; show one idea per card; keep labels muted and values dark;
keep every number in mono; let the lime Root tile be the only loud thing on screen.
**Don't:** add gradients, glass blur, 3D art, emojis in headings, more than one accent colour per
view, colour-only status, centred body paragraphs, or any decoration that does not carry data.

## 8. Acceptance checklist for any UI task
1. Matches `docs/design_wireframe.png` structure (heading, chips, inputs card, four tiles, graph card
   with segmented control and stats row).
2. Only the tokens in section 2 are used; no hard-coded stray colours.
3. Every status has a word and an icon character as well as a colour.
4. At 400 px width nothing forces horizontal page scroll.
5. Plots follow section 5 (no spline on f(x), no mode bar, root ring and lime band).
6. All earlier tests still pass; U1 UI tests unchanged in behaviour.
