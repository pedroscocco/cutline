---
name: Cutline
description: A journey is one line drawn to scale, and the line itself says whether the bike may ride.
colors:
  signal-orange: "#FF5414"
  act-indigo: "#3F1AC4"
  on-act: "#FFFFFF"
  night-act: "#B7ABFF"
  on-night-act: "#101216"
  ride-dots: "#E04400"
  ride-dots-night: "#FF6A2E"
  ride-dots-night-plate: "#D43C00"
  ride-dots-light-plate: "#FF6A2E"
  ink: "#101216"
  ink-secondary: "#3A3F47"
  pale-steel: "#ECEFF2"
  surface: "#FFFFFF"
  rule: "#C3C9D0"
  on-plate-secondary: "#D6DADF"
  line-data-blue: "#2E6BB4"
  line-data-blue-plate: "#5F9FEC"
  night-ground: "#0F1114"
  night-surface: "#1B1E23"
  night-ink: "#F3F5F7"
  night-ink-secondary: "#BDC3CB"
  night-rule: "#383D45"
  night-line-data-blue: "#6AA7F0"
  map-ground: "#DDE2E7"
  night-map-ground: "#20242A"
typography:
  display:
    fontFamily: "Archivo, sans-serif"
    fontSize: "84px"
    fontWeight: 800
    lineHeight: 0.8
    letterSpacing: "-0.01em"
    fontFeature: "'tnum' 1"
    fontVariation: "'wdth' 70"
  headline:
    fontFamily: "Archivo, sans-serif"
    fontSize: "34px"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.01em"
    fontFeature: "'tnum' 1"
    fontVariation: "'wdth' 76"
  title:
    fontFamily: "Archivo, sans-serif"
    fontSize: "25px"
    fontWeight: 700
    lineHeight: 1.05
    fontFeature: "'tnum' 1"
    fontVariation: "'wdth' 80"
  body:
    fontFamily: "Roboto, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.3
    fontFeature: "'tnum' 1"
  body-strong:
    fontFamily: "Roboto, sans-serif"
    fontSize: "16px"
    fontWeight: 500
    lineHeight: 1.25
    fontFeature: "'tnum' 1"
  label:
    fontFamily: "Roboto, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.35
    fontFeature: "'tnum' 1"
rounded:
  xs: "2px"
  sm: "4px"
  md: "8px"
  lg: "18px"
  sheet: "28px"
  pill: "29px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "20px"
  gutter: "28px"
  touch: "48px"
components:
  button-primary:
    backgroundColor: "{colors.act-indigo}"
    textColor: "{colors.on-act}"
    typography: "{typography.body-strong}"
    rounded: "{rounded.pill}"
    height: "58px"
  button-start-ride:
    backgroundColor: "{colors.act-indigo}"
    textColor: "{colors.on-act}"
    typography: "{typography.body-strong}"
    rounded: "{rounded.pill}"
    height: "58px"
  chip:
    backgroundColor: "{colors.pale-steel}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    height: "40px"
  chip-selected:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.pale-steel}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    height: "40px"
  plate:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface}"
    rounded: "{rounded.lg}"
    padding: "14px 16px 16px"
  home-field:
    backgroundColor: "{colors.signal-orange}"
    textColor: "{colors.ink}"
  search-bar:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.headline}"
    rounded: "{rounded.pill}"
    height: "68px"
  permission-chip:
    backgroundColor: "{colors.line-data-blue}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
  bottom-sheet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sheet}"
    padding: "10px 20px 0"
---

# Design System: Cutline

## Overview

**Creative North Star: "The Cut Line"**

Every journey is one line drawn to scale on a shared clock, and bike permission is drawn into the line itself. The rider does not read a card that says "allowed"; they see dots where they ride, a solid bar where the train carries the bike, and a visible cut where it does not. The surface refuses the map-first planner: no search-pill-over-map, no stack of route cards. The answer arrives as one ink plate with a monumental number, and everything else is dense, ruled and quiet.

The ground is cool pale steel and the type is ink, chosen for a rider on a London pavement in flat grey daylight with one hand on the phone. Contrast is very high by default. A dark theme is designed for night and is a first-class scheme, not an inversion. Signal orange appears rarely and always means the same thing: you, riding. Material 3 governs structure, navigation and interaction; the brand expresses through its color roles, type scale, shape and motion.

**Key Characteristics:**
- One line per option, all options on one shared minute scale.
- Permission is carried by line form first, colour second.
- Exactly one reversed ink plate per screen, reserved for the answer.
- Dense ruled rows for alternatives and blocked options; no card stacks.
- Numerals and titles in condensed Archivo, everything else in Roboto, all figures tabular.

