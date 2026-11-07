# Cutline design brief (client + brand)

## The product in one line

Cutline gets you across London with less riding: it combines cycling with
trains you can legally take your own bike on.

## Who and when

A London cyclist (Android first) who already uses a normal journey planner for
short hops. They open Cutline when riding the whole way is unattractive: it is
far (a day trip to Kew, a weekend hike start), it is raining, or they are tired.
They care about **how long they will ride** and **whether the bike is actually
allowed on the train**. Exact minutes of total journey time matter less.

## Jobs, in order of frequency

1. **"Get me there with less riding, now."** Open, say where, get one clear
   answer. Target: two taps from opening to an answer.
2. **"Plan ahead."** "Saturday 10:00 to Kew Gardens." Choosing a later time must
   be one obvious tap, not a settings hunt.
3. **"Can I take my bike on this train?"** Reassurance and the reason (peak
   hours, line rules), in plain words, with the source available but not loud.
4. **"Do the trip."** A short, glanceable sequence: leave by, ride to station,
   which train, get off, ride to the end. This is not turn-by-turn navigation.
   Hand cycling legs to a maps app.

## Design principles

- **One answer first.** Show the best option for the rider's preference
  prominently; alternatives are secondary.
- **Riding minutes are the hero number.** Show "7 min riding" before arrival time
  and total duration.
- **Preference is a single, human control**, e.g. a two-ended choice
  "Ride less <-> Arrive sooner", or 3-4 plain-language options. Never a
  settings screen.
- **Trust is designed.** Every train leg shows whether bikes are allowed:
  - allowed;
  - allowed, but space isn't guaranteed;
  - probably allowed (time estimated);
  - not allowed, with the reason, e.g. "No bikes on the Overground 07:30–09:30".

  Blocked options appear as a calm explanation plus what to do instead: "Leave
  at 09:20 for the first train you can take" or "Ride all the way, 22 min".
- **Calm, confident, London, original.** Do NOT use TfL's roundel, the Johnston
  typeface, TfL line-diagram trade dress, or Citymapper's green/white look. Line
  colours may appear only as small identifiers for real lines.
- **Android-first ergonomics.** Primary actions sit in thumb reach (bottom half).
  Use large type for the answer and clear touch targets. The design should feel
  native-quality, not like a web page or stock Material.

## Screens to design (one board, phone frames ~390x844)

1. **Open / Home:** "Where to?" as the obvious first action. Start defaults to
   the current location. Show saved places (Home, Work) and recents. The time
   control defaults to "Now" with a one-tap "Later".
2. **Results:** the best option as the hero. Riding minutes, train line, leave-by
   and arrival, bike-allowed status. Two or three alternatives, compact. The
   preference control is visible and changes the ranking.
3. **Route detail / "Go":** vertical sequence: ride, enter station, train (line,
   from/to, departure, stops), exit, ride. Bike-rule reassurance on the train
   leg. A small map with the route: dashed for riding, solid for the train.
4. **Plan ahead:** picking a later day and time (e.g. Sat 10:00), designed as a
   friendly sheet with quick picks.
5. **Blocked by peak hours:** what the rider sees at 08:15 on a weekday when the
   train they'd want doesn't allow bikes yet. Make it helpful, not an error.

Plus a **brand panel**: logo or wordmark idea, palette, type pairing, app icon,
and one line of voice.

## Real content to use (do not invent other journeys)

- **Holloway (Nag's Head) -> Kew Gardens, Sat 10:00, "ride less":**
  - Ride 7 min (1.6 km) to Highbury & Islington.
  - Mildmay line 10:14 -> Kew Gardens 10:56, 15 stops. Bikes allowed (weekend).
  - Ride 1 min to the destination; arrive 10:58.
  - Cycling all the way: 71 min, 17 km.
- **Holloway -> Hackney (Mare Street), weekday 11:00:**
  - Ride 7 min to Caledonian Road & Barnsbury.
  - Mildmay 11:15 -> Hackney Central 11:24. Allowed.
  - Ride 2 min; arrive 11:27. Ride all the way: 21 min.
- **Same trip, weekday 08:15:** Mildmay trains 08:25/08:28/08:30 are "not
  allowed: no bikes on the Overground 07:30–09:30". The first train you can
  take is 09:31. Ride all the way: 22 min, arrive 08:37.
- **Thameslink from Kentish Town** is "allowed, space not guaranteed".
- **Live note example:** "Mildmay: reduced service tonight".

## Deliverable

`design/<direction>/index.html`: one self-contained HTML board (inline CSS/SVG,
Google Fonts allowed, no external images). It shows the 5 phone screens plus
the brand panel at roughly 1600x1100. Screenshot it with
`design/tools/shot.sh <html> <png> 1600 1100`.
