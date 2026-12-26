# CADENCE_KIT_G90: easy step-by-step guide

**Project:** DVD_PBL, TDC-assisted FLL and SSPLL handover controller.

**Technology:** GPDK090 (Cadence Virtuoso, Spectre, Xcelium AMS).

**Kit version:** v1, 06 Dec 2026. It goes with the design plans `G90_00` to `G90_04`.

This kit contains every circuit of the project as ready-to-run files:

- 22 transistor-level cells (189 MOS instances).
- SKILL scripts that draw these cells as wired Virtuoso schematics.
- Spectre testbenches for every block.
- Verilog-A models.
- The full digital RTL.
- An AMS system top.
- Python scripts that turn simulation output into the numbers the plan asks for.

---

## What has already been checked, and what has not

| Checked here, without Cadence (`bash tests/run_selftests.sh`) | Result |
|---|---|
| Every cell: no floating nets, no duplicate names | PASS (22 cells) |
| Schematic-vs-netlist comparator (self-test) | PASS |
| SKILL/OCEAN files: brackets balanced | PASS |
| Post-processing scripts on synthetic data with known answers (frequency, power, TDC codes and LSB, IDAC LSB/DNL/INL) | PASS |
| RTL regression with Icarus Verilog: TDC readout, handover FSM, FLL loop, and the **full-system behavioural test across 9 PVT combinations** (calibration, coarse search, fine lock, handover, tracking, 3 loss-of-lock/relock cycles, channel change) | **13/13 PASS** |

Nothing has been run in Spectre or Virtuoso yet. All transistor sizes are starting estimates. A Cadence-side file that has never been run is marked **TEMPLATE**: if it errors, read the message, fix the named item and run it again.

**Bugs the system simulation found and that are already fixed:**

1. The F_DIV watchdog sampled the 75 MHz F_DIV with the 40 MHz REF. This aliases: near 77–80 MHz the clock looks frozen and the watchdog fires falsely. The watchdog now uses an F_DIV/32 toggle.
2. A fine-only relock could settle with VCTRL at the edge of the IDAC compliance window. The new `vc_window` comparators send it back to the coarse search instead.
3. A stale "locked" signal caused a false handover on relock. The `armed` rule now prevents this.
4. TDC calibration took longer than the FSM's timeout. Calibration was shortened to about 8.4 µs and the timeout raised.

---

## Folder map

```
CADENCE_KIT_G90/
  README_STEPS.md          this guide
  setup/                   find_gpdk090.sh, kit.cfg, detect_models.py
  generator/gen_cells.py   THE single source of every transistor cell (edit sizes here)
  netlist/cells_g90.scs    generated Spectre subcircuits    (do not edit)
  netlist/cells_g90.json   generated cell database          (do not edit)
  skill/                   g90_build.il (schematic engine), cells_g90.il (generated), build_all.il, smoke_inv.il
  ocean/                   netlist_inv.ocn, netlist_all.ocn
  common/                  devices_g90.scs (nch/pch wrappers), corner.scs (written by run_tb.sh)
  veriloga/                tdc_stim.va, vco_band.va, ssl_ideal.va
  tb/block1_sro/           ring_limit, sro_v_start, sro_v_fvc, sro_v_fcode, sro_v_pn, sro_t
  tb/block2_tdc/           tdc_afe
  tb/block3_fll/           idac_dc, idac_compl, idac_step, div32
  tb/block4_system/ams/    top_ams.vams, amscf.scs, run_ams.sh
  rtl/tdc/                 tdc_slot, tdc_readout, tdc_counter, tdc_cal
  rtl/fll/                 idac_err_dec, idac_ctrl, fll_ctrl
  rtl/handover/            handover_fsm, dig_top (synthesis top of all digital logic)
  sim_rtl/                 testbenches + run_rtl_regression.sh (SIM=iverilog or SIM=xrun)
  scripts/                 run_tb.sh, measure.py, tdc_post.py, idac_post.py, compare_netlist.py, nutraw.py
  tests/                   run_selftests.sh, synthetic data generator, selftest_results.txt
```

### Cell list (library `SRO_TDC_FLL_G90`)

