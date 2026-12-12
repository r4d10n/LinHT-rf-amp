#!/bin/sh
# Regenerates every number and plot of docs/uhf/design-report.md into sim/uhf/out/.
# Usage: sh run_all.sh            (fast: reuses out/lpf.json if present)
#        sh run_all.sh --resynth  (also re-runs the exhaustive LPF value search, ~5 min)
set -e
cd "$(dirname "$0")"
export PYTHONWARNINGS=ignore
mkdir -p out
python3 01_vendor_backcalc.py        > out/01_log.txt
python3 02_sparam_validation.py      > out/02_log.txt
if [ "$1" = "--resynth" ] || [ ! -f out/lpf.json ]; then python3 03_lpf_synthesis.py > out/03_log.txt; fi
python3 04_output_design.py          > out/04_log.txt
python3 05_smallsignal_stability.py  > out/05_log.txt
python3 06_verify_ngspice.py         > out/06_log.txt
python3 07_bias_decoupling.py        > out/07_log.txt
python3 08_montecarlo.py             > out/08_log.txt
python3 09_thermal_performance.py    > out/09_log.txt
python3 10_check_spec.py            > out/10_log.txt
echo "done - logs and plots in $(pwd)/out"
