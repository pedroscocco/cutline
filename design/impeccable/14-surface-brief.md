# Core flow surface brief

Scope: Home, Results, Route detail, Plan ahead, Blocked by peak, plus a brand panel.
Mode: Operate. Platform: android. Fidelity now: HTML board; the Expo build follows.
Audience, job and truth: see PRODUCT.md. Physical scene: a rider on a London pavement in
flat grey daylight or drizzle, one hand on the phone, the bike against their hip. That
scene sets a light default of very high contrast. A dark theme is designed for night.

## Direction contract

THESIS: A journey is one line, drawn to scale, and the line itself says whether the bike
may ride. It refuses the map-first planner with its search pill and stacked route cards.

OWN-WORLD: Cool pale ground, ink, and signal orange that means only "you, riding". One
reversed ink plate per screen holds the answer. Real line colours are small data. Archivo
condensed for numerals and titles, Roboto for everything else, tabular figures. Line form
is the component language: dots ride, solid is allowed, outline is space not guaranteed,
hatched is unconfirmed, a visible cut is not allowed.

STORY: The rider sees today's bike windows, says where, and reads how little they ride.
They believe it because the permission and its source sit on the train leg. If rules
block them, they see the way forward first and the reason beside it.

FIRST VIEWPORT: Home. An orange field holds the wordmark and today's Overground window
line with its two cuts and a Now marker. Saved places and recents sit below it. The
"Where to?" search bar and Now/Later control sit in the thumb zone. Results: a top app
bar, preference chips, a shared clock axis, the ink plate with a monumental riding
number and its line, compact rows on the same axis, the primary button at the bottom.

FORM: The cut line, candidate 7 of my ordered list. seed:5b42bd8d516a43f9. Signature
interaction: the chosen line swells into the plate, then turns 90 degrees into the
route's vertical spine (Material container transform; a cut when animations are off).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish
review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Implementation consequences

- Home's window line needs a new engine op, such as `bike_windows(line, date)`. Build
  the op first, per AGENTS.md.
- "Arrive by" is not an engine capability, so it is not on the board.
- Colour strategy: full palette with named roles, not grey plus one accent.

## Unresolved

- Final product name (PRODUCT.md: provisional).
