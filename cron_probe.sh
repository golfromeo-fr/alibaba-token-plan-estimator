#!/usr/bin/env bash
# One scheduled probe run: the two sentinel models, then refresh the report.
# cron starts jobs with a minimal environment, so PATH is set here.
#
#   cron_probe.sh                probe + report (costs a few plan credits)
#   cron_probe.sh --report-only  rebuild results/REPORT.md from existing data (free)
set -u
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:/usr/local/bin:/usr/bin:/bin"

echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') run start (pid $$) ==="
if [ "${1:-}" != "--report-only" ]; then
    # Sentinels: one model from each documented night-discount class
    # (qwen3.8-flash 60% off, deepseek-v4.1-flash 50% off). Expect ~2-3 credits.
    python3 probe.py probe --models qwen3.8-flash,deepseek-v4.1-flash-1214 \
        --plan-credits 20000 --budget-credits 6 || echo "probe exited non-zero"
fi
if python3 probe.py report > results/REPORT.md.tmp 2> results/REPORT.stderr.tmp; then
    mv results/REPORT.md.tmp results/REPORT.md
    rm -f results/REPORT.stderr.tmp
    echo "report written to results/REPORT.md"
else
    echo "report FAILED:"
    cat results/REPORT.md.tmp results/REPORT.stderr.tmp 2>/dev/null
    rm -f results/REPORT.md.tmp results/REPORT.stderr.tmp
fi
echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') run end ==="
