# FLL: TDC-assisted frequency-locked loop

The FLL brings the 2.4 GHz oscillator to the correct frequency, fast and without a phase reference. When it is locked the handover controller switches the sub-sampling PLL on ([`../SSPLL`](../SSPLL)).
This folder is the system view. Each block has its own folder with schematics, simulations and files.

![Whole circuit split between the three teams](../docs/architecture/team_block_diagram.png)

## The loop

```
oscillator  --ck-->  divide-by-32  --fdiv (75 MHz)-->  TDC window and counters
    ^                                                         |
    | band bits cb[4:0] (coarse)                               v  10-bit code (533 at 2.4 GHz)
    | vctrl (fine)                                      TDC digital readout
    |                                                          |
 loop filter  <--  current DAC  <--  idac_ctrl  <--  error = code - 533   <--  fll_ctrl (band search, lock detect)
```

1. **Measure.** The TDC counts how many ring states a 7-stage ring advances in one update (four `fdiv` cycles = 128 oscillator periods). The count is proportional to the oscillator period: 533 at 416.67 ps. See [`02_tdc_ring_and_sampler`](../02_tdc_ring_and_sampler) and [`07_tdc_digital`](../07_tdc_digital).
2. **Calibrate.** At power-up `tdc_cal` trims the ring so that the count scale is right (about 22 us).
3. **Coarse search.** `fll_ctrl` runs a 5-bit binary search on the oscillator band, five decisions (16, 8, 4, 6, 7, 6 in the simulation). See [`08_fll_controllers`](../08_fll_controllers) and [`01_oscillator_vco`](../01_oscillator_vco).
4. **Fine loop.** `idac_err_dec` and `idac_ctrl` turn the error into a current-DAC code. The DAC charges or discharges the 76.5 pF loop filter, which moves `vctrl`. Lock is declared after four updates inside the dead zone. See [`IDAC`](../IDAC), [`04_current_dac`](../04_current_dac) and [`05_loop_filter`](../05_loop_filter).
5. **Hand over.** `handover_fsm` waits for lock and an idle DAC, then starts the phase loop ([`09_handover_controller_and_system`](../09_handover_controller_and_system)).

## Blocks of the FLL

| Block | Folder | Result |
|---|---|---|
| Oscillator, coarse and fine control | [`01_oscillator_vco`](../01_oscillator_vco) | 2.4 GHz inside the range at all corners. Fine gain and band step miss their targets |
| TDC ring and sampler (analog) | [`02_tdc_ring_and_sampler`](../02_tdc_ring_and_sampler) | Code 534.4 / 534.0 / 534.2 for target 533 |
| Divide-by-32 | [`03_divider_by_32`](../03_divider_by_32) | Ratio exactly 32 at 1.6, 2.4 and 3.4 GHz |
| Current DAC (analog) | [`04_current_dac`](../04_current_dac) | Step 61.0 / 60.4 uA. Drift fails at the slow corner |
| Loop filter | [`05_loop_filter`](../05_loop_filter) | 76.6 pF for 76.5 pF target |
| TDC digital: `tdc_slot`, `tdc_readout`, `tdc_cal` | [`07_tdc_digital`](../07_tdc_digital) | Unit test 3002 checks, 0 errors. Timing met at 75 MHz |
| Controllers: `fll_ctrl`, `idac_ctrl`, `idac_err_dec` | [`08_fll_controllers`](../08_fll_controllers) | 12 closed-loop cases lock, 8-10 updates at gain x0.5 |

## FLL results in the whole system

Typical / slow / fast corners, Verilog with behavioural analog:

| Test | Typical | Slow | Fast |
|---|---|---|---|
| Power-up, calibrate and lock | 26.1 us | 26.3 us | 26.2 us |
| -30 MHz disturbance, recovery | 2.1 us | 3.4 us | 2.2 us |
| +45 MHz disturbance, recovery | 2.1 us | 3.4 us | 2.3 us |
| -150 MHz disturbance, recovery | 3.1 us | **fails** (needs 2.55 GHz, oscillator tops out near 2.49 GHz) | 3.5 us |

![Band search and fine lock in the system](../08_fll_controllers/simulation/system_band_search_and_fine_lock.png)

![Recovery from a -150 MHz disturbance](../09_handover_controller_and_system/simulation/system_minus150MHz_disturbance.png)

## Limitations specific to the FLL

- In the transistor-level closed loop the TDC, the fine-loop arithmetic and the handover decision are behavioural and the coarse band is set by hand. A full transistor-level run including calibration and the coarse search was not done.
- Calibration was checked on a model built so that trim 16 is correct. That tests the search logic, not the accuracy of the analog trim.
- The slow corner needs +46 % ring current step, more than the planned +/- 40 % trim range.
