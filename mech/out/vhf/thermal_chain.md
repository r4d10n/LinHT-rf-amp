# Thermal chain: vhf module, 4.1 W dissipated in the PA

Enclosure 46.2 x 23.7 x 18.1 mm, base 13.1 g + lid 6.4 g (6061), 5 fins 7.0 mm, gap 4.4 mm; heat capacity 21.0 J/K.

Junction-to-case 20 K/W (datasheet). Still air, fins vertical, black anodised.


## Continuous carrier (steady state)

| ambient | case rise | case temp | Tj, open vias | Tj, solder-filled EP vias | Tj, Cu-plugged EP vias |
|---|---|---|---|---|---|
| 25 C | 51 K (12.4 K/W) | 76 C | 197 C | 192 C | 184 C |
| 40 C | 50 K (12.1 K/W) | 90 C | 211 C | 205 C | 198 C |
| 50 C | 49 K (11.9 K/W) | 99 C | 220 C | 214 C | 207 C |

## TX/RX cycling (60 s transmit bursts), ambient 40 C, periodic steady state

| duty | peak case temp | peak Tj, open vias | peak Tj, solder-filled EP vias | peak Tj, Cu-plugged EP vias |
|---|---|---|---|---|
| 100 % | 90 C | 211 C | 205 C | 198 C |
| 50 % | 72 C | 193 C | 187 C | 180 C |
| 33 % | 65 C | 186 C | 180 C | 173 C |
| 20 % | 59 C | 180 C | 174 C | 167 C |

From a 40 C cold start with continuous TX: case reaches 60 C after 121 s; Tj reaches 150 C (open vias) when the case is at 29 C, after 0.0 s.
Absolute maximum Tj is 190 C.
