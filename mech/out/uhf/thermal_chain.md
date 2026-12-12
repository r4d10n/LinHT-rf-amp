# Thermal chain: uhf module, 3.6 W dissipated in the PA

Enclosure 39.7 x 21.7 x 18.3 mm, base 10.3 g + lid 5.1 g (6061), 5 fins 7.0 mm, gap 3.9 mm; heat capacity 17.6 J/K.

Junction-to-case 20 K/W (datasheet). Still air, fins vertical, black anodised.


## Continuous carrier (steady state)

| ambient | case rise | case temp | Tj, open vias + 3W/mK 0.25mm pad | Tj, Cu-filled vias + same pad | Tj, Cu-filled + 5W/mK 0.1mm |
|---|---|---|---|---|---|
| 25 C | 53 K (14.7 K/W) | 78 C | 187 C | 177 C | 171 C |
| 40 C | 52 K (14.3 K/W) | 92 C | 201 C | 190 C | 184 C |
| 50 C | 51 K (14.1 K/W) | 101 C | 210 C | 199 C | 193 C |

## TX/RX cycling (60 s transmit bursts), ambient 40 C, periodic steady state

| duty | peak case temp | peak Tj, open vias + 3W/mK 0.25mm pad | peak Tj, Cu-filled vias + same pad | peak Tj, Cu-filled + 5W/mK 0.1mm |
|---|---|---|---|---|
| 100 % | 92 C | 201 C | 190 C | 184 C |
| 50 % | 73 C | 182 C | 172 C | 166 C |
| 33 % | 66 C | 175 C | 165 C | 158 C |
| 20 % | 60 C | 168 C | 158 C | 152 C |

From a 40 C cold start with continuous TX: case reaches 60 C after 115 s; Tj reaches 150 C (open vias + 3W/mK 0.25mm pad) when the case is at 41 C, after 6 s.
Absolute maximum Tj is 190 C.
