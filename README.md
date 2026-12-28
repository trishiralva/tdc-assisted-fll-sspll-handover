# TDC-Assisted FLL and Sub-Sampling PLL Handover Controller (DVD_PBL G90)

A 2.4 GHz ring-oscillator frequency synthesiser built in two stages. A **TDC-assisted frequency-locked loop (FLL)** pulls the
oscillator to the right frequency quickly and then a **sub-sampling PLL (SSPLL)** takes over to lock the phase. A **handover
controller** decides when to switch from one loop to the other, and back again if lock is lost.

Analog blocks are designed in **GPDK090 (90 nm)** with Cadence Virtuoso, Spectre and Assura. Digital blocks are written in Verilog,
simulated in Cadence Incisive, and synthesised and placed-and-routed with **OpenROAD on sky130hd** (the open flow has no 90 nm platform).

## Team

| | |
|---|---|
| Trishir S Alva | D Swanith |
| Rushil Sachdeva | Nambi Narayana |
| Adit Somvanshi | Aaryan Bohra |
| Abhishek Gurlhosur | Aniket Tombare |
| Chirantan Hegde    |
## Why two loops?

A sub-sampling PLL gives low phase noise, but it can only pull in a frequency error of about 1 MHz. A ring oscillator drifts much further than
that with process, voltage and temperature. So the oscillator is first brought close to 2.4 GHz by a frequency loop that measures the
oscillator period with a time-to-digital converter (TDC), and only then is the phase loop switched on.

## How it works

![Block diagram split between the three teams](docs/architecture/team_block_diagram.png)

1. **Oscillator (SRO-V)** is a 4-stage current-fed ring. Five switched current sources set the coarse band (32 bands). A fine control voltage `vctrl` moves the frequency continuously.
2. **Divide-by-32** turns 2.4 GHz into `F_DIV` = 75 MHz, the clock of all fast digital logic.
3. **TDC** measures the oscillator period. A 7-stage ring runs fast while a window is open and slow the rest of each update, and the number of ring states it advances per update is proportional to the oscillator period. The 10-bit code has a step of 0.78 ps. At 2.4 GHz (416.67 ps) the code is **533**, the frequency word.
4. **TDC calibration** runs a binary search on two 5-bit trims until the ring advances 14213 states (slow speed) and 28426 states (fast speed) in 64 cycles of the 40 MHz reference.
5. **FLL controllers** compare the code with 533. A 5-bit **successive-approximation (binary) search** picks the coarse band (16, 8, 4, 6, 7, 6 in the simulated example). Then the **current DAC** (5 bit + sign, 60 uA per step) charges or discharges the **loop filter** to trim the fine control.
6. **Handover FSM** (`RESET → CAL → ACQ → HANDOVER → PSETTLE → TRACK`, with `UNLOCK → RELOCK` and `ERROR`) switches the loop filter resistor in and the **SSPD** on once the FLL is locked, and switches back if the phase detector goes out of range or the TDC frequency monitor sees an error above 4 codes twice in a row.
7. **SSPD** (sub-sampling phase detector with a Gm stage) samples the oscillator with the reference and drives a current into the loop filter. This block belongs to Team 3.

## Results at a glance

All numbers come from the run logs in each block folder (`results/`, `logs/`, `openroad/`). Typical, slow (125 C, -10 % VDD) and fast (-40 C, +10 % VDD) corners.

| Block | Target | Result | Status |
|---|---|---|---|
| Oscillator, 2.4 GHz inside band range | contained at all corners | typical 1.87-3.92 GHz, slow 1.45-2.48 GHz, fast 2.16-4.83 GHz | pass, slow corner has little margin |
| Oscillator fine gain | 150 MHz/V +/- 30 % | 168 typical, **26 slow, 253 fast** | fails at slow and fast |
| Oscillator band step near 2.4 GHz | 30-60 MHz | **78 MHz** | fails |
| Oscillator phase noise at 2.46 GHz | report | -75.0 dBc/Hz at 1 MHz, -96.4 at 10 MHz | reported |
| TDC code at 416.67 ps | 533 | 534.4 / 534.0 / 534.2 (typ / slow / fast) | pass |
| Divider ratio at 1.6, 2.4, 3.4 GHz | 32 | exactly 32, 9 of 9 runs | pass |
| Current DAC step | 60 uA +/- 5 % | 61.0 source, 60.4 sink (typical) | pass |
| Current DAC drift over 0.3-0.9 V | < 10 % | 2.2 % typical, 1.2 % fast, **15.2 % slow** | fails at slow |
| Loop filter capacitance | 76.5 pF | 76.6 pF | pass |
| Power-up to TRACK | - | about 26 us, of which calibration is about 22 us | simulated |
| -30 / +45 MHz disturbance | recover | 2.1-3.4 us at all corners | pass |
| -150 MHz disturbance | recover | typical 3.1 us, fast 3.5 us, **slow fails** (needs 2.55 GHz, oscillator tops out near 2.49 GHz) | fails at slow |
| Digital timing (75 MHz F_DIV) | meet | all 7 designs meet, `dig_top` +5.68 ns slack, 0 routing violations | pass |
| Digital timing at 150 MHz | - | `idac_ctrl` -1.42 ns, `tdc_readout` -3.02 ns | fails at 150 MHz |

## Known limitations (read before presenting)

