# 08 Frequency-lock controllers (`fll_ctrl`, `idac_ctrl`, `idac_err_dec`)

**What they are.** The digital logic that closes the frequency loop: it reads the TDC code, compares it with the frequency word, and drives the oscillator band bits and the current DAC.
Verilog in [`rtl/`](rtl). The Yosys schematics are drawn from that code (not Cadence). They are large gate-level drawings, so open the SVG to zoom.

## fll_ctrl: coarse band search

![fll_ctrl](schematics/fll_ctrl.png)

A **5-bit successive-approximation (binary) search** of the oscillator band (`coarse`), followed by the fine loop and lock detection. It starts at the middle band (16), compares the TDC code with the frequency word and halves the step each time (16, 8, 4, 6, 7, 6 in the simulated example). Five decisions land on band 6. While it searches it holds `vctrl` at mid-rail (`vpreset`). After each band change it ignores `SKIP_UPD` = 2 updates. Then it enables the fine loop (`fine_en`) and declares `locked` after `LOCK_M` = 4 consecutive updates inside the dead zone. If the fine loop times out (`FINE_TO_UPD` = 80 updates) it retries (`RETRIES` = 1) and then raises `fail`. Written for this project.

## idac_err_dec and idac_ctrl: fine loop

![idac_ctrl](schematics/idac_ctrl.png)

![idac_err_dec](schematics/idac_err_dec.png)

- **`idac_err_dec`** (combinational) computes err = code - frequency word. If |err| is within the dead zone (0 to 3 LSB, set by `dz_lsb`) both outputs are zero. Otherwise the magnitude is scaled by a selectable gain (x1.00, x0.75, x0.50 or x1.25), clipped to 31, and sent to `up` (err > 0: the oscillator is too slow, so the DAC sources and `vctrl` rises) or `dn` (err < 0). 20000 random checks, 0 errors.
- **`idac_ctrl`** wraps it with one output register stage, so the analog DAC switches are driven straight from flip-flops. It guarantees that `up` and `dn` are never both non-zero, that they change only on an update edge (except to go to zero), that they are zero during reset, in the dead zone and while the code is invalid, and that the configuration is frozen while it is enabled. The system uses gain x0.5.
- `fll_ctrl` above decides when the loop is locked (`LOCK_M` = 4 updates in the dead zone).
- `idac_ctrl` and `idac_err_dec` came from the project runbook unchanged.

![idac_ctrl closed loop, 12 cases](simulation/idac_ctrl_closed_loop_12_cases.png)

![Band search and fine lock in the system](simulation/system_band_search_and_fine_lock.png)

## Results

- Closed loop: 12 cases, 0 failures.
- With gain x0.5 every case locks in 8-10 updates (427-533 ns). With gain x1.0 one case needs 51 updates (2.72 us). The system uses x0.5.
- The band search needs five decisions and lands on band 6. The fine loop then removes the remaining error.

## OpenROAD (sky130hd, 75 MHz)

| Design | Cells | Area | Worst slack | Violations |
|---|---|---|---|---|
| `fll_ctrl` | 269 | 2537 um2 | +7.65 ns | 0 setup, 0 hold, 0 routing |
| `idac_ctrl` | 565 | 5649 um2 | +2.75 ns | 0 setup, 0 hold, 0 routing |

At 150 MHz `idac_ctrl` **fails** (slack -1.42 ns): `openroad/at_150MHz_trial/idac_ctrl`.

| Placement | Routing | Clock tree | GDS |
|---|---|---|---|
| ![](openroad/idac_ctrl/pictures/01_openroad_idac_ctrl_final_placement.png) | ![](openroad/idac_ctrl/pictures/02_openroad_idac_ctrl_final_routing.png) | ![](openroad/idac_ctrl/pictures/03_openroad_idac_ctrl_final_clocks.png) | ![](openroad/idac_ctrl/pictures/04_gds_idac_ctrl_full.png) |

(`idac_ctrl` shown; `fll_ctrl` has the same set in `openroad/fll_ctrl/pictures`.) Note: `idac_err_dec` is synthesised inside `idac_ctrl`, so it has no separate OpenROAD run.