## Colors

A cool pale ground and ink, with two working colours: signal orange means "you, riding" and indigo means "you can act on this". Real transit line colours are small data, never decoration.

### Primary
- **Signal Orange** (#FF5414): the Home field and the brand mark's dots. It marks the rider and nothing else, and is never an action.
- **Act Indigo** (#3F1AC4, white label; night #B7ABFF, Ink label; #B7ABFF on the ink plate): every control: primary and Start ride buttons, selected chips and segments, the Plan-ahead thumb, links, and text selection.
- **Ride Dots** (#E04400): the dotted riding segments on light grounds, darkened from Signal Orange to hold contrast against pale steel and white.
- **Ride Dots on the Night Plate** (#D43C00): the same dots when the plate is the pale reversed panel in the dark theme. On the dark ground itself riding dots lift to #FF6A2E; on the light-theme ink plate they are #FF6A2E too.

### Neutral
- **Ink** (#101216): text and the answer plate.
- **Ink Secondary** (#3A3F47): supporting text, unselected chip outlines.
- **Pale Steel** (#ECEFF2): the app ground and the label colour on ink fills.
- **Surface White** (#FFFFFF): search bar, sheets, saved-place chips, the map's back button.
- **Rule Grey** (#C3C9D0): hairline dividers between rows, the station tick in the route spine.
- **On-Plate Secondary** (#D6DADF): supporting text on the ink plate.
- **Night Ground** (#0F1114), **Night Surface** (#1B1E23), **Night Ink** (#F3F5F7), **Night Ink Secondary** (#BDC3CB), **Night Rule** (#383D45): the dark scheme. In it the plate becomes Night Ink with ink text, so it stays the only reversed panel.
- **Map Ground** (#DDE2E7, night #20242A): the route screen's map strip only.

### Data
- **Line Data Blue** (#2E6BB4): the train-leg bar and the line chip on light grounds; #5F9FEC on the ink plate and #6AA7F0 on the night ground. It stands in for the real line colour of the service and is data, not brand. Other lines keep their own published colours at the same small size.

### Material 3 role mapping
| M3 role | Value |
|---|---|
| primary / on-primary | Act Indigo (#3F1AC4) / white; night #B7ABFF / Ink |
| secondary | Ink Secondary (#3A3F47); night Night Ink Secondary |
| tertiary (custom "ride") | Ride Dots (#E04400); night #FF6A2E |
| surface / on-surface | Surface White; night Night Surface; text in Ink / Night Ink |
| surface (ground) | Pale Steel; night Night Ground |
| outline / outline-variant | Ink Secondary / Rule Grey; night Night Rule |
| inverse-surface (the plate) | Ink (#101216) / on-plate White; night Night Ink / ink text |
| error | none defined in the build; "not allowed" is the cut form, not red |

Signal Orange sits outside the M3 primary role on purpose: it is a brand colour held as a custom "you, riding" role. Dynamic Color is not used, since colour here carries meaning; the static scheme is the fallback and the default.

### Named Rules
**The Indigo Means Touch Rule.** If it can be pressed or dragged and is selected or primary, it is indigo. Indigo never fills a plate, a status or a line.

**The Orange Means You Rule.** Signal orange marks the rider riding: ride dots and the Home field. It never fills a control, a warning, an error, a hover, or decoration.

**The Plate Is The Only Reversed Panel Rule.** Ink fills the plate. No other surface reverses against the ground.

**The Data Colour Rule.** Real transit line colours appear small and only as data about a service. They never become the accent or the brand.

**The Two Dots Rule.** Ride dots use #E04400 on light grounds and #D43C00 on the night plate. Do not reuse one value for both; the contrast was tuned per ground.

## Typography

**Display Font:** Archivo, condensed (variable width 62 to 125, used at roughly 70 to 88), with sans-serif fallback
**Body Font:** Roboto, the Android system face, with sans-serif fallback

**Character:** A condensed grotesque for numerals and titles gives the minutes a signage weight, set against the neutral system face that keeps controls and rules legible. All figures are tabular so times and minute counts align on the shared clock.

### Hierarchy
- **Display** (Archivo 800, width 70, 84px on the plate for riding and total at equal size; 58px on the Home field; 84px in the Plan sheet; 68px for Leave by on Route): the one monumental number or headline per screen.
- **Headline** (Archivo 800 or 700, width 76 to 80, 34px, 1 leading): per-option minute counts, sheet titles, the "Where to?" bar at 27px.
- **Title** (Archivo 700, width 80 to 88, 19 to 25px): plate unit label, blocked-reason line, panel headings.
- **Body** (Roboto 400, 16px, 1.3 leading): plate statements, permission text, row copy.
- **Body strong** (Roboto 500 or 600, 16px): station names, button labels.
- **Label** (Roboto 500, 14px): axis ticks, chip text, secondary lines, line chips. 14 is the smallest size anywhere; map all sizes to sp so they follow system font scale.

### Named Rules
**The Tabular Always Rule.** Tabular figures are on for the whole app, including Roboto. Times never shift width.

**The Fourteen Floor Rule.** Nothing is set below 14sp. Density comes from tighter rows, not smaller type.

**The Numbers Are Condensed Rule.** Numerals and headlines use Archivo condensed; running text and controls use Roboto. Do not set a sentence in Archivo.

## Layout

A single column on the phone, 390dp wide in the board. Content sits on a 28px gutter in the results list and 20px on Home and Route; the plate and chips use a 12px outer margin. The shared clock axis spans the full gutter width, and every line below it is positioned as a percentage of the same time range, so lines are comparable by eye. Rows are 48 to 58dp tall, ruled with 1px Rule Grey, with a minimum 48dp touch target. Home puts the orange field at the top and the thumb-zone dock (from-location, "Where to?" bar, Now or Later segment) at the bottom. The primary button pins 26px above the bottom edge. Edge-to-edge with window insets applies; on wider windows use a navigation rail rather than stretching the phone column.

## Elevation & Depth

Flat and tonal. Depth is conveyed by the ink plate against the pale ground, by white surfaces on pale steel, and by the bottom sheet over a 60% ink scrim (#10121699), not by shadows. The one shadow in the build is a soft `0 2px 6px #0003` under the floating back button on the map, which sits over imagery and needs separation there. The dark theme keeps the same tonal steps from Night Ground to Night Surface.

### Named Rules
**The Tonal Not Shadowed Rule.** Hierarchy comes from the plate, tonal surfaces and rules. A shadow is allowed only where a control floats over the map.

## Shapes

Mixed by role, always softly geometric. Chips are rounded rectangles (8px). The plate is 18px. Primary buttons, the search bar and the Now/Later segment are full pills (29px, 34px and 24px). The bottom sheet rounds its top corners at 28px. The permission chip is 4px. Line bars are nearly square (2px). The cut is a pair of parallel 3px bars skewed 18 degrees, the one diagonal in the system.

### The line form language (normative)
- **Dots** (an 8 to 10px grid of filled circles in Ride Dots): the rider rides.
- **Solid bar** (16px high on the plate, 12px in rows, 2px radius, in the service colour): bicycle carriage is allowed.
- **Outline** (the same bar with a 3px inset stroke, no fill): space is not guaranteed.
- **Hatched** (4px stripes at 135 degrees): carriage is unconfirmed or estimated.
- **A visible cut** (the skewed pair of bars): bicycle not allowed. The cut is drawn, never hidden; blocked options show the cut and the way forward beside it.

Each form always carries a text statement and its source beside it; form never stands alone.

## Components

### Buttons
- **Shape:** full pill (29px), 58dp tall, pinned bottom with a 12px side margin.
- **Primary:** Act Indigo fill, white label (night: #B7ABFF, Ink label), Roboto 600 at 16px, trailing arrow icon, one line. Results has none: its cards are the actions.
- **Start ride:** same treatment as Primary, with an open-in-new icon. It hands off to Google Maps.
- **Hover / Focus:** use Material state layers over the fill; do not add a new colour.

### Chips and segments
- **Chip:** 40dp tall, 8px radius, 1.5px Ink Secondary outline, Roboto 500 at 14px.
- **Selected:** Act Indigo fill with its on-colour label. Saved-place chips are 48dp, white, outlined in Ink.
- **Segment (Now / Later):** 48dp pill, 1.5px outline, selected half filled with Act Indigo.

### Answer plate
The one reversed panel. On Results it is the top route's card: the same fields as every other card, in ink, because it ranks first. On Route it holds Leave by with arrival, riding and total. Totals always equal the difference between the two times shown: with a train leave rounds down and arrive rounds up; a ride's total is the ride time.

### Option row
Results is a list of cards (16px radius, hairline rule, white on light ground; Night Surface on dark). The right of each card holds the figure the list is sorted by, large, named with its own icon so a change of meaning is obvious: riding (bike) under Least riding, total (clock) under Fastest and Balanced, changes (swap arrows) under Fewest changes. The left holds the kind of journey as icons (bike, or bike + train) and the other figures, total first. Below: the journey on a quiet band with its parts named ("7 min", "Mildmay 40 min"), one line starting with when to leave ("Leave in 8 min", or a clock time when planned ahead) and saying what is involved, and the bike rule with its form swatch. Arrival and step detail live on Route. A later card on the same train as an earlier one differs only in where you board, so it is compact: "Same Mildmay train, from Camden Road". Tapping a card opens its route; there is no separate button.

Above the cards: one line saying how the list is sorted, then any disruption once (two lines, tap for all), not repeated per card. Sorting is a bar at the bottom: four segments with icon and label, the selected one in Act Indigo.

### Progress
Ride-only shows immediately on the plate. While trains are checked, one determinate line sits under the plate with "Checking trains from …" naming the stations left, and rows arrive above it. One indicator, no per-search spinners, and it is a live region.

### Loading
Never blank what is already known. Cached windows paint on the first frame, a plate dips to 40% when its answer changes and never goes empty, re-ranking keeps the current list until the new one is ready, and the timeline only ever widens so late trains don't rescale it. Search keeps its list while typing, with a spinner only when there is nothing yet. Late status has reserved space, so nothing shoves the page.

### Report screen
A working tool, not part of the journey. The screenshot sits on the ground in a thin ruled frame at a fixed size, so the keyboard can't shift the marks. Marks are red (#FF1744) with a white halo so they read on orange, ink and map alike. That red appears nowhere else.

### Search bar
68dp pill, white, 2.5px Ink inset outline, "Where to?" in Archivo 27px. It lives in the dock in the thumb zone; there is no search pill over a map.

### Route spine
A vertical gutter of time, line and detail columns (64px, 28px, flexible): a dotted spine for riding, a 12px solid bar for the train leg, a 2px rule through stations. Line chips are 4px radius and carry the real line colour. The map strip on Route is 196px and draws both ride legs; Home has no map.

### Bottom sheet
Plan ahead: white, 28px top radius, 36px grab handle, a day strip where each day shows its cuts as a miniature line, a scrubbable line with a 28px Act Indigo thumb.

### What's new sheet
The same bottom sheet over the scrim. "What's new" in Archivo with the date and "2 of 5" beneath, a 2:1 image in an 18px ruled frame (a cropped screenshot of the change, or the Cutline mark on the ground), the title in Archivo, short bullets in Roboto, and, when the change fixes the rider's own report, a ruled row with an indigo check, "You reported this on … Fixed." and their words. Footer: earlier and later arrows, then a "Got it" primary pill. It opens by itself once per new entry; Settings › About reopens it.

### Signature motion
Opening a route crossfades: the route fades in over the list (220ms), then its journey line swings 90 degrees into the vertical spine (320ms) and the steps fade in over it (140ms). Back fades the route out (160ms) to the list at the same scroll position. Nothing grows: a growing surface showed as a black frame on the dark ground (owner report, 2026-11-07). The moving line is always the real journey line in its real forms, never a stand-in bar, so motion can't overstate permission. With Remove animations on, both are an instant cut. Both run on the UI thread. Verified on the emulator; not yet judged on real hardware.

## Do's and Don'ts

### Do:
- **Do** show every option on the one shared minute scale, riding first.
- **Do** put permission in the line's form and state it in words with its source beside the train leg.
- **Do** show uncertain options (hatched, outline) ranked below confirmed ones with clear warnings.
- **Do** keep exactly one reversed ink plate per screen, holding the answer.
- **Do** keep alternatives and "not possible" rows dense and ruled.
- **Do** keep touch targets at 48dp or more and type at 14sp or more.
- **Do** design the dark scheme in its own right, with the plate reversing to Night Ink.

### Don't:
- **Don't** use orange for anything but the rider riding and the Home field; controls are indigo.
- **Don't** let a real line colour become an accent or a fill larger than a leg.
- **Don't** present a route the rules definitely forbid as an option; show the cut and the reason instead.
- **Don't** label an unconfirmed leg as solid; hatched means unconfirmed.
- **Don't** open on a map with a floating search pill, or stack route cards.
- **Don't** frame results as "cycling wins"; rank by the rider's preference.

### Not canonized
The build carries small defects that future surfaces must not inherit: the board uses Google Fonts links and Material Symbols loaded by web font (the shipped app must bundle its fonts and icons as vectors), the board hard-codes a few hexes (#22262C caption text, #101216 on the swatch row) outside the token roles, and the name "Cutline" is provisional.
