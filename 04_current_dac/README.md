# 04 Current DAC (5 bit plus sign, 60 uA per step)

**What it is.** The fine-loop actuator. It sources (`up` code) or sinks (`dn` code) a current into the loop filter, which moves the oscillator control voltage up or down.

**Targets.** Step 60 uA +/- 5 %. Monotonic. DNL and INL below 0.5 LSB. Output drift below 10 % over 0.3-0.9 V.

## Circuit and how it works

![Current DAC core](schematics/idac_core.png)

The core is wide: see [`schematics/wide_circuit_parts`](schematics/wide_circuit_parts).

- **Units.** Five binary-weighted sink units (NMOS, `unit_nmos_sink`) and five binary-weighted source units (PMOS, `unit_pmos_source`). Unit `k` has multiplier 2^k. Each unit is a current-source transistor in series with a cascode switch. Cascoding keeps the current flat when the output voltage moves.
- **Drivers** (`driver_n`, `driver_p`). Convert the logic bits `dn[4:0]` and `up[4:0]` into the gate levels of the cascode switches. An off switch is held fully off, an on switch sits at the cascode bias level.
- **Bias.** A 15 uA reference sets the unit current. A resistor-and-diode branch (`rbias`, 15 kOhm after tuning) generates the cascode biases `vcasn` and `vcasp`, each decoupled with 20 pF.
- Full scale is about +/- 1.9 mA (31 steps).

| | |
|---|---|
| ![](schematics/unit_nmos_sink.png) | ![](schematics/unit_pmos_source.png) |
| sink unit | source unit |
| ![](schematics/driver_n.png) | ![](schematics/driver_p.png) |
| sink driver | source driver |

## Simulation and results

![Transfer curve](simulation/transfer_curve.png)

![Output current against output voltage](simulation/output_current_vs_voltage.png)
*(matplotlib plot drawn from saved results; shaded band is the required range)*

| Metric | Target | Typical | Slow | Fast |
|---|---|---|---|---|
| Step, source / sink (uA) | 60 +/- 5 % | 61.0 / 60.4 | 62.2 / 60.8 | 61.4 / 60.6 |
| DNL / INL (LSB) | < 0.5 | 0.002 / 0.008 | 0.005 / 0.013 | 0.003 / 0.011 |
| Drift over 0.3-0.9 V | < 10 % | 2.2 % | **15.2 % (fails above about 0.8 V)** | 1.2 % |

Mismatch Monte Carlo (100 runs): source step 61.3 +/- 3.1 uA, sink 60.6 +/- 2.1 uA. That 5 % sigma is wide for a 5 % target, so larger current-source devices would help. Worst DNL 0.31 LSB, always monotonic. Reference currents are ideal here.

`rbias` was chosen by sweeping 9, 11, 13, 15 and 17 kOhm at the slow corner (`results/idac_rbias13k.*`, `idac_tune_*`): 15 kOhm gave the least drift with the step still close to 60 uA.

## Layout

| ![](layout/layout_unit_n.png) | ![](layout/layout_unit_p.png) | ![](layout/layout_driver_n.png) | ![](layout/layout_driver_p.png) |
|---|---|---|---|
| unit n | unit p | driver n | driver p |

Not matched and no common centroid. LVS matches for all four. DRC is clean except one flag on `unit_p` (floating substrate, because the cell has no ground of its own). Reports: [`layout/assura_reports`](layout/assura_reports).

## Files

`netlists/` and `logs/` (`idac_codes_*`, `idac_compl_*`, `idac_tune_*`, `mc_idac`), `results/`, `scripts/idac.py`, `scripts/idac_tune.py`, [`inference_from_block_report.txt`](inference_from_block_report.txt).
