#!/bin/sh
# Regenerate the LinHT-rf-amp-uhf KiCad project from scratch, run every check and export the outputs.
#
#   sh hw/uhf/build.sh            everything (about 4 minutes)
#   sh hw/uhf/build.sh quick      project + checks only (no renders / STEP / thermal)
#
# Needs: KiCad 9 (kicad-cli + pcbnew for /usr/bin/python3.12), python3 (yaml, cadquery, numpy, scipy, matplotlib),
#        rsvg-convert, pdftoppm, zip; optional: pygerber (Gerber review PNGs).
set -e
cd "$(dirname "$0")"
N=LinHT-rf-amp-uhf
PY=${PY:-python3}
PCBPY=${PCBPY:-/usr/bin/python3.12}
MODE=${1:-all}
mkdir -p out

echo "== 1. libraries, project file"
$PY make_libs.py
$PY make_project.py

echo "== 2. schematic (netlist check against design_spec.yaml + ERC)"
$PY build_sch.py
kicad-cli sch erc --severity-all --format report -o out/$N-erc.rpt $N.kicad_sch >/dev/null

echo "== 3. board"
$PCBPY build_pcb.py

echo "== 4. DRC with schematic parity"
kicad-cli pcb drc --schematic-parity --severity-all --format json -o out/$N-drc.json $N.kicad_pcb >/dev/null || true
kicad-cli pcb drc --schematic-parity --severity-all --format report -o out/$N-drc.rpt $N.kicad_pcb >/dev/null || true
$PY check_reports.py

echo "== 5. geometric self-check, mechanical interface"
$PCBPY check_geometry.py > out/geometry_check.txt || { cat out/geometry_check.txt; echo "geometry check FAILED"; exit 1; }
tail -n 3 out/geometry_check.txt

[ "$MODE" = quick ] && { echo "quick build done"; exit 0; }

echo "== 6. schematic PDF / PNG, BOM"
kicad-cli sch export pdf -o out/$N-schematic.pdf $N.kicad_sch >/dev/null
pdftoppm -r 200 -png -singlefile out/$N-schematic.pdf out/$N-schematic
kicad-cli sch export bom --fields 'Reference,Value,MPN,Manufacturer,LCSC,Footprint,${DNP}' \
    --labels 'Ref,Value,MPN,Manufacturer,LCSC,Footprint,DNP' -o out/$N-bom.csv $N.kicad_sch >/dev/null
kicad-cli sch export bom --fields 'Reference,${QUANTITY},Value,MPN,Manufacturer,LCSC,Footprint,${DNP}' \
    --labels 'Refs,Qty,Value,MPN,Manufacturer,LCSC,Footprint,DNP' --group-by 'Value,MPN,Footprint,${DNP}' --ref-range-delimiter '' \
    -o out/$N-bom-grouped.csv $N.kicad_sch >/dev/null

echo "== 7. fabrication data"
rm -rf out/gerbers && mkdir -p out/gerbers
kicad-cli pcb export gerbers -o out/gerbers/ --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
    --subtract-soldermask $N.kicad_pcb >/dev/null
kicad-cli pcb export drill -o out/gerbers/ --format excellon --excellon-separate-th --excellon-zeros-format decimal \
    --generate-map --map-format gerberx2 $N.kicad_pcb >/dev/null
rm -f out/$N-gerbers.zip
(cd out/gerbers && zip -q -X ../$N-gerbers.zip *)
kicad-cli pcb export pos --side front --format csv --units mm -o out/$N-top-pos.csv $N.kicad_pcb >/dev/null
sed -e '1 s/Ref/Designator/' -e '1 s/PosX/Mid X/' -e '1 s/PosY/Mid Y/' -e '1 s/Rot/Rotation/' -e '1 s/Side/Layer/' \
    out/$N-top-pos.csv > out/$N-pos-jlcpcb.csv