| Block | Cells |
|---|---|
| 1a SRO-V (main oscillator) | `sro_v_stage`, `sro_v_core`, `sro_v_obuf`, `sro_v_top` |
| 1b SRO-T (TDC ring) | `sro_t_core` |
| 2 TDC front end | `tdc_saff`, `tdc_afe`, `win_drv` |
| Divider | `tspc_div2`, `div32` |
| 3 FLL analog | `idac_unit_n`, `idac_unit_p`, `idac_drv_n`, `idac_drv_p`, `idac_pd`, `idac_bias`, `idac_core`, `tgate`, `loop_filter`, `vc_window` |
| Feasibility gate | `inv_min`, `ring3_min` |

---

## STEP 0: copy the kit to the Cadence machine (10 min)

From Windows (WSL terminal):

```bash
scp CADENCE_KIT_G90.zip <user>@<server>:~/
ssh -X <user>@<server>
unzip CADENCE_KIT_G90.zip && cd CADENCE_KIT_G90
source <your Cadence setup file>        # the same command you use before starting virtuoso
bash tests/run_selftests.sh             # optional: needs python3; the RTL part needs iverilog or skip it
```

If you use the VMware VM instead, copy the zip into the VM (shared folder or USB) and do the same.

**Work from the kit root.** Every command below assumes your current folder is `CADENCE_KIT_G90/`.

## STEP 1: find GPDK090 and fill in `setup/kit.cfg` (15 min)

```bash
bash setup/find_gpdk090.sh
```

The script prints the gpdk090 path, the Spectre model files and their **section names** (corners), the device cells, and the documentation PDFs. It also saves this to `results/pdk_audit.txt`.

Open `setup/kit.cfg` and fill in four items:

- `MODEL_FILE`: the full path of the Spectre `.scs` model file.
- `SECTIONS`: the corner names, for example `NN FF SS FS SF`.
- `NOMINAL`: the typical corner, for example `NN`.
- `VDD`: from the PDK manual (expected 1.2 V for the core devices).

If VDD is **not** 1.2 V, also change the `1.2` in `veriloga/*.va` defaults and in `tb/block4_system/ams/*`. The window references (0.35/0.85 V) and the loop-filter mid-rail (0.6 V) scale with VDD.

**Never edit anything inside the PDK.**

## STEP 2: make the library and one test cell (15 min)

Make sure `cds.lib` in the kit root contains `DEFINE gpdk090 <path>`, `DEFINE analogLib …` and `DEFINE basic …`. Easiest: `cp ~/cds.lib .` from your normal working folder. Then start Virtuoso **from the kit root**: `virtuoso &`.

In the **CIW** (the Virtuoso command window), type:

```
load("skill/smoke_inv.il")
```

This should print `[g90] SRO_TDC_FLL_G90/inv_min: 2 instances, 4 pins …`.

**If it errors:**

| Message | Fix in `skill/g90_build.il` (SETTINGS block) |
|---|---|
| `cannot open symbol for NMOS` | Set `g90NmosCell`/`g90PmosCell` to the cell names printed in STEP 1. |
| `has no terminal D (terminals: (…))` | Set `g90TermMap`, for example `'(("D" "d") ("G" "g") ("S" "s") ("B" "b"))`. |
| `cannot open … basic` | Add `DEFINE basic $CDSHOME/tools/dfII/etc/cdslib/basic` to `cds.lib`. |

Open `SRO_TDC_FLL_G90 / inv_min / schematic` and check by eye that the gates, drains and supplies are labelled.

## STEP 3: detect the exact model names (5 min)

```bash
ocean -nograph < ocean/netlist_inv.ocn
python3 setup/detect_models.py
```

This writes `common/devices_g90.scs` with the PDK's real model names and parameter set.

Then open `results/vnetlist/inv_min/netlist/input.scs`. Check that `MN0` has `w=200n l=100n`. If the width appears under another name (for example `fw`), set `g90PropW` in `g90_build.il` and repeat STEPs 2–3.

## STEP 4: draw ALL schematics and prove they are wired correctly (20 min)

In the CIW:

```
load("skill/build_all.il")
```

This builds all 22 cells bottom-up, with a symbol for each. Then, in the terminal:

```bash
ocean -nograph < ocean/netlist_all.ocn
python3 scripts/compare_netlist.py
```

`compare_netlist.py` compares, instance by instance, Virtuoso's netlist of each schematic with the generated hand netlist: every terminal, W, L and m. **Gate: `RESULT: ALL CELLS MATCH`.** This is the plan's proof that the schematics are properly wired and not just a picture.

If a symbol was not generated automatically, open the schematic and choose **Create → Cellview → From Cellview → OK**, then run `build_all.il` again.

