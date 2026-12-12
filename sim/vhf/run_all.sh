#!/bin/sh
# Regenerates every number and plot of the VHF design study (about 10 minutes).
set -e
cd "$(dirname "$0")"
mkdir -p out
for s in 01_backcalc_load 02_validate_smallsignal 03_architecture 04_output_network 05_smallsignal_stability \
         06_bias_network 07_montecarlo 08_verify_independent 09_thermal 10_performance_table make_spec; do
    echo "=== $s ==="
    python3 -W ignore "$s.py" > "out/$s.log" 2>&1 || { echo "FAILED: $s (see out/$s.log)"; tail -20 "out/$s.log"; exit 1; }
    tail -1 "out/$s.log"
done
echo "all done - logs and plots in $(pwd)/out"