echo "== 8. plots: every layer as SVG + PNG, assembly drawing"
rm -rf out/layers && mkdir -p out/layers
for L in F.Cu In1.Cu In2.Cu B.Cu F.SilkS B.SilkS F.Mask B.Mask F.Paste F.Fab F.CrtYd; do
    kicad-cli pcb export svg --layers "$L,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet --mode-single \
        -o out/layers/$N-$L.svg $N.kicad_pcb >/dev/null
    rsvg-convert -d 800 -p 800 -b white -o out/layers/$N-$L.png out/layers/$N-$L.svg
done
kicad-cli pcb export svg --layers "F.Fab,F.Mask,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet --mode-single \
    -o out/$N-assembly-top.svg $N.kicad_pcb >/dev/null
rsvg-convert -d 1200 -p 1200 -b white -o out/$N-assembly-top.png out/$N-assembly-top.svg
kicad-cli pcb export svg --layers "F.Cu,F.Mask,F.SilkS,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet --mode-single \
    -o out/$N-top-composite.svg $N.kicad_pcb >/dev/null
rsvg-convert -d 1200 -p 1200 -b white -o out/$N-top-composite.png out/$N-top-composite.svg

echo "== 9. Gerber review renders (pygerber, if installed)"
$PY gerber_review.py || echo "   (skipped)"

echo "== 10. 3D: STEP, VRML, renders"
kicad-cli pcb export step --subst-models --force -o out/$N.step $N.kicad_pcb >/dev/null 2>&1 || [ -s out/$N.step ]
kicad-cli pcb export vrml --units mm --force -o out/$N.wrl $N.kicad_pcb >/dev/null 2>&1
kicad-cli pcb render -w 2000 -h 1200 --side top --quality high -o out/$N-render-top.png $N.kicad_pcb >/dev/null
kicad-cli pcb render -w 2000 -h 1200 --side bottom --quality high -o out/$N-render-bottom.png $N.kicad_pcb >/dev/null
kicad-cli pcb render -w 2000 -h 1300 --side top --rotate '-50,0,-25' --perspective --quality high -o out/$N-render-angled.png $N.kicad_pcb >/dev/null

echo "== 11. board thermal model (device 3.6 W worst case into the EP, sink = bare bottom land, TIM 3 W/mK 0.25 mm)"
LAND=$($PY -c "import json;l=json.load(open('out/mech_interface.json'));b=l['board'];h=l['heatsink_land_bottom'];print('%.3f,%.3f,%.3f,%.3f'%(h['x_min']+b['w']/2,b['h']/2-h['y_max'],h['x_max']+b['w']/2,b['h']/2-h['y_min']))")
T=../../tools/thermal/board_fd.py
mkdir -p out/thermal
$PCBPY $T $N.kicad_pcb --ref U1 --pad 17 --power 3.6 --sink $LAND --tim-k 3 --tim-t 0.25 --out out/thermal/open_vias > out/thermal/open_vias.json
$PCBPY $T $N.kicad_pcb --ref U1 --pad 17 --power 3.6 --sink $LAND --tim-k 3 --tim-t 0.25 --via-fill 55 --out out/thermal/solder_filled > out/thermal/solder_filled.json
$PCBPY $T $N.kicad_pcb --ref U1 --pad 17 --power 3.6 --sink $LAND --tim-k 3 --tim-t 0.25 --via-fill 385 --out out/thermal/copper_filled > out/thermal/copper_filled.json
$PCBPY $T $N.kicad_pcb --ref U1 --pad 17 --power 3.6 --sink $LAND --tim-k 5 --tim-t 0.10 --via-fill 55 --out out/thermal/solder_filled_thin_tim > out/thermal/solder_filled_thin_tim.json
$PCBPY $T $N.kicad_pcb --ref U1 --pad 17 --power 3.6 --sink $LAND --tim-k 5 --tim-t 0.10 --via-fill 385 --out out/thermal/copper_filled_thin_tim > out/thermal/copper_filled_thin_tim.json
$PY thermal_summary.py

echo "build done: outputs in hw/uhf/out/"
