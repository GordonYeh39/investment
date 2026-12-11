#!/usr/bin/env bash
# Run from the repository root with the pinned environment active.
set -eu
status=0
for version in combined-v1 combined-v2; do
    echo "### $version"
    echo '~~~'
    python -m inv.experiment "$version" --registry registry || status=1
    echo '~~~'
done
exit "$status"
