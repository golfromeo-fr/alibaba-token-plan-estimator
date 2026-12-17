#!/usr/bin/env bash
# Remove the one-day probe schedule from the user's crontab once it has run.
# Only lines carrying the schedule marker are touched. If the crontab cannot be
# read, or looks empty, nothing is changed.
#
#   cron_cleanup.sh --dry-run   show what would be removed, change nothing
set -u
MARK="alibaba-token-plan-estimator/cron_"

cd "$(dirname "$0")" || exit 1
cur="$(crontab -l 2>/dev/null)" || { echo "cleanup: cannot read crontab, leaving it alone" >&2; exit 1; }
[ -n "$cur" ] || { echo "cleanup: crontab is empty, leaving it alone" >&2; exit 1; }

removed="$(printf '%s\n' "$cur" | grep -c -- "$MARK")"
if [ "$removed" -eq 0 ]; then
    echo "cleanup: no schedule lines found, nothing to do"; exit 0
fi
kept="$(printf '%s\n' "$cur" | grep -v -- "$MARK")"

if [ "${1:-}" = "--dry-run" ]; then
    echo "would remove $removed schedule line(s):"; printf '%s\n' "$cur" | grep -- "$MARK" | cut -c1-110
    echo "would keep:"; printf '%s\n' "$kept" | cut -c1-110
    exit 0
fi

backup="results/crontab.before-cleanup.$(date +%Y%m%d-%H%M%S)"
printf '%s\n' "$cur" > "$backup"
printf '%s\n' "$kept" | crontab - || { echo "cleanup: could not install crontab" >&2; exit 1; }
echo "cleanup: removed $removed schedule line(s); previous crontab saved to $backup"