## STEP 5: feasibility gate, the fastest ring in GPDK090 (10 min)

```bash
scripts/run_tb.sh tb/block1_sro/tb_ring_limit.scs                 # nominal corner
scripts/run_tb.sh tb/block1_sro/tb_ring_limit.scs SS 125 0.9      # slow corner
scripts/run_tb.sh tb/block1_sro/tb_ring_limit.scs FF -40 1.1      # fast corner
python3 scripts/measure.py results/tb_ring_limit_<corner>… --freq o1 --freq p1 --tstart 5n
```

Write the two frequencies per corner into plan file 00, §3.2.

- `o1` is the unloaded 3-stage minimum ring.
- `p1` is the 4-stage SRO-V ring without load.

Both will be far below 21.8 GHz. This is the measured evidence for designing at 2.4 GHz.

`run_tb.sh` arguments are: testbench, corner, temperature, and VDD scale. Results go to `results/<tb>_<corner>_<T>C_<VDD>V/`. To view waveforms in ViVA instead, put `FORMAT=psfascii` in front of the command and open the folder in ViVA (Tools → Results Browser).

## STEP 6: Block 1, the switched ring oscillators (gate G2)

| Run | Command (measure with `scripts/measure.py <result> …`) | Pass criterion (plan 01) |
|---|---|---|
| Start-up | `run_tb.sh tb/block1_sro/tb_sro_v_start.scs` → `--freq ckp --duty ckp --swing sip --supply VDD --vdd 1.2 --startup sip --ten 2n --tstart 30n` | Oscillates within 20 ns; duty 50 ± 2 % |
| f vs VCTRL | `tb_sro_v_fvc.scs` → `--freq ckp --tstart 25n --sweep "code=0,8,16,24,31 vc=0:1.2:0.1"` | Monotonic; K_VCO ≈ 150 MHz/V ± 30 % in 0.3–0.9 V; never stops |
| f vs band | `tb_sro_v_fcode.scs` → `--freq ckp --supply VDD --vdd 1.2 --tstart 25n --sweep "code=0:31:1"` | Monotonic; step 30–60 MHz; 2.4 GHz inside the range |
| PVT | Repeat f vs band at `SS 125 0.9` and `FF -40 1.1` | 2.4 GHz reachable at every corner |
| Phase noise | `FORMAT=psfascii run_tb.sh tb/block1_sro/tb_sro_v_pn.scs`, view in ViVA | Report L(1 MHz), L(10 MHz) to Team 3 |
| SRO-T | `tb_sro_t.scs` → `--freq t0 --tstart 15n --sweep "inval=0,1 tcode=0:31:1"` | Some trim code gives f_L ≈ 634.5 MHz and f_H ≈ 1269 MHz at every corner |

**If a cell misses its target:** change the size in `generator/gen_cells.py`. Then run, in order:

1. `python3 generator/gen_cells.py`
2. STEP 4 again (rebuild the schematics and compare)
3. The test again

Never edit the generated netlist or SKILL file by hand. Typical knobs:

- `MPB` m → base frequency.
- `MPC` W → band step.
- `RDEG` → K_VCO.
- `vwnl/vwpl` (latch ratio) → start-up.
- `MPL0`/`MPD0` W → SRO-T f_L/f_H.

## STEP 7: Block 2, the TDC (gate G3)

```bash
scripts/run_tb.sh tb/block2_tdc/tb_tdc_afe.scs
python3 scripts/tdc_post.py results/tb_tdc_afe_<…> --sweep tout=408p,412p,416.67p,421p,425p
```

Set `tcode` in the testbench to the SRO-T trim found in STEP 6 first.

The output gives, for each VCO period:

- the TDC codes, their mean and their noise;
- the measured f_L/f_H and the code the equations predict;
- the number of sampling errors;
- the **LSB in ps** (target 0.782 ps of T_OUT);
- the line **`tdc_readout parameters for this ring: MASK=… PH_DIR=… PH_OFS=…`**. Copy these three values into the parameters of `rtl/tdc/tdc_readout.v` (or pass them at instantiation in `dig_top.v`).

For **DNL/INL**, edit the `swp` line of the testbench to sweep about 60 tout values between 410p and 425p, then add `--dnl`.

**Gate:** codes 533 ± 1 at 416.67 ps; LSB within 2 %; 0 sampling errors beyond ±1 state; no missing codes.

## STEP 8: Block 3, IDAC, divider and FLL (gate G4)

