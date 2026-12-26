# 06 Sub-sampling phase detector (SSPD) with Gm stage

**What it is.** The phase detector of the sub-sampling PLL (Team 3's block). It samples the 2.4 GHz oscillator with the reference clock and turns the sampled error into a current for the loop filter.

> **Important.** The schematic here is the **first placeholder**, kept for reference. It is **not** the circuit used in the closed loop and **not** Team 3's design. The working version is a netlist (`../09_handover_controller_and_system/netlists/loop_TT.scs`, written by `scripts/loop.py`) whose core is drawn as the cell `sspd_loop` in `../design_files/2_Virtuoso_Library`.

## Circuit and how it works (placeholder)

![SSPD placeholder](schematics/sspd_placeholder.png)

1. **Sampling.** Switches sample the two oscillator phases onto holding capacitors. While the reference is high the nodes follow the input. When it falls they hold.
2. **Gm (transconductor).** A differential pair (`MIP`/`MIN`) turns the held voltage difference into a current. It has a tail current source (`MT`) with an enable switch (`MEN`) and a PMOS mirror load (`ML1`/`ML2`) that makes a single output current `iout`.

## Simulation and results (placeholder)

![Output current against phase](simulation/output_current_vs_phase_cadence.png)

| Phase (deg) | 0 | 45 | 90 | 135 | 180 | 225 | 270 | 315 |
|---|---|---|---|---|---|---|---|---|
| Sampled difference (V) | -0.038 | 0.477 | 0.690 | 0.495 | 0.036 | -0.468 | -0.680 | -0.483 |
| Output (uA) | -13.9 | 78.1 | 79.5 | 78.5 | 24.4 | -77.9 | -79.2 | -78.1 |

The output is about +79 uA from 45 to 135 degrees and -78 uA from 225 to 315 degrees. It is not zero at 0 degrees (-14 uA) or 180 degrees (+24 uA).

## The working version (netlist only)

The closed-loop run needed four changes to the placeholder before it locked:

| Problem found in simulation | Fix |
|---|---|
| Sampling the ring nodes dragged the oscillator from 2.38 to 1.83 GHz | Sample the unused tap-buffer outputs, with 4x smaller switches |
| Pulsing the tail current left the output sourcing after each pulse (constant offset) | Keep the Gm on and switch its output to `vctrl` or to a dummy node (`gmo`) |
| Inputs sat near 1 V, so the NMOS pair could not sink current | AC-couple and re-bias at 0.55 V (offset then about 0.1 uA) |
| Capture range (about 1 MHz) smaller than the FLL dead zone (+/- 4.5 MHz) | Bias 12 uA and a 6.5 ns connection pulse |

At the slow corner the oscillator's fine gain is only 26 MHz/V, which weakens this loop six times, so it settles in about 4 us instead of under 1 us.

## Files

`netlists/blk_sspd_<phase>.scs`, `logs/`, `results/extra_blocks.txt`, `scripts/extra.py` (placeholder), `scripts/loop.py` (working version), [`inference_from_block_report.txt`](inference_from_block_report.txt).
