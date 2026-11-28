#!/usr/bin/env bash
# One line per Lodestar repository: path, branch, last commit, tracked files modified,
# commits ahead of / behind origin/main (from the last `git fetch`; this script never fetches).
# Exit status 1 when a repository is missing, not on `lodestar`, or has modified tracked files.
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
root="${LODESTAR_ROOT:-$(dirname "$here")/lodestar}"
repos=(
  "$here"
  "$root/kid2-spot"
  "$root/kid2-spot-benchmark"
  "$root/kid2-spot-analytics"
  "$root/kid2-spot-central-nlp-api"
  "$root/kid2-spot-datageneration"
  "$root/kid2-spot-frontend"
  "$root/kid2-spot-osm-query-api"
  "$root/kid2-spot-osm-tag-search-api"
  "$root/SPOT-osm2pgsql-docker"
  "$root/SPOT-osm-editor"
)

status=0
for repo in "${repos[@]}"; do
  if ! git -C "$repo" rev-parse --git-dir >/dev/null 2>&1; then
    echo "$repo  MISSING"
    status=1
    continue
  fi
  branch="$(git -C "$repo" branch --show-current)"
  last="$(git -C "$repo" log -1 --format='%h %s' | cut -c1-60)"
  modified="$(git -C "$repo" status --porcelain --untracked-files=no | wc -l)"
  if git -C "$repo" rev-parse --verify -q origin/main >/dev/null; then
    read -r behind ahead < <(git -C "$repo" rev-list --left-right --count origin/main...HEAD)
    vs="ahead ${ahead} behind ${behind}"
  else
    vs="no origin/main"
  fi
  printf '%s  %s  %s  modified %s  %s\n' "$repo" "${branch:-DETACHED}" "$last" "$modified" "$vs"
  if [ "$branch" != "lodestar" ] || [ "$modified" -ne 0 ]; then
    status=1
  fi
done
exit "$status"
