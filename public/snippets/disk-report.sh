#!/usr/bin/env bash
# Lists mounted file systems and warns when free space is low.
# Usage: ./disk-report.sh [minimum-free-percent]
set -euo pipefail

min_free="${1:-10}"

df -P | awk -v min="$min_free" 'NR > 1 && $2 > 0 {
    used = $5; sub("%", "", used)
    free = 100 - used
    printf "%-30s %3d%% free  %s\n", $6, free, (free < min ? "LOW" : "OK")
}'