- **Phase detector.** The SSPD in `06_phase_detector_sspd` is the first placeholder, **not** the circuit used in the transistor-level closed loop and **not** Team 3's design. The core of the working detector is the cell `sspd_loop` in [`design_files/2_Virtuoso_Library`](design_files/2_Virtuoso_Library). Its AC coupling and output switches exist only in the netlist (`09_handover_controller_and_system/netlists/loop_TT.scs`).
- **Oscillator start-up is untested.** Every oscillator simulation forces an initial state. A similar 4-stage ring in another build stayed stuck in 30 of 66 supply-ramp cases until a restart circuit was added. Run a supply ramp before relying on it.
- **Handover logic (from reading `handover_fsm.v`).** `com_qsspd` is used without a synchroniser, and the outputs to the analog side (`ssl_en`, `r1_byp` and others) are decoded combinationally from the state, so they could glitch. The simulations do not show either.
- **Slow corner** misses the oscillator fine gain, the band step, the current DAC drift and the -150 MHz recovery.
- **Ideal parts.** Reference currents are ideal sources. Resistors and capacitors are ideal `analogLib` parts. The TDC, the fine-loop arithmetic and the handover decision in the transistor-level closed loop are behavioural (`09_.../scripts/fll_beh.va`), and the coarse band is set by hand there.
- **Calibration** was verified on a model built so that trim 16 is correct. That shows the search logic works, not the accuracy of the analog trim.
- **Layout.** Ten transistor-only cells are laid out and pass Assura LVS (DRC clean except one floating-substrate flag on `unit_p`). Blocks with resistors or capacitors, and the top level, have no layout. No post-layout extraction was run.
- **sky130, not 90 nm.** Digital area, power and timing show the logic can be built, not what it would do in 90 nm. The GDS has not been DRC or LVS checked.
- **Not done:** a full transistor-level run including calibration and the coarse search, process (not only mismatch) Monte Carlo, post-layout re-simulation.

## Repository map

| Folder | Block | Contents |
|---|---|---|
| [`01_oscillator_vco`](01_oscillator_vco) | Oscillator (SRO-V) | schematics, simulation, layout, netlists, scripts |
| [`02_tdc_ring_and_sampler`](02_tdc_ring_and_sampler) | TDC analog front end | ring, sense-amplifier flip-flop |
| [`03_divider_by_32`](03_divider_by_32) | Divide-by-32 | five TSPC divide-by-2 cells |
| [`04_current_dac`](04_current_dac) | Current DAC | 5 bit + sign, units and drivers |
| [`05_loop_filter`](05_loop_filter) | Loop filter | 76.5 pF, preset and bypass switches |
| [`06_phase_detector_sspd`](06_phase_detector_sspd) | Sub-sampling phase detector | placeholder and the working loop |
| [`07_tdc_digital`](07_tdc_digital) | TDC digital | `tdc_slot`, `tdc_readout`, `tdc_cal` |
| [`08_fll_controllers`](08_fll_controllers) | FLL controllers | `fll_ctrl`, `idac_ctrl`, `idac_err_dec` |
| [`09_handover_controller_and_system`](09_handover_controller_and_system) | Handover FSM and top level | `handover_fsm`, `dig_top`, full-system and closed-loop results |
| [`FLL`](FLL) | System view: TDC-assisted frequency loop | how the blocks work together, results in the whole system |
| [`SSPLL`](SSPLL) | System view: sub-sampling PLL (Team 3) | phase loop, handover, transistor-level closed loop |
| [`IDAC`](IDAC) | System view: current DAC and controller | interface, analog and digital sides, results |
| [`design_files`](design_files) | Editable design files, sorted by tool | Verilog, Virtuoso library, Spectre netlists, analog and digital GDS, scripts, results |
| [`common`](common) | Shared | schematic generator, flow scripts, gate-level logs |
| [`docs`](docs) | Documents | architecture, reports, project plan |

Every block folder has the same layout: `README.md` (what it is, how it works), `schematics/`, `simulation/`, `layout/` (analog only),
`netlists/`, `logs/`, `results/`, `scripts/`, `rtl/` and `openroad/` (digital only).

## Where the pictures come from

| Kind | Tool |
|---|---|
| Analog schematics (white background) | Cadence Virtuoso, File > Export Image. The tool's pale colours were darkened afterwards so they read on white. Library rebuilt from `common/scripts/virtuoso_schematic_generation/build_neat.il`. |
| Digital schematics | Yosys and Graphviz, drawn from the Verilog (not Cadence). Open the SVG to zoom. |
| Analog waveforms | Cadence Virtuoso/ViVA captures from the package, plus result plots drawn with matplotlib from saved results (marked in each README). |
| Digital waveforms | Cadence SimVision |
| Placement, routing, clock tree, layout, voltage drop | OpenROAD GUI and KLayout |

## Reproducing

- Analog: `python scripts/<block>.py` needs Cadence Spectre (GPDK090 PDK) and writes into `results/` and `logs/`. `common/scripts/g90.py` holds corners and helpers. On the 32-bit VM used, Verilog-A needs `common/scripts/vm_va_fix.sh`.
- Digital: `common/scripts/rtl.sh` runs the Verilog tests in Incisive. `common/openroad_flow/` has the OpenROAD install and flow scripts (`install.sh`, `run_flow.sh`, `def2gds.py`, `gls.sh`).

## Documents

- [`docs/reports/DVD_PBL_Block_Report.pdf`](docs/reports/DVD_PBL_Block_Report.pdf): the block-by-block report, 57 pages.
- [`docs/reports/Schematics_white_background_analog.pdf`](docs/reports/Schematics_white_background_analog.pdf): all analog schematics, one per page.
- [`docs/reports/package_report`](docs/reports/package_report): the original design report with the decision log.
- [`docs/plan`](docs/plan): the project plan and specification documents.
