#!/bin/sh
# Blender renders of both modules: sh mech/render_all.sh   (needs blender, hw/*/out/*.wrl, mech/out/*)
cd "$(dirname "$0")/.." || exit 1
R="blender -b -P tools/render/scene.py --"
O=docs/renders; mkdir -p $O
for n in uhf vhf; do
  B=hw/$n/out/LinHT-rf-amp-$n.wrl; M=mech/out/$n
  [ $n = uhf ] && Z=0.504 || Z=0.413      # KiCad VRML is centred on the board mid-plane (incl. mask)
  Q="--res 1600x1200 --samples 64"
  $R --out $O/$n-board.png --add $B+0,0,$Z --az 330 --el 38 $Q
  $R --out $O/$n-open.png --add $B+0,0,$Z --add $M/base.stl:alu_black --add $M/tim.stl:tim --az 330 --el 36 $Q
  $R --out $O/$n-assembled.png --add $B+0,0,$Z --add $M/base.stl:alu_black --add $M/lid.stl:alu_clear --add $M/screws.stl:steel --az 325 --el 26 $Q
  $R --out $O/$n-exploded.png --add $B+0,0,$Z --add $M/base.stl:alu_black+0,0,-9 --add $M/tim.stl:tim+0,0,-4 --add $M/lid.stl:alu_clear+0,0,12 --add $M/screws.stl:steel+0,0,22 --az 325 --el 22 $Q
  $R --out $O/$n-underside.png --add $B+0,0,$Z --add $M/base.stl:alu_black --add $M/lid.stl:alu_clear --az 35 --el -32 $Q
done >/dev/null 2>&1
for f in $O/*.png; do /usr/bin/python3.12 -c "
from PIL import Image; import sys
Image.open(sys.argv[1]).convert('RGB').save(sys.argv[1][:-4]+'.jpg', quality=88)" "$f" && rm "$f"; done
ls $O
