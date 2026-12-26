# IDAC: current DAC and its controller

The IDAC is the actuator of the fine frequency loop. A digital controller reads the TDC error and writes a code. The analog DAC turns the code into a current of up to about +/- 1.9 mA that charges or discharges the loop filter.

## Interface

| Signal | Direction | Meaning |
|---|---|---|
| `up[4:0]` | controller to DAC | Source magnitude. The DAC pushes current into the loop filter and `vctrl` rises |
| `dn[4:0]` | controller to DAC | Sink magnitude. `vctrl` falls |
| `idac_en`, `bias_rdy` | both ways | The controller outputs a non-zero code only when the bias is ready |
| `iout` | DAC out | Current into the loop filter, 60 uA per step |

`up` and `dn` are never both non-zero, and change only on an update edge (except to go to zero).

## Digital side: error to code

[`08_fll_controllers`](../08_fll_controllers)

- `idac_err_dec` (combinational): err = code - frequency word. Dead zone of 0 to 3 LSB gives zero. Otherwise the magnitude is scaled (x1.00, x0.75, x0.50 or x1.25, the system uses x0.5), clipped to 31, and routed to `up` or `dn`.
- `idac_ctrl`: wraps it with one output register stage, so the DAC switches are driven straight from flip-flops.
- Checks: 20000 random decoder checks and 12 closed-loop cases, 0 errors. OpenROAD (sky130hd): 565 cells, 5649 um2, +2.75 ns slack at 75 MHz; fails at 150 MHz (-1.42 ns).

![idac_ctrl schematic](../08_fll_controllers/schematics/idac_ctrl.png)

![12 closed-loop cases](../08_fll_controllers/simulation/idac_ctrl_closed_loop_12_cases.png)

## Analog side: code to current

[`04_current_dac`](../04_current_dac)

Five binary-weighted sink units and five source units, each a current source with a cascode switch, set by drivers and a bias network (15 uA reference, `rbias` = 15 kOhm).

![Current DAC core](../04_current_dac/schematics/idac_core.png)

| Metric | Target | Typical | Slow | Fast |
|---|---|---|---|---|
| Step, source / sink (uA) | 60 +/- 5 % | 61.0 / 60.4 | 62.2 / 60.8 | 61.4 / 60.6 |
| DNL / INL (LSB) | < 0.5 | 0.002 / 0.008 | 0.005 / 0.013 | 0.003 / 0.011 |
| Drift over 0.3-0.9 V | < 10 % | 2.2 % | **15.2 %** | 1.2 % |

![Transfer curve](../04_current_dac/simulation/transfer_curve.png)

Mismatch (100 runs): source step 61.3 +/- 3.1 uA, so a 5 % sigma against a 5 % target. Always monotonic, worst DNL 0.31 LSB. Layouts of the four transistor cells pass LVS and are not matched or common-centroid.

## Open items

- Slow-corner drift above 0.8 V is not fixed. Sweeping the bias resistor (9 to 17 kOhm) only trades drift against step size, and 15 kOhm was the best compromise.
- Larger current-source devices would reduce the mismatch spread.
- Reference currents are ideal sources in these runs.
