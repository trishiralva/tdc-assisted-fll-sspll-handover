# 02 TDC analog front end (7-stage ring and sense-amplifier flip-flop)

**What it is.** The analog half of the time-to-digital converter. It turns the oscillator period into a number of ring states that the digital readout counts.

**Target.** Code **533** for a 416.67 ps period (2.4 GHz), in steps of 0.782 ps.

## Circuit and how it works

![7-stage ring](schematics/ring7.png)

The ring is wide: open [`schematics/wide_circuit_parts`](schematics/wide_circuit_parts) for three readable pieces.

- **Ring (`ring7`).** Seven inverters in a loop, each powered from a common rail `xt` that is fed by a current source and a 50 fF capacitor. The ring frequency therefore follows the supply current. Each stage also has a level restorer and an output buffer, so the taps `t1` to `t7` swing rail to rail.
- **Two speeds.** The ring runs at about 0.63 GHz or 1.27 GHz, chosen by the input `IN` (current `I_L` or `I_L + dI`). The two currents are set by two 5-bit trims (`trim_l`, `trim_d`) that the digital calibration adjusts.
- **How the period becomes a count.** `IN` is high for half of one `fdiv` period, which is 16 oscillator periods. One update lasts four `fdiv` cycles, which is 128 oscillator periods (112 slow, 16 fast). So the number of ring states advanced per update is proportional to the oscillator period. At 416.67 ps that is about 38 ring cycles of 14 states each, close to 533 states.
- **Sense-amplifier flip-flop (`saff`).** Samples the ring taps at the strobe with a fast, small clock-to-output delay.

![Sense-amplifier flip-flop](schematics/sampler_flipflop_saff.png)

## Simulation and results

![Ring simulation in Cadence](simulation/ring_cadence_simulation.png)

The ring switches cleanly between its two speeds inside the IN window.

![Ring frequency against bias current](simulation/ring_frequency_vs_bias_current.png)
*(matplotlib plot drawn from saved results)*

![Flip-flop waveforms](simulation/flipflop_waveforms.png)

| Metric | Target | Typical | Slow | Fast |
|---|---|---|---|---|
| Code at 416.67 ps | 533 | 534.4 | 534.0 | 534.2 |
| Step (ps of oscillator period) | 0.782 | 0.780 | 0.780 | 0.780 |
| Ring currents I_L / dI (uA) | - | 23.3 / 33.6 | 28.1 / 49.1 | 22.3 / 28.9 |
| Flip-flop | correct | 9 of 9 samples, at most 76 ps | - | - |

- The slow corner needs +46 % on the current step, more than the planned +/- 40 % trim range. Widen the trim range.
- Mismatch Monte Carlo (100 runs): ring 636.9 +/- 5.3 MHz low and 1270 +/- 9.7 MHz high. Flip-flop clock-to-output 77.9 +/- 2.3 ps, all samples correct.
- The ring bias currents are ideal sources, so no bias-circuit error is included.

## Layout

![Flip-flop layout](layout/layout_saff.png)

The ring has no layout. Assura reports for the flip-flop: [`layout/assura_reports`](layout/assura_reports).

## Files

`netlists/`, `logs/` (`tdc_sw_*`, `sro_t_fi_*`, `tdc_saff`, `mc_f_low`, `mc_f_high`, `mc_saff`), `results/` (`tdc*.json`, `mc_*.json`), `scripts/` (`tdc.py`, `extra.py`), [`inference_from_block_report.txt`](inference_from_block_report.txt).
