# Design files

The editable source files of the design in one place, sorted by tool. Analog blocks are in GPDK090 (90 nm, 1.2 V) with Cadence.
Digital blocks are Verilog, simulated in Cadence Incisive and laid out with OpenROAD on sky130 (the open flow has no 90 nm library).

| Folder | Contents |
|---|---|
| [`1_Verilog_RTL`](1_Verilog_RTL) | 8 design files and 5 testbenches. Run `bash run_all.sh` |
| [`2_Virtuoso_Library`](2_Virtuoso_Library) | Cadence library `DVD_PBL_G90_REPORT`: 16 cells with schematic and symbol, 10 of them with layout. SKILL scripts and white-background pictures |
| [`3_Spectre_Netlists`](3_Spectre_Netlists) | Spectre input files of every analog block, and of the closed loop in TT, SS and FF |
| [`4_Analog_Layout_GPDK090`](4_Analog_Layout_GPDK090) | GDS of the 10 laid-out cells, layout script, Assura DRC and LVS results |
| [`5_Digital_Layout_OpenROAD_sky130`](5_Digital_Layout_OpenROAD_sky130) | Settings, constraints, netlist, DEF, GDS and reports of the 7 digital blocks |
| [`6_Python_Run_Scripts`](6_Python_Run_Scripts) | Scripts that write the netlists, run Spectre and measure the results |
| [`7_Results_and_Logs`](7_Results_and_Logs) | Measured results and simulator logs |

## Open the Virtuoso library

1. Copy the folder `2_Virtuoso_Library/DVD_PBL_G90_REPORT` to a machine that has Virtuoso and GPDK090.
2. Add `DEFINE DVD_PBL_G90_REPORT /your/path/DVD_PBL_G90_REPORT` to `cds.lib`. It must also define `gpdk090`, `analogLib` and `basic`.
3. Open Library Manager. Top-level blocks: `sro_v`, `ring7`, `saff`, `div32`, `idac_core`, `loop_filter`, `sspd_loop`.

## Run a Spectre netlist

Change the path in the `include` line near the top to your own GPDK090 model file, then run `spectre file.scs`.
For the closed loop, keep `fll_beh.va` in the same folder as `loop_TT.scs`. It is a long run (tens of minutes to hours).

## Know before use

- **The PDK is not included**, because it is licensed. You need your own GPDK090 installation.
- **Schematics match the simulations.** They were netlisted and compared with the simulated circuits:
  [`schematic_vs_simulated_netlist_check.txt`](2_Virtuoso_Library/schematic_vs_simulated_netlist_check.txt).
- **Two phase detector cells.** `sspd` is the first version. `sspd_loop` has the switch and capacitor sizes used in the closed loop.
  The AC coupling and output steering switches around it exist only in the closed-loop netlists.
- **The complete closed loop has no Virtuoso schematic.** It is a Spectre netlist, and its TDC, frequency-loop arithmetic and handover
  decision are a behavioural model (`fll_beh.va`).
- **Layout.** The 10 cells pass Assura LVS. DRC is clean except one floating-substrate message in `unit_p`. The Assura runs were done on
  layouts drawn by the same script. Blocks with resistors or capacitors, and the full chip, have no layout, and no post-layout simulation was done.
- **sky130, not 90 nm.** Area, power and speed of the OpenROAD layouts are not 90 nm results.
- Files whose names contain `tune`, `quick` or `ring_limit` are sizing trials, not the final circuit.
