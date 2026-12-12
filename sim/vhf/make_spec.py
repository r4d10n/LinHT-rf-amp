#!/usr/bin/env python3
"""Writes hw/vhf/design_spec.yaml (machine-readable implementation spec for the
layout phase) and out/bom_table.md from the design values in network.py, so the
spec, the report BOM and the simulations cannot drift apart."""
import os, yaml
from network import OUT_VALUES, IN_VALUES, VCC1_VALUES, GEO, HERE
from parts import SQ0908, SQ0908_LCSC

C0402 = "Capacitor_SMD:C_0402_1005Metric"; C0603 = "Capacitor_SMD:C_0603_1608Metric"
R0402 = "Resistor_SMD:R_0402_1005Metric"; L0402 = "Inductor_SMD:L_0402_1005Metric"

def pf(x): return f"{x*1e12:g}pF"
def sq_fp(L):
    srf, dcr, irms, D, A = SQ0908[L]
    return dict(name=("Parts:0908SQ-23N" if L == 23.0 else None),
                custom_land_pattern=dict(source="Coilcraft Doc 617-2 (0908SQ)", pads=2, pad_size_mm=[0.64, 2.80],
                                         pad_center_to_center_mm=D, body_mm=[A, 2.13, 1.83],
                                         note="same pattern as repo footprint Parts:0908SQ-23N (pads at +-0.95 mm) with pad x = +-%.3f mm" % (D / 2)))
def comp(ref, value, desc, mfr, mpn, lcsc, fp, pins, **kw):
    d = dict(ref=ref, value=value, description=desc, manufacturer=mfr, mpn=mpn, lcsc=lcsc)
    if isinstance(fp, dict):
        d["footprint"] = fp["name"]; d["custom_land_pattern"] = fp["custom_land_pattern"]
    else:
        d["footprint"] = fp
    d["pins"] = pins; d.update(kw); return d

