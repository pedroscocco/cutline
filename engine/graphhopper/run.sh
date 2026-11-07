#!/usr/bin/env bash
# Download GraphHopper + the Greater London OSM extract (first run) and start
# the cycle router on http://localhost:8989. Run from the spike/ directory.
set -euo pipefail
cd "$(dirname "$0")/.."
GH_VERSION=11.1
mkdir -p .cache/gh
[ -f .cache/gh/graphhopper-web-$GH_VERSION.jar ] || curl -fL -o .cache/gh/graphhopper-web-$GH_VERSION.jar \
  "https://github.com/graphhopper/graphhopper/releases/download/$GH_VERSION/graphhopper-web-$GH_VERSION.jar"
[ -f .cache/gh/greater-london-latest.osm.pbf ] || curl -fL -o .cache/gh/greater-london-latest.osm.pbf \
  https://download.geofabrik.de/europe/united-kingdom/england/greater-london-latest.osm.pbf
# Delete .cache/gh/graph-cache to re-import after refreshing the extract.
exec java -Xmx4g -jar .cache/gh/graphhopper-web-$GH_VERSION.jar server graphhopper/config.yml
