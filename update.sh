#!/bin/sh
# Run hourly by the <unit>-update timer that install.py sets up: fast-forward this clone
# to origin's main and, only if that brought something new, restart the bridge.
# Usage: update.sh <unit>
export GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes}"

stop() {
    echo "$(date '+%F %T') update: $1; nothing changed"
    exit 1
}

cd "$(dirname "$0")" || exit 1
git fetch --quiet origin main || stop "could not fetch origin"
git merge-base --is-ancestor origin/main HEAD && exit 0  # nothing new
[ "$(git symbolic-ref --short -q HEAD)" = main ] || stop "this clone is not on main"
[ -z "$(git status --porcelain --untracked-files=no)" ] || stop "this clone has uncommitted changes"
old=$(git rev-parse --short HEAD)
git merge --quiet --ff-only origin/main || stop "could not fast-forward to origin/main"
echo "$(date '+%F %T') update: $old -> $(git rev-parse --short HEAD), restarting $1"
exec systemctl --user restart "$1"
