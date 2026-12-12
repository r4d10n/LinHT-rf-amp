#!/bin/bash
# Regenerate LinHT-rf-amp-vhf from scratch, run every verification gate and write all outputs to out/.
#   ./build.sh            full build (thermal model included, ~15 min)
#   ./build.sh --fast     skip the thermal model and the 3D exports
set -euo pipefail
cd "$(dirname "$0")"
PY=python3
PYK=/usr/bin/python3.12          # the interpreter that has pcbnew
FAST=${1:-}
mkdir -p out

echo "== 1. libraries, schematic, project file"
if [ -f Parts.3dshapes/Coilcraft_0908SQ-12N.step ] && [ "$FAST" = "--fast" ]; then $PY scripts/gen_libs.py --keep-step; else $PY scripts/gen_libs.py; fi
$PY build_sch.py
$PY scripts/gen_pro.py

echo "== 2. gate 1 + 2: netlist against design_spec.yaml, ERC"
$PY scripts/check_sch.py out/erc.json | tee out/check_sch.txt

echo "== 3. board"
$PYK build_pcb.py | tee out/build_pcb.txt

echo "== 4. gate 3: DRC with schematic parity"
$PY scripts/check_drc.py out/drc.json -v | tee out/check_drc.txt

echo "== 5. gate 5: geometric self-check"
$PYK scripts/check_geometry.py | tee out/check_geometry.txt

echo "== 6. outputs"
if [ "$FAST" = "--fast" ]; then
    $PY scripts/export.py schematic bom fab plots
else
    $PY scripts/export.py schematic bom fab plots models renders
    $PY scripts/mech_interface.py > /dev/null
    echo "== 7. thermal model (9 cases, ~12 min)"
    mkdir -p out/thermal
    $PYK scripts/thermal.py 2>&1 | grep -v "Debug:" | tee out/thermal/log.txt
fi
echo "== done: see out/ and IMPLEMENTATION.md"
