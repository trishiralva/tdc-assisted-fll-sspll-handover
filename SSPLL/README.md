# SSPLL: sub-sampling PLL (Team 3)

After the FLL has put the oscillator within about 1 MHz of 2.4 GHz, the sub-sampling PLL locks its **phase** to the reference. A sub-sampling detector samples the fast oscillator waveform directly with the slow reference clock, with no divider in the loop, which keeps in-band phase noise low.

> **Status.** The SSPD schematic in this repository is the first placeholder. It is not the circuit used in the closed-loop run and **not Team 3's design**. The working detector is a netlist, with its core drawn as `sspd_loop` in `../design_files/2_Virtuoso_Library`.

## The loop

```
reference clock --> SSPD (sampling switches + Gm) --> current --> loop filter (R1 + C) --> vctrl --> oscillator --> back to the SSPD
```

| Part | Role | Folder |
|---|---|---|
| SSPD: sampling switches and holding capacitors | Sample the oscillator at the reference edge | [`06_phase_detector_sspd`](../06_phase_detector_sspd) |
| Gm stage (differential pair, enable switch, mirror) | Turns the sampled difference into a current | [`06_phase_detector_sspd`](../06_phase_detector_sspd) |
| Loop filter with R1 | R1 is bypassed during the FLL and switched in at handover | [`05_loop_filter`](../05_loop_filter) |
| Oscillator fine input `vctrl` | The only input the SSPLL moves (band bits stay fixed) | [`01_oscillator_vco`](../01_oscillator_vco) |
| Handover FSM: `ssl_en`, `r1_byp`, `com_qsspd` | Switches the loop on, off and back | [`09_handover_controller_and_system`](../09_handover_controller_and_system) |

## Switching between the loops

`handover_fsm` waits for the FLL to be locked with an idle DAC, then sets `r1_byp` = 0 (R1 in) and `ssl_en` = 1 (SSPD on). After `PHASE_WAIT` = 60 reference cycles it enters `TRACK`. If the phase error leaves the SSPD range (`com_qsspd`) or the TDC frequency monitor sees an error above 4 codes twice in a row, it returns to `UNLOCK` and `RELOCK`. In the unit test the SSPD is switched on within 3 reference cycles (75 ns) of the lock flag.

![State diagram](../09_handover_controller_and_system/diagrams/state_diagram.svg)

## Transistor-level closed loop

Cadence Spectre. Transistors: oscillator, divide-by-32, current DAC, loop filter, phase detector. Behavioural: TDC, fine-loop arithmetic, handover decision, pulse timing. Coarse band set by hand.

![Closed loop, typical corner](../09_handover_controller_and_system/simulation/transistor_level_closed_loop_typical.png)

![Closed loop, three corners](../09_handover_controller_and_system/simulation/closed_loop_3_corners.png)

| Corner | Handover | Final frequency | Phase spread, last 0.5 us | VCTRL |
|---|---|---|---|---|
| Typical | 0.37 us | 2400.020 MHz | 0.1 deg | 0.666 V |
| Fast | 1.07 us | 2400.015 MHz | 0.4 deg | 0.697 V |
| Slow | 0.48 us | 2400.032 MHz | 1.3 deg, after about 4 us | **0.375 V**, near the bottom of the 0.35-0.85 V window |

At the slow corner the oscillator's fine gain is 26 MHz/V, six times weaker than planned, so the loop is slow.

## What it took to make the detector lock

See the table in [`06_phase_detector_sspd`](../06_phase_detector_sspd/README.md): sample the unused tap buffers, keep the Gm on and steer its output, AC-couple and re-bias the inputs at 0.55 V, and use a 12 uA bias with a 6.5 ns connection pulse.

## Open items

- Replace the placeholder with Team 3's detector and re-run the closed loop.
- Register `com_qsspd` (it has no synchroniser) and the FSM outputs to the analog side (they are decoded combinationally and could glitch).
- Only the core of the working phase detector has a Virtuoso schematic (`sspd_loop`). Its AC coupling and output switches do not.
