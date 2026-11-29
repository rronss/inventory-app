#!/usr/bin/env bash
# Puts an earlier version of Crate back. Every commit that passed `ci` on main has its own image tag (see the `images`
# workflow), so a rollback is a deploy of that tag. The database is not touched: see docs/runbook.md for what that means.
#
#   infrastructure/rollback.sh <commit>        for example: infrastructure/rollback.sh 4f44519d...
#
# If the tag does not exist, the pull fails before any running container is stopped, so the app stays as it was.
set -euo pipefail
cd "$(dirname "$0")"

commit="${1:?usage: infrastructure/rollback.sh <full commit hash>}"
if [[ ! $commit =~ ^[0-9a-f]{40}$ ]]; then
  echo "Give the full 40-character commit hash (the images are tagged with it): $commit" >&2
  exit 1
fi

echo "Rolling back to $commit"
./deploy.sh -e "image_tag=$commit"
echo "Done. Admin > Operations shows the version now running."
