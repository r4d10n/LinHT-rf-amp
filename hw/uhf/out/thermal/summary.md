# Board thermal model: U1 exposed pad -> heatsink face

tools/thermal/board_fd.py on the final board, 3.6 W (device worst case) into the EP; spec target 6 K/W.

| case | theta pad->sink [K/W] | pad rise mean / max [K] | bottom hot spot [K] | target met |
|---|---|---|---|---|
| EP vias open (plated barrels only), TIM 3 W/mK 0.25 mm | 10.27 | 37.0 / 40.9 | 17.3 | NO |
| all vias solder-filled (55 W/mK), TIM 3 W/mK 0.25 mm | 9.22 | 33.2 / 36.9 | 18.1 | NO |
| all vias copper-filled (385 W/mK), TIM 3 W/mK 0.25 mm | 7.45 | 26.8 / 30.2 | 19.6 | NO |
| vias solder-filled, TIM 5 W/mK 0.10 mm | 7.72 | 27.8 / 31.3 | 11.1 | NO |
| vias copper-filled, TIM 5 W/mK 0.10 mm | 5.73 | 20.6 / 23.8 | 12.3 | yes |