| Run | Command | Pass criterion |
|---|---|---|
| IDAC DC | `run_tb.sh tb/block3_fll/tb_idac_dc.scs` → `python3 scripts/idac_post.py <result>` | I_LSB 60 µA ± 5 %; \|DNL\|, \|INL\| < 0.5; monotonic; source/sink within 5 % |
| Compliance | `tb_idac_compl.scs` → `idac_post.py <result> --compliance` | Each code within 10 % from 0.30 to 0.90 V |
| Steps on 76.5 pF | `tb_idac_step.scs` → `measure.py <result> --segments vout 1u 53.333n 6` | dV per update ≈ code × 41.8 mV; no glitch > 4 mV |
| Divider | `tb_div32.scs` → `measure.py <result> --freq fdiv --duty fdiv --freq c4 --tstart 20n --sweep "fin=1.6G,2.4G,3.4G"` | f_in/32 exactly; duty 50 %; works at 3.4 GHz at SS |
| Digital | `cd sim_rtl && SIM=xrun bash run_rtl_regression.sh` | 13/13 PASS in Xcelium (same as the iverilog result) |

These are the runbook's TB1/TB2/TB3 ported to GPDK090. The remaining runbook tests (leakage, PVT, Monte Carlo, floating inputs) use the same testbench with a different corner, temperature or VDD.

## STEP 9: Mixed-signal FLL, one transistor block at a time

Use the AMS top (STEP 10). Start with only `idac_core` and `loop_filter` as transistors and the rest behavioural. To do that, comment out `XVCO`, `XDIV` and `XTDC`, and add `veriloga/vco_band.va` plus the RTL ring model taken from `sim_rtl/tb_system.v`. Then add the transistor SRO-V and divider, then the TDC front end. Each addition is one config change, so a failure points to one block.

## STEP 10: Full system with the handover controller (gate G5)

```bash
scripts/run_tb.sh tb/block1_sro/tb_ring_limit.scs     # once, to write common/corner.scs
bash tb/block4_system/ams/run_ams.sh                  # TEMPLATE: first xrun -ams run may need flag fixes
```

Expected log line: `TRACK reached, handovers=1`. Probe `vctrl`, `coarse`, `up`/`dn`, `ho_state`, `ssl_en`, `r1_byp` and `track` in SimVision.

The disturbance and recovery scenarios are the ones in `sim_rtl/tb_system.v`. Copy its stimulus block into `top_ams.vams` once the simple run works. The supply-step disturbance becomes a `vsource` step on the VCO supply.

**Team 3:** replace `ssl_ideal.va` with your transistor SSPD/QSSPD/Gm cell, keeping the same pins: `ref en sip sin sqp sqn out com`.

## STEP 11: Optional: schematics of the digital blocks

- Import the RTL as functional views: `ihdl -param skill/ihdl.params -cdslib cds.lib rtl/*/*.v`. Create `skill/ihdl.params` as in runbook Appendix B.
- Synthesize `dig_top` with Genus to the 90 nm standard-cell library, then repeat the RTL regression on the netlist.
- Layout/DRC/LVS only if the course requires it (decision D5).

---

## Daily routine and record keeping

1. Every run writes `results/<name>/spectre.log` and a `measure.csv`. Put every number you quote in the report next to the result folder it came from.
2. Keep a `STATUS.md` in the kit root (date, step, result, folder). A new session, or a teammate, can resume from it.
3. To resize, edit only `generator/gen_cells.py`, then regenerate and rebuild. The schematic and the netlist can never drift apart, because `compare_netlist.py` would catch it.

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Spectre: `nch` model not found | STEP 3 not done, or `common/devices_g90.scs` still the placeholder |
| Spectre: unknown parameter `ad` (or similar) | Your PDK model is a subcircuit with other parameter names: delete them from `devices_g90.scs` |
| Ring does not start | Latch ratio too high: reduce `vwnl`/`vwpl` in `gen_cells.py` |
| `tdc_post.py` reports many sampling errors | Raise `--tsettle` to 4n, check the SAFF `vref` = VDD/2, check the restorer threshold |
| `measure.py`: "N sweep labels for M plots" | The `--sweep` text must list the values in the same order as the testbench's sweep |
| AMS: port mismatch | The `portmap autobus=yes` names must equal the subckt pin names in `netlist/cells_g90.scs` |
| Licence error | College Wi-Fi/VPN; rerun the same command, since all scripts can be repeated |
