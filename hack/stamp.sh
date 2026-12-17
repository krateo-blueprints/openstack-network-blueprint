#!/usr/bin/env bash
# Copies chart/ to a directory with the CHART_VERSION placeholder stamped as the release stamps it, and prints
# the directory. Helm refuses the placeholder as a version, so every local check runs on the stamped copy.
set -euo pipefail
src="$(cd "$(dirname "$0")/.." && pwd)/chart"
out="$(mktemp -d)/openstack-network"
cp -R "$src" "$out"
sed -i.bak "s/CHART_VERSION/${1:-0.0.0}/g" "$out/Chart.yaml" "$out/compositiondefinition.yaml"
rm -f "$out"/*.bak
echo "$out"
