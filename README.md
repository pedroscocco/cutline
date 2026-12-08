# Cutline

**Plan London trips that combine cycling with taking your bike on the train.**

Cutline compares riding the whole way with riding to a station, taking your bike on a
train, and riding the rest. It only shows a train if that bike is allowed on that line,
in that direction, at that time, and it tells you which rule it checked and where the
rule comes from.

![Cutline on Android: the home screen shows when bikes are allowed on the Overground; picking a time; results ranked by least riding; a route with the bike rule it relies on](docs/images/screens.png)

## What it does

- **Checks bike rules for each train you'd take.** Peak-hour bans, lines that never
  take bikes, sections that only allow folding bikes and "space not guaranteed"
  services are each handled per line, direction, station and time. If a rule is
  unknown, the option is shown as unconfirmed, never as allowed. A train the rules
  forbid is never offered.
- **Ranks options your way:** least riding, fastest, fewest changes, or balanced.
  It doesn't try to declare cycling or the train the winner.
- **Uses real timetables:** Network Rail's schedule and TfL's Tube timetables, then
  planned closures for the date and live arrivals for the trains leaving soon.
- **Shows its sources.** Every leg links the rule it relies on, with the date it was
  last checked.
- **Lets agents do anything the app can.** Every feature is a typed operation that's
  also available over MCP, HTTP and a CLI.

## Status

Cutline is a personal project in active development (the MVP phase). It covers
Greater London only. There's an Android app; it isn't in any app store. It runs
against an engine self-hosted on one Mac mini, reached over Tailscale. There is no
public server, so to use it you'd run your own (see below).

It isn't affiliated with Transport for London, Network Rail or any train operator.
Always check the operator's own rules before you travel.

## How it's built

| Part | What it is |
| --- | --- |
| [`app/`](app/README.md) | Expo / React Native app (Android first). Sideloaded APK, updated over the air from the engine ([ADR 0011](docs/decisions/0011-standalone-app-and-updates.md)). |
| [`engine/`](engine/README.md) | Python (FastAPI) routing engine and API. Bike rules live in `engine/cutline/rules.json`, with sources. |
| GraphHopper | Self-hosted cycle routing on OpenStreetMap data for London. |
| [`docs/`](docs/) | Product brief, research, routing design and the [decision records](docs/decisions/). |

## Run it yourself

You'll need Java 17+, [uv](https://docs.astral.sh/uv/), Node.js and some free API keys:

- **Recommended:** a [TfL](https://api-portal.tfl.gov.uk/) app key (it works without one, under lower rate limits).
- **Optional:** Rail Data Marketplace for the Network Rail timetable and live
  departures; Google Places for better place search (without it, search uses Photon).

```sh
cd engine
echo "TFL_APP_KEY=..." > .env.local
./graphhopper/run.sh &                # first run downloads London's map data
uv sync && uv run pytest
scripts/serve-api.sh                  # API on :8787
uv run cutline plan --from 51.5560,-0.1176 --to 51.5450,-0.0553 --at 2026-12-09T11:00
```

Then see [`app/README.md`](app/README.md) to run the app in Expo Go or the Android emulator.
[`engine/README.md`](engine/README.md) covers the timetable build, connecting an agent
over MCP, and the routing benchmark (`uv run cutline bench`).

## Further reading

- [Product brief](docs/product-brief.md) and [phased plan](docs/plan.md)
- [Feasibility report](docs/feasibility-report.md): which data exists, and its gaps
- [Routing design](docs/routing-design.md) and [spike report](docs/spike-report.md)
- Research: [bike carriage and transit data](docs/research/bike-carriage-and-transit-data.md),
  [maps and cycle routing](docs/research/maps-and-cycle-routing.md),
  [prior art and validation](docs/research/prior-art-standards-validation.md)
- [Diagnostics and in-app reports](docs/development/diagnostics.md)
- [`AGENTS.md`](AGENTS.md): working rules and the current backlog, for coding agents and people

## Data and credits

Cycle routing: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors,
via [GraphHopper](https://www.graphhopper.com/). Powered by TfL Open Data. Timetables and
live departures from Network Rail and National Rail Enquiries via the Rail Data
Marketplace. Place search by Google Places or [Photon](https://photon.komoot.io/).
Each data source keeps its own licence terms.

## License

MIT, see [LICENSE](LICENSE). Bundled third-party pieces keep their own licenses:
the Archivo fonts (SIL OFL 1.1, `app/assets/fonts/LICENSE.txt`) and the Impeccable
skill in `.claude/skills/impeccable` (Apache 2.0).
