# Product brief

## Working name

Cutline (provisional).

## Problem

London journey planners handle short cycle trips and conventional public
transport well, but do not clearly optimize a journey in which the traveller
takes their own bicycle onto permitted public transport and continues riding
afterwards.

For example, cycling from origin to destination might take 50 minutes. A useful
alternative might be to cycle to an Overground or rail station, carry the bike
for several stops, and cycle the final leg. That option is only viable when the
specific bicycle, service, direction, time, operator, line, and stations comply
with bike-carriage rules.

## Product idea

Given an origin, destination, departure or arrival time, and eventually relevant
bicycle and accessibility details, Cutline should:

1. calculate a cycle-all-the-way baseline;
2. find useful nearby stations reachable by bike;
3. find public-transport legs on which the bicycle may be carried at that time;
4. add the final cycle leg;
5. compare credible alternatives by total time and practical burden; and
6. explain why each option is permitted, excluded, or sensitive to timing.

The first algorithm may deliberately be naive: enumerate stations within roughly
20 cycling minutes of each end, connect candidate station pairs through eligible
rail or Overground services, and rank the resulting bike -> train/Overground ->
bike journeys against cycling all the way. The radius, transfers, wait-time
model, and ranking are research questions, not fixed requirements.

## Intended user outcome

A cyclist can quickly answer: “Is carrying my bike on public transport actually
faster or more useful for this London journey, and is it allowed when I plan to
travel?”

## Initial scope

- London journeys.
- A user travelling with their own bicycle.
- Cycle-all-the-way and bike -> eligible public transport -> bike comparisons.
- TfL rail modes where full-size bikes may sometimes be carried, plus relevant
  National Rail operators and services such as Thameslink.
- Time-, peak-, direction-, operator-, line-, train-, and station-specific
  eligibility where source data supports it.
- Clear provenance and explanations for route eligibility.

## Hypotheses to test

- Existing mainstream journey planners leave a real discovery gap for riders
  who want to carry their bicycle through the public-transport leg.
- A constrained station-pair search can produce useful routes before a complete
  multimodal engine is justified.
- Official rules and timetable data can be normalized sufficiently to reject
  invalid routes reliably for an initial London scope.
- OpenStreetMap-based cycle routing can provide a viable baseline, but quality,
  operation, attribution, and licensing costs need comparison with providers.
- Users will value explanations of bike eligibility and restrictions as much as
  small differences in predicted journey time.

## Assumptions

- “Bike” initially means a conventional full-size bicycle; folding bikes,
  e-bikes, tandems, cargo bikes, and cycle hire may follow different rules and
  must not silently inherit those assumptions.
- Rules can change and may contain exceptions not represented in structured
  feeds, so provenance and update dates are product requirements.
- Walking inside stations, interchange friction, waiting, boarding risk, and
  platform access materially affect route usefulness.
- A route being technically permitted does not guarantee that staff can accept
  it during disruption or crowding.

## Non-goals for the foundation phase

- Choosing a language, framework, database, map renderer, or hosting provider.
- Building application code or a polished user interface.
- Claiming comprehensive or legally authoritative carriage-rule coverage.
- Scraping or depending on a third-party routing product before its terms and
  APIs are understood.
- Supporting every transport mode, every bicycle type, or journeys outside the
  initial London problem.

## Success criteria for the concept

- It produces at least one useful hybrid alternative when one exists.
- It never knowingly recommends a bicycle-on-transit leg forbidden by the
  modeled rules for the selected time and direction.
- It shows a fair cycle-only baseline.
- It makes assumptions, rule provenance, timing, transfers, and uncertainty
  understandable to the rider.
- It can be evaluated on representative London journeys and edge cases.
