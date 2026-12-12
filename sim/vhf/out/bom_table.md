| Ref | Value | Description | Manufacturer | MPN | LCSC | Footprint |
|---|---|---|---|---|---|---|
| U1 | GRF5604 | 2-stage InGaP HBT PA, QFN-16 3x3 mm, EP 1.7x1.7 mm | Guerrilla RF | GRF5604 | - | Parts:QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm_ThermalVias |
| J1 | SIGNALS | 1x6 2.54 mm pin header (same pinout as the existing UHF board) | generic | PinHeader 1x06 2.54mm | - | Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical |
| J2 | RF IN | SMA edge-launch jack | Amphenol RF | 132289 | C3172723 | Connector_Coaxial:SMA_Amphenol_132289_EdgeMount |
| J3 | RF OUT | SMA edge-launch jack | Amphenol RF | 132289 | C3172723 | Connector_Coaxial:SMA_Amphenol_132289_EdgeMount |
| R4 | 294R | 3 dB pi pad, shunt, 1 % | UNI-ROYAL | 0402WGF2940TCE | C270618 | Resistor_SMD:R_0402_1005Metric |
| R5 | 17.8R | 3 dB pi pad, series, 1 % | UNI-ROYAL | 0402WGF178JTCE | C247125 | Resistor_SMD:R_0402_1005Metric |
| R6 | 294R | 3 dB pi pad, shunt, 1 % | UNI-ROYAL | 0402WGF2940TCE | C270618 | Resistor_SMD:R_0402_1005Metric |
| C6 | 100pF | input DC block, C0G 50 V | Murata | GRM1555C1H101JA01D | C77177 | Capacitor_SMD:C_0402_1005Metric |
| L2 | 56nH | input series match inductor, multilayer, 5 % | Murata | LQG15HS56NJ02D | C162544 | Inductor_SMD:L_0402_1005Metric |
| R7 | 220R | input stabilising shunt resistor (AC-coupled by C7), 1 % | UNI-ROYAL | 0402WGF2200TCE | C25091 | Resistor_SMD:R_0402_1005Metric |
| C7 | 10nF | AC coupling of R7 to ground (no DC load on the base bias), X7R 50 V | Murata | GRM155R71H103KA88D | C77019 | Capacitor_SMD:C_0402_1005Metric |
| L1 | 56nH | VCC1 (stage-1 collector / interstage) inductor, multilayer, 5 %, 300 mA | Murata | LQG15HS56NJ02D | C162544 | Inductor_SMD:L_0402_1005Metric |
| R8 | 120R | damping resistor across L1 (stability 40-90 MHz and VCC1 loop), 1 % | UNI-ROYAL | 0402WGF1200TCE | C25079 | Resistor_SMD:R_0402_1005Metric |
| C20 | 100pF | VCC1 RF bypass at the cold end of L1, C0G 50 V | Murata | GRM1555C1H101JA01D | C77177 | Capacitor_SMD:C_0402_1005Metric |
| C3 | 100nF | VCC1 decoupling, X7R 50 V | Murata | GRM155R71H104KE14D | C77020 | Capacitor_SMD:C_0402_1005Metric |
| R2 | 1.96k | VEN1 bias resistor (Iccq1 ~62 mA), 1 % | UNI-ROYAL | 0402WGF1961TCE | C70427 | Resistor_SMD:R_0402_1005Metric |
| R3 | 6.04k | VEN2 bias resistor (Iccq2 ~186 mA), 1 % | UNI-ROYAL | 0402WGF6041TCE | C25913 | Resistor_SMD:R_0402_1005Metric |
| C1 | 1nF | VEN1 decoupling at pin 16, C0G | Murata | GRM1555C1H102JA01D | C76947 | Capacitor_SMD:C_0402_1005Metric |
| C2 | 1nF | VEN2 decoupling at pin 15, C0G | Murata | GRM1555C1H102JA01D | C76947 | Capacitor_SMD:C_0402_1005Metric |
| R9 | 100k | ENABLE pull-down (PA off while the host pin is floating / host unpowered) | UNI-ROYAL | 0402WGF1003TCE | C25741 | Resistor_SMD:R_0402_1005Metric |
| R1 | 100k | SHUTDOWN pull-down (as on the existing board: low = operate) | UNI-ROYAL | 0402WGF1003TCE | C25741 | Resistor_SMD:R_0402_1005Metric |
| R10 | 0R | BIAS pin feed from V2 (datasheet: via external resistor, EVB uses 0R) | UNI-ROYAL | 0402WGF0000TCE | C17168 | Resistor_SMD:R_0402_1005Metric |
| C21 | 1nF | BIAS pin decoupling, C0G | Murata | GRM1555C1H102JA01D | C76947 | Capacitor_SMD:C_0402_1005Metric |
| D1 | SMF5.0A | TVS 5.0 V stand-off: hot-plug / ESD clamp, conducts on reverse polarity (host supply must be current-limited) | Littelfuse | SMF5.0A | C151296 | Diode_SMD:D_SOD-123F |
| C5 | 10uF | bulk decoupling, X5R 10 V 0603 | Murata | GRM188R61A106KE69D | C77044 | Capacitor_SMD:C_0603_1608Metric |
| C23 | 10uF | bulk decoupling, X5R 10 V 0603 | Murata | GRM188R61A106KE69D | C77044 | Capacitor_SMD:C_0603_1608Metric |
| C24 | 100nF | V2 decoupling, X7R 50 V | Murata | GRM155R71H104KE14D | C77020 | Capacitor_SMD:C_0402_1005Metric |
| FB1 | 22R@100MHz 6A | ferrite bead isolating the RF bypass from the bulk capacitors, DCR 10 mohm | Murata | BLM21PG220SN1D | C88993 | Inductor_SMD:L_0805_2012Metric |
| C4 | 1nF | RF bypass at the cold end of L4, C0G 50 V | Murata | GRM1555C1H102JA01D | C76947 | Capacitor_SMD:C_0402_1005Metric |
| C22 | 100pF | RF bypass at the cold end of L4, C0G 50 V | Murata | GRM1555C1H101JA01D | C77177 | Capacitor_SMD:C_0402_1005Metric |
| JP1 | V1=V2 | solder jumper joining V1 and V2 for single-supply use (as existing board) | - | - | - | Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm |
| L4 | 27.3nH | collector feed / shunt match inductor, air core, 4.4 A, 5 % | Coilcraft | 0908SQ-27NJLC | C19191622 | custom 0908SQ land pattern (see spec) |
| C10 | 180pF | shunt C at the pads (vendor value), C0G 50 V, 2 % | Murata | GRM1555C1H181GA01D | C237508 | Capacitor_SMD:C_0402_1005Metric |
| C11 | 180pF | shunt C at the pads (vendor value), C0G 50 V, 2 % | Murata | GRM1555C1H181GA01D | C237508 | Capacitor_SMD:C_0402_1005Metric |
| C12 | DNP (0-22pF) (DNP) | bench-trim position at the feed node, C0G 50 V | Murata | GJM1555C1H100GB01D | C85873 | Capacitor_SMD:C_0402_1005Metric |
| L5A | 12.1nH | series match inductor (2 in parallel = 6.05 nH), air core, 4.4 A, 2 % | Coilcraft | 0908SQ-12NGLC | C20417069 | custom 0908SQ land pattern (see spec) |
| L5B | 12.1nH | series match inductor (2 in parallel = 6.05 nH), air core, 4.4 A, 2 % | Coilcraft | 0908SQ-12NGLC | C20417069 | custom 0908SQ land pattern (see spec) |
| C13 | 82pF | shunt C intermediate node, C0G/NP0 100 V 0603, 5 % | YAGEO | CC0603JRNPO0BN820 | C113795 | Capacitor_SMD:C_0603_1608Metric |
| C14 | 82pF | shunt C intermediate node (bench-tune part), C0G/NP0 100 V 0603, 5 % | YAGEO | CC0603JRNPO0BN820 | C113795 | Capacitor_SMD:C_0603_1608Metric |
| L6 | 21.5nH | series inductor of trap 1, air core, 2 % | Coilcraft | 0908SQ-22NGLC | C20417032 | custom 0908SQ land pattern (see spec) |
| C15 | 3.3pF | trap capacitor across L6 (notch ~600 MHz), C0G 100 V 0603, +-0.25 pF | Samsung | CL10C3R3CC81PNC | C16194729 | Capacitor_SMD:C_0603_1608Metric |
| C16 | 43pF | shunt C, C0G 100 V 0603, 1 % | Murata | GCM1885C2A430FA16D | C1517830 | Capacitor_SMD:C_0603_1608Metric |
| L7 | 21.5nH | series inductor of trap 2, air core, 2 % | Coilcraft | 0908SQ-22NGLC | C20417032 | custom 0908SQ land pattern (see spec) |
| C17 | 15pF | trap capacitor across L7 (notch ~280 MHz, bench-tune part), NP0 100 V 0603, 1 % | YAGEO | CC0603FRNPO0BN150 | C527040 | Capacitor_SMD:C_0603_1608Metric |
| C18 | 10pF | shunt C, NP0 100 V 0603, 1 % | YAGEO | CC0603FRNPO0BN100 | C576764 | Capacitor_SMD:C_0603_1608Metric |
| C19 | 1nF | output DC block, C0G 100 V 0603 | Murata | GRM1885C2A102JA01D | C162257 | Capacitor_SMD:C_0603_1608Metric |
| RT1 | 10k NTC | board temperature sensor next to U1 (B 3380 K), to test pad TP1 | Murata | NCU15XH103F6SRC | C333993 | Resistor_SMD:R_0402_1005Metric |
| TP1 | NTC | test pad for RT1 (host ADC with its own pull-up) | - | - | - | TestPoint:TestPoint_Pad_D1.0mm |
| H1 | M2 | mounting hole, plated, grounded | - | - | - | MountingHole:MountingHole_2.2mm_M2_DIN965_Pad |
| H2 | M2 | mounting hole, plated, grounded | - | - | - | MountingHole:MountingHole_2.2mm_M2_DIN965_Pad |
