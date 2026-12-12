# Dual-band output-match study (one GRF5604, 136–174 + 420–450 MHz)

Needs the single-band fits (`sim/vhf/out/device_fit.json`, `sim/uhf/out/device_fit.json`) and, for
script 02, the vendor S-parameter files in `sim/device/`.

    python3 01_architectures.py > out/01_log.txt        # optimise each arrangement (about 15 min, 4 cores)
    python3 01b_more.py > out/01b_log.txt                # 4-section fixed network, single-band references
    python3 02_input_interstage.py "<key>"               # input / VCC1 network for both bands
    python3 03_recommended.py "<key>" ...                # power tables, switch stress, antenna budget, plot

Keys are the entries of `out/architectures.json`. Summary: `docs/dualband-study.md`.