L5v, L5n = OUT_VALUES["L5"]
comps = [
 comp("U1", "GRF5604", "2-stage InGaP HBT PA, QFN-16 3x3 mm, EP 1.7x1.7 mm", "Guerrilla RF", "GRF5604", None,
      "Parts:QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm_ThermalVias",
      {"1": "SHUTDOWN", "2": "GND", "3": "RFIN_DEV", "4": "RFIN_DEV", "5": "GND", "6": "GND", "7": "GND", "8": "GND",
       "9": "RFOUT_DEV", "10": "RFOUT_DEV", "11": "GND", "12": "BIAS", "13": "VCC1_DEV", "14": "GND", "15": "VEN2", "16": "VEN1", "17": "GND"},
      pin_names={"1": "VSHDN", "2": "GND/NC", "3": "RF_IN", "4": "RF_IN", "5": "GND/NC", "6": "GND/NC", "7": "GND/NC", "8": "GND/NC",
                 "9": "RF_OUT/VCC2", "10": "RF_OUT/VCC2", "11": "GND/NC", "12": "BIAS", "13": "VCC1", "14": "GND/NC", "15": "VEN2", "16": "VEN1", "17": "EP (GND, thermal)"},
      note="pin map checked against datasheet pin table (p.3) and pin-out drawing (p.2); not stocked at LCSC -> consigned"),
 comp("J1", "SIGNALS", "1x6 2.54 mm pin header (same pinout as the existing UHF board)", "generic", "PinHeader 1x06 2.54mm", None,
      "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", {"1": "SHUTDOWN", "2": "ENABLE", "3": "V1", "4": "GND", "5": "V2", "6": "GND"}),
 comp("J2", "RF IN", "SMA edge-launch jack", "Amphenol RF", "132289", "C3172723", "Connector_Coaxial:SMA_Amphenol_132289_EdgeMount", {"1": "RF_IN", "2": "GND"}),
 comp("J3", "RF OUT", "SMA edge-launch jack", "Amphenol RF", "132289", "C3172723", "Connector_Coaxial:SMA_Amphenol_132289_EdgeMount", {"1": "RF_OUT", "2": "GND"}),
 # ---- input
 comp("R4", "294R", "3 dB pi pad, shunt, 1 %", "UNI-ROYAL", "0402WGF2940TCE", "C270618", R0402, {"1": "RF_IN", "2": "GND"}),
 comp("R5", "17.8R", "3 dB pi pad, series, 1 %", "UNI-ROYAL", "0402WGF178JTCE", "C247125", R0402, {"1": "RF_IN", "2": "IN_PAD"}, note="LCSC stock low; any 17.8R 1% 0402"),
 comp("R6", "294R", "3 dB pi pad, shunt, 1 %", "UNI-ROYAL", "0402WGF2940TCE", "C270618", R0402, {"1": "IN_PAD", "2": "GND"}),
 comp("C6", pf(IN_VALUES["C6"]), "input DC block, C0G 50 V", "Murata", "GRM1555C1H101JA01D", "C77177", C0402, {"1": "IN_PAD", "2": "IN_BLK"}),
 comp("L2", "56nH", "input series match inductor, multilayer, 5 %", "Murata", "LQG15HS56NJ02D", "C162544", L0402, {"1": "IN_BLK", "2": "RFIN_DEV"}),
 comp("R7", "220R", "input stabilising shunt resistor (AC-coupled by C7), 1 %", "UNI-ROYAL", "0402WGF2200TCE", "C25091", R0402, {"1": "RFIN_DEV", "2": "R7_C7"}),
 comp("C7", "10nF", "AC coupling of R7 to ground (no DC load on the base bias), X7R 50 V", "Murata", "GRM155R71H103KA88D", "C77019", C0402, {"1": "R7_C7", "2": "GND"}),
 # ---- VCC1 / interstage
 comp("L1", "56nH", "VCC1 (stage-1 collector / interstage) inductor, multilayer, 5 %, 300 mA", "Murata", "LQG15HS56NJ02D", "C162544", L0402, {"1": "VCC1_DEV", "2": "V1"}),
 comp("R8", "120R", "damping resistor across L1 (stability 40-90 MHz and VCC1 loop), 1 %", "UNI-ROYAL", "0402WGF1200TCE", "C25079", R0402, {"1": "VCC1_DEV", "2": "V1"}),
 comp("C20", "100pF", "VCC1 RF bypass at the cold end of L1, C0G 50 V", "Murata", "GRM1555C1H101JA01D", "C77177", C0402, {"1": "V1", "2": "GND"}),
 comp("C3", "100nF", "VCC1 decoupling, X7R 50 V", "Murata", "GRM155R71H104KE14D", "C77020", C0402, {"1": "V1", "2": "GND"}),
 # ---- enable / bias
 comp("R2", "1.96k", "VEN1 bias resistor (Iccq1 ~62 mA), 1 %", "UNI-ROYAL", "0402WGF1961TCE", "C70427", R0402, {"1": "ENABLE", "2": "VEN1"}),
 comp("R3", "6.04k", "VEN2 bias resistor (Iccq2 ~186 mA), 1 %", "UNI-ROYAL", "0402WGF6041TCE", "C25913", R0402, {"1": "ENABLE", "2": "VEN2"}),
 comp("C1", "1nF", "VEN1 decoupling at pin 16, C0G", "Murata", "GRM1555C1H102JA01D", "C76947", C0402, {"1": "VEN1", "2": "GND"}),
 comp("C2", "1nF", "VEN2 decoupling at pin 15, C0G", "Murata", "GRM1555C1H102JA01D", "C76947", C0402, {"1": "VEN2", "2": "GND"}),
 comp("R9", "100k", "ENABLE pull-down (PA off while the host pin is floating / host unpowered)", "UNI-ROYAL", "0402WGF1003TCE", "C25741", R0402, {"1": "ENABLE", "2": "GND"}),
 comp("R1", "100k", "SHUTDOWN pull-down (as on the existing board: low = operate)", "UNI-ROYAL", "0402WGF1003TCE", "C25741", R0402, {"1": "SHUTDOWN", "2": "GND"}),
 comp("R10", "0R", "BIAS pin feed from V2 (datasheet: via external resistor, EVB uses 0R)", "UNI-ROYAL", "0402WGF0000TCE", "C17168", R0402, {"1": "V2", "2": "BIAS"}),
 comp("C21", "1nF", "BIAS pin decoupling, C0G", "Murata", "GRM1555C1H102JA01D", "C76947", C0402, {"1": "BIAS", "2": "GND"}),
 # ---- supply
 comp("D1", "SMF5.0A", "TVS 5.0 V stand-off: hot-plug / ESD clamp, conducts on reverse polarity (host supply must be current-limited)", "Littelfuse", "SMF5.0A", "C151296",
      "Diode_SMD:D_SOD-123F", {"1": "V2", "2": "GND"}, pin_names={"1": "K", "2": "A"}),
 comp("C5", "10uF", "bulk decoupling, X5R 10 V 0603", "Murata", "GRM188R61A106KE69D", "C77044", C0603, {"1": "V2", "2": "GND"}),
 comp("C23", "10uF", "bulk decoupling, X5R 10 V 0603", "Murata", "GRM188R61A106KE69D", "C77044", C0603, {"1": "V2", "2": "GND"}),
 comp("C24", "100nF", "V2 decoupling, X7R 50 V", "Murata", "GRM155R71H104KE14D", "C77020", C0402, {"1": "V2", "2": "GND"}),
 comp("FB1", "22R@100MHz 6A", "ferrite bead isolating the RF bypass from the bulk capacitors, DCR 10 mohm", "Murata", "BLM21PG220SN1D", "C88993",
      "Inductor_SMD:L_0805_2012Metric", {"1": "V2", "2": "VCC2_RF"}),
 comp("C4", "1nF", "RF bypass at the cold end of L4, C0G 50 V", "Murata", "GRM1555C1H102JA01D", "C76947", C0402, {"1": "VCC2_RF", "2": "GND"}),
 comp("C22", "100pF", "RF bypass at the cold end of L4, C0G 50 V", "Murata", "GRM1555C1H101JA01D", "C77177", C0402, {"1": "VCC2_RF", "2": "GND"}),
 comp("JP1", "V1=V2", "solder jumper joining V1 and V2 for single-supply use (as existing board)", "-", "-", None,
      "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", {"1": "V1", "2": "V2"}),
 # ---- output match + harmonic filter
 comp("L4", "27.3nH", "collector feed / shunt match inductor, air core, 4.4 A, 5 %", "Coilcraft", "0908SQ-27NJLC", SQ0908_LCSC[27.3], sq_fp(27.3), {"1": "RFOUT_DEV", "2": "VCC2_RF"}),
 comp("C10", pf(OUT_VALUES["C10"]), "shunt C at the pads (vendor value), C0G 50 V, 2 %", "Murata", "GRM1555C1H181GA01D", "C237508", C0402, {"1": "RFOUT_DEV", "2": "GND"}),
 comp("C11", pf(OUT_VALUES["C11"]), "shunt C at the pads (vendor value), C0G 50 V, 2 %", "Murata", "GRM1555C1H181GA01D", "C237508", C0402, {"1": "RFOUT_DEV", "2": "GND"}),
 comp("C12", "DNP (0-22pF)", "bench-trim position at the feed node, C0G 50 V", "Murata", "GJM1555C1H100GB01D", "C85873", C0402, {"1": "RFOUT_DEV", "2": "GND"}, dnp=True),
 comp("L5A", f"{L5v}nH", "series match inductor (2 in parallel = 6.05 nH), air core, 4.4 A, 2 %", "Coilcraft", "0908SQ-12NGLC", SQ0908_LCSC[12.1], sq_fp(12.1), {"1": "RFOUT_DEV", "2": "OUT_MID"}),
 comp("L5B", f"{L5v}nH", "series match inductor (2 in parallel = 6.05 nH), air core, 4.4 A, 2 %", "Coilcraft", "0908SQ-12NGLC", SQ0908_LCSC[12.1], sq_fp(12.1), {"1": "RFOUT_DEV", "2": "OUT_MID"}),
 comp("C13", pf(OUT_VALUES["C13"]), "shunt C intermediate node, C0G/NP0 100 V 0603, 5 %", "YAGEO", "CC0603JRNPO0BN820", "C113795", C0603, {"1": "OUT_MID", "2": "GND"}),
 comp("C14", pf(OUT_VALUES["C14"]), "shunt C intermediate node (bench-tune part), C0G/NP0 100 V 0603, 5 %", "YAGEO", "CC0603JRNPO0BN820", "C113795", C0603, {"1": "OUT_MID", "2": "GND"}),
 comp("L6", "21.5nH", "series inductor of trap 1, air core, 2 %", "Coilcraft", "0908SQ-22NGLC", SQ0908_LCSC[21.5], sq_fp(21.5), {"1": "OUT_MID", "2": "OUT_F1"}),
 comp("C15", pf(OUT_VALUES["C15"]), "trap capacitor across L6 (notch ~600 MHz), C0G 100 V 0603, +-0.25 pF", "Samsung", "CL10C3R3CC81PNC", "C16194729", C0603, {"1": "OUT_MID", "2": "OUT_F1"}),
 comp("C16", pf(OUT_VALUES["C16"]), "shunt C, C0G 100 V 0603, 1 %", "Murata", "GCM1885C2A430FA16D", "C1517830", C0603, {"1": "OUT_F1", "2": "GND"}),
 comp("L7", "21.5nH", "series inductor of trap 2, air core, 2 %", "Coilcraft", "0908SQ-22NGLC", SQ0908_LCSC[21.5], sq_fp(21.5), {"1": "OUT_F1", "2": "OUT_F2"}),
 comp("C17", pf(OUT_VALUES["C17"]), "trap capacitor across L7 (notch ~280 MHz, bench-tune part), NP0 100 V 0603, 1 %", "YAGEO", "CC0603FRNPO0BN150", "C527040", C0603, {"1": "OUT_F1", "2": "OUT_F2"}),
 comp("C18", pf(OUT_VALUES["C18"]), "shunt C, NP0 100 V 0603, 1 %", "YAGEO", "CC0603FRNPO0BN100", "C576764", C0603, {"1": "OUT_F2", "2": "GND"}),
 comp("C19", "1nF", "output DC block, C0G 100 V 0603", "Murata", "GRM1885C2A102JA01D", "C162257", C0603, {"1": "OUT_F2", "2": "RF_OUT"}),
 # ---- telemetry / mechanical
 comp("RT1", "10k NTC", "board temperature sensor next to U1 (B 3380 K), to test pad TP1", "Murata", "NCU15XH103F6SRC", "C333993", R0402, {"1": "NTC", "2": "GND"}),
 comp("TP1", "NTC", "test pad for RT1 (host ADC with its own pull-up)", "-", "-", None, "TestPoint:TestPoint_Pad_D1.0mm", {"1": "NTC"}),
 comp("H1", "M2", "mounting hole, plated, grounded", "-", "-", None, "MountingHole:MountingHole_2.2mm_M2_DIN965_Pad", {"1": "GND"}),
 comp("H2", "M2", "mounting hole, plated, grounded", "-", "-", None, "MountingHole:MountingHole_2.2mm_M2_DIN965_Pad", {"1": "GND"}),
]

