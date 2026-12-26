# 07 TDC digital logic (`tdc_slot`, `tdc_readout`, `tdc_cal`)

**What it is.** The digital half of the TDC: it times the measurement, turns the ring counters into the 10-bit code, and calibrates the ring.
Verilog in [`rtl/`](rtl). The Yosys schematics below are drawn from that code (not Cadence). Open the SVG to zoom.

## tdc_slot: measurement timing

![tdc_slot](schematics/tdc_slot.png)

A 2-bit slot counter on `fdiv`. **One measurement takes four `fdiv` cycles.** `slot3` opens the window, `in_win` = `fdiv` AND `slot3` is the input `IN` that makes the ring run fast, `strobe` (falling `fdiv` edge at the end of slot 3) samples the ring, and `upd` is high during slot 0, the loop update edge.

## tdc_readout: counters to code

![tdc_readout](schematics/tdc_readout.png)

The 7 sampled ring taps form a 14-state Johnson code, decoded to a phase 0-13. The position is 14 x (ring cycles) + phase. The ring cycles come from `cnt_a` or `cnt_b`, whichever counts furthest from the sampling instant, so a counter caught mid-increment is never used (a read one count early or late is corrected). The 10-bit `code` is the difference in position since the previous sample. While the loop is locked the code stays at 533, equal to the frequency word.

![Readout in the full system](simulation/tdc_readout_in_system.png)

![Readout unit test](simulation/tdc_readout_unit_test.png)

Unit test: 3002 checks, 0 errors, including counters read one count early or late.

## tdc_cal: ring calibration

![tdc_cal](schematics/tdc_cal.png)

After reset, a binary search first sets `trim_l` (with `IN` forced low) and then `trim_d` (with `IN` forced high), so that the ring advances the target number of states (14213 slow, 28426 fast) in 64 cycles of the 40 MHz reference. A final measurement derives the effective frequency word (`fcw_eff`), which reads 533 at 2.4 GHz.

![Calibration](simulation/tdc_calibration.png)

Each trim word steps 16, 24, 20, 18, 17, 16 and the slow count ends at 14213 (target 14213). Calibration takes about 22 us, most of the power-up time. **The model is built so that trim 16 is the correct answer**, so this shows the search logic works, not the accuracy of the analog trim.

## OpenROAD (sky130hd, 75 MHz)

| Design | Cells | Area | Worst slack | Violations |
|---|---|---|---|---|
| `tdc_slot` | 9 | 139 um2 | +3.16 ns | 0 setup, 0 hold, 0 routing |
| `tdc_readout` | 312 | 3013 um2 | +0.95 ns | 0 setup, 0 hold, 0 routing |
| `tdc_cal` | 808 | 7378 um2 | +10.56 ns | 0 setup, 0 hold, 0 routing |

At the plan's 150 MHz `tdc_readout` **fails** (slack -3.02 ns). The plan gives the readout only about 3 ns after its sample pulse; this library does not meet that.

Each design has a folder in [`openroad/`](openroad) with the routed netlist (`6_final.v`), DEF, **GDS** (`6_final.gds`), SDC, reports and a `pictures/` folder (placement, routing, clock tree, GDS overview and detail, voltage drop).

| Placement | Routing | Clock tree | GDS |
|---|---|---|---|
| ![](openroad/tdc_readout/pictures/01_openroad_tdc_readout_final_placement.png) | ![](openroad/tdc_readout/pictures/02_openroad_tdc_readout_final_routing.png) | ![](openroad/tdc_readout/pictures/03_openroad_tdc_readout_final_clocks.png) | ![](openroad/tdc_readout/pictures/04_gds_tdc_readout_full.png) |

(`tdc_readout` shown; the other two designs have the same set.) The 150 MHz trial is in `openroad/at_150MHz_trial`.