nets = [
 dict(name="RF_IN", cls="RF_50R", note="J2 centre to pad; 50 ohm microstrip/GCPW"),
 dict(name="IN_PAD", cls="RF_50R"), dict(name="IN_BLK", cls="RF_50R"),
 dict(name="RFIN_DEV", cls="RF_50R", note="pins 3+4 tied together; carries the base bias DC - no DC path to ground allowed"),
 dict(name="R7_C7", cls="RF_50R", note="internal node of the R7+C7 damper; keep it short"),
 dict(name="VCC1_DEV", cls="RF_50R", note="pin 13, interstage node, <= 0.2 A; short, away from the output inductors"),
 dict(name="RFOUT_DEV", cls="RF_LOWZ_HIGH_CURRENT", note="pins 9+10: ~2 ohm node, 2.6 A peak RF + 2 A DC; geometry is part of the match (see placement)"),
 dict(name="OUT_MID", cls="RF_LOWZ_HIGH_CURRENT", note="~25 ohm node, 1.7 A rms"),
 dict(name="OUT_F1", cls="RF_50R"), dict(name="OUT_F2", cls="RF_50R"), dict(name="RF_OUT", cls="RF_50R"),
 dict(name="VCC2_RF", cls="HIGH_CURRENT", note="2.3 A DC; cold end of L4"),
 dict(name="V2", cls="HIGH_CURRENT", note="2.3 A DC, >= 1.5 mm wide or pour"),
 dict(name="V1", cls="POWER", note="<= 0.2 A"),
 dict(name="BIAS", cls="POWER"),
 dict(name="VEN1", cls="CONTROL"), dict(name="VEN2", cls="CONTROL"), dict(name="ENABLE", cls="CONTROL"), dict(name="SHUTDOWN", cls="CONTROL"),
 dict(name="NTC", cls="CONTROL"),
 dict(name="GND", cls="GND", note="solid L2 plane under all RF; EP + all GND/NC pins"),
]

spec = dict(
 title="LinHT GRF5604 VHF power amplifier module, 136-174 MHz, 5 V",
 revision="A (electrical design phase; all RF performance figures are predictions - see docs/vhf/design-report.md)",
 source_of_truth="sim/vhf/network.py (values) and sim/vhf/make_spec.py (this file is generated; do not edit by hand)",
 operating_conditions=dict(
     supply_v=dict(nominal=5.0, min=4.75, abs_max=5.25, note="every 0.1 V of drop costs ~0.17 dB; no series protection element is fitted for this reason"),
     supply_current_a=dict(quiescent=0.25, typical_tx=1.9, max_design=2.5),
     rf_input_dbm=dict(nominal=7.5, abs_max=10.0, note="with the 3 dB pad; device-plane equivalent +3.5 / +6 dBm (datasheet limit under 3.5:1 load VSWR)"),
     frequency_mhz=[136, 174],
     predicted_output_dbm=dict(typ_25C=[37.1, 37.3], pessimistic_model_min=37.0, at_85C_base=[36.5, 36.7]),
     sequencing="V1/V2 first, then ENABLE high, then RF; RF off, ENABLE low, then supply off (GRF AN006). R9 keeps ENABLE low when undriven."),
 connectors=dict(
     J1=dict(type="1x6 2.54 mm header", pinout={1: "SHUTDOWN (>=1.8 V = off, <=0.8 V = on, 100k pull-down)", 2: "ENABLE (5 V = on; sets Iccq through R2/R3; 100k pull-down)",
                                               3: "V1 (VCC1, 5 V, 0.2 A)", 4: "GND", 5: "V2 (VCC2 + BIAS, 5 V, 2.5 A)", 6: "GND"},
             note="identical to the existing UHF board"),
     J2=dict(type="SMA edge launch", function="RF input, 50 ohm"), J3=dict(type="SMA edge launch", function="RF output, 50 ohm"),
     TP1=dict(type="test pad", function="NTC 10k to GND (optional telemetry)")),
 components=comps, nets=nets,
 options=dict(
     input_pad={"0 dB (not recommended)": "R5 = 0R, R4/R6 DNP, and R7 MUST be changed to 150R", "3 dB (default)": "R4 = R6 = 294R, R5 = 17.8R",
                "6 dB": "R4 = R6 = 150R, R5 = 37.4R"},
     linear_bias="R2 = 2.43k, R3 = 3.0k -> Iccq ~416 mA (vendor 'linear' bias); not needed for FM/M17/4FSK",
     r7_dc_coupled="vendor EVB DC-couples its 500R; if bias start-up problems are seen, C7 may be replaced by 0R (then R7 draws ~6 mA from the base bias)",
     l5_alternative="one part fewer: single 0908SQ-8N1 (C20417057) on the L5A pads, L5B DNP, with C10=C11=150pF, C13=56pF, C14=62pF, C15=13pF, C16=33pF, C17=15pF, C18=6.2pF. Same predicted worst-model power (37.06 dBm) and 2nd harmonic -72 dBc, but the pad-plane load (about 2.1-j1.35 ohm) and the 2f0 termination are further from the vendor-measured operating point, so the prediction is less well anchored. Bench option."),
 placement=dict(
     reference_geometry_mm=dict(
         description="distances along the RF path as simulated (centre of pad to centre of pad); these are part of the tuned network",
         u1_pads_to_C10_C11=dict(length=GEO["pad_c1"], trace_width=0.36, note="50-ohm-wide trace as on the vendor EVB (80 mil); C10 and C11 on opposite sides of the trace at the same point"),
         C10_C11_to_feed_node=dict(length=GEO["c1_feed"], trace_width=1.0, note="C12 footprint and L4 pin 1 at this node"),
         feed_node_to_L5=dict(length=GEO["feed_l5"], trace_width=1.0),
         L5_to_C13_C14=dict(length=GEO["l5_c2"], trace_width=1.0),
         C13_C14_to_L6=dict(length=GEO["c2_l6"], trace_width=0.36), L6_to_C16=dict(length=GEO["l6_c3"], trace_width=0.36),
         C16_to_L7=dict(length=GEO["c3_l7"], trace_width=0.36), L7_to_C18=dict(length=GEO["l7_c4"], trace_width=0.36),
         C18_to_C19=dict(length=GEO["c4_blk"], trace_width=0.36), C19_to_J3=dict(length=GEO["blk_sma"], trace_width=0.36, note="any length of 50 ohm line is acceptable here"),
         tolerance="+-0.3 mm on each (Monte-Carlo assumption); the first two segments are the critical ones"),
     must_sit_at_pins=["C10, C11 (1.8 mm from pads 9/10, shortest possible ground return: 2 vias per ground pad into L2)",
                       "R7 + C7 within 2 mm of pads 3/4", "L1 || R8 within 1.5 mm of pad 13, C20 directly at the cold end of L1", "C1 at pad 16, C2 at pad 15, C21 at pad 12",
                       "C4 + C22 directly at the cold end of L4 (via-in-pad or 2 vias each)"],
     inductor_rules=["L5A/L5B side by side, axes parallel, gap 1.0-1.5 mm (mutual coupling is included in the +-5 % tolerance)",
                     "L4 axis perpendicular to L5; L6 perpendicular to L5 and L7 perpendicular to L6 (alternate orientations along the chain) or >= 3 mm centre-to-centre",
                     "L6/L7 >= 5 mm from U1 input side and from L1/L2; input and output halves on opposite sides of U1 as on the existing board",
                     "no ground pour, traces or vias under the 0908SQ bodies on L1 (top copper keep-out = body outline + 0.3 mm); L2 ground plane stays solid",
                     "C15 across L6 and C17 across L7 with the shortest loop (place the 0603 beside the coil between its two pads' ends)"],
     ground_vias=["via fence (0.3 mm drill, pitch <= 2.5 mm) along both sides of every RF trace and around the board edge",
                  ">= 2 ground vias at every shunt capacitor ground pad of C10, C11, C13, C14, C16, C18, C4, C22",
                  "U1 EP: 9 thermal vias 0.3 mm (existing footprint) + ring of >= 16 ground vias within 3 mm of the package, GND/NC pins tied to the EP copper on L1"],
     keepouts=["no copper on any layer other than L2 ground under the RFOUT_DEV / OUT_MID traces (reference plane = L2)",
               "keep V2/VCC2_RF pours away from the RF_IN side; route ENABLE/SHUTDOWN/NTC on the bottom layer or far from the output filter",
               "bottom layer under U1: exposed (no mask) ground island >= 10 x 10 mm for the thermal interface"]),
 board=dict(
     outline_mm=dict(min_width=46.0, recommended_width=50.0, min_height=20.0, note="existing board is 40 x 20 mm; the output chain needs ~22 mm from U1 to the SMA land (L5A/B, L6, L7 at alternating orientation) and the input ~12 mm. Height unchanged. Estimate - layout phase decides."),
     layers=4, stackup="JLC04101H-7628 or similar: L1 signal, 0.2 mm prepreg (er ~4.4), L2 solid GND, core, L3 GND/power, L4 GND + thermal island; 1 oz outer copper",
     thickness_mm=dict(recommended=0.8, acceptable=1.0, note="thinner board lowers the EP-to-heatsink thermal resistance (9.2 vs 11.5 C/W for the via array alone)"),
     z0="50 ohm microstrip on 0.2 mm prepreg = 0.36 mm trace (as existing board); low-Z segments 1.0 mm wide",
     max_component_height_mm=2.1, mounting="2 x M2 as existing board; edge-launch SMA on the two short edges"),
 thermal=dict(
     dissipation_w=dict(die_typ=3.3, die_design=4.1, matching_parts=1.0, total_design=5.1, quiescent=1.24),
     limits=dict(package_base_max_c=85, tj_max_c=190, theta_jc_stage2_c_per_w=20, theta_jc_stage1_c_per_w=80, junction_rise_stage2_c=73),
     requirements=["EP pad to heat-sink surface (vias + interface): <= 6 C/W (0.8 mm board, 9 x 0.3 mm vias filled with solder or plated shut, via ring, bare bottom island, <= 0.5 mm gap pad >= 3 W/mK)",
                   "heat sink / enclosure to ambient for package base <= 85 C: with 6 C/W board path: 4.0 C/W (40 C ambient, CW), 2.0 C/W (50 C, CW), 8.0 / 4.1 C/W at 50 % duty, 12.1 / 6.2 C/W at 33 % duty (40 / 50 C)",
                   "with a 1.0 mm board and unfilled vias (16 C/W) continuous key-down at full power is NOT possible within the 85 C base limit: limit duty or power",
                   "RT1 lets the host fold back power: start derating at 75 C board temperature"]),
 bench_tuning=dict(order=["C12 (0 / 4.7 / 10 / 15 / 22 pF) and, if needed, C10/C11 160 <-> 180 pF: reactance at the pads -> peak Psat at 155 MHz",
                         "C14 (68 / 75 / 82 / 91 / 100 pF): resistance level at the pads -> trades power against current/efficiency, flattens the band edges",
                         "C17 (13 / 15 / 16 pF): 280 MHz trap -> minimise the 2nd harmonic of 136-145 MHz"],
                   secondary="L1 (47-68 nH) only if the gain or the saturated power tilts across the band; R7/R8 must not be increased"),
)
os.makedirs(os.path.join(HERE, "..", "..", "hw", "vhf"), exist_ok=True)
path = os.path.normpath(os.path.join(HERE, "..", "..", "hw", "vhf", "design_spec.yaml"))
with open(path, "w") as fh:
    fh.write("# GENERATED by sim/vhf/make_spec.py - edit network.py / make_spec.py, not this file.\n")
    yaml.safe_dump(spec, fh, sort_keys=False, width=160, allow_unicode=True)
# BOM table for the report
rows = ["| Ref | Value | Description | Manufacturer | MPN | LCSC | Footprint |", "|---|---|---|---|---|---|---|"]
for c in comps:
    fp = c["footprint"] or "custom 0908SQ land pattern (see spec)"
    rows.append(f"| {c['ref']} | {c['value']}{' (DNP)' if c.get('dnp') else ''} | {c['description']} | {c['manufacturer']} | {c['mpn']} | {c['lcsc'] or '-'} | {fp} |")
open(os.path.join(HERE, "out", "bom_table.md"), "w").write("\n".join(rows) + "\n")
# consistency checks
netnames = {n["name"] for n in nets}; used = {v for c in comps for v in c["pins"].values()}
assert used == netnames, (used - netnames, netnames - used)
assert len({c["ref"] for c in comps}) == len(comps)
print(f"wrote {path} ({len(comps)} components, {len(nets)} nets) and out/bom_table.md")
