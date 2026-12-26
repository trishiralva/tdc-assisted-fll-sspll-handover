# 05 Loop filter (76.5 pF with preset and bypass switches)

**What it is.** The integrator that sets the oscillator control voltage `vctrl`. During the FLL it is a plain integrating capacitor driven by the current DAC. During phase lock it adds a series resistor R1 so the loop is stable.

## Circuit and how it works

![Loop filter](schematics/loop_filter.png)

- **C1 + C2 = 76.5 pF.** The capacitance that integrates the DAC current.
- **R1.** Bypassed by a transmission gate (`byp`, `bypb`) during the FLL and switched in at handover (`r1_byp` from the FSM).
- **Preset switch.** Pulls `vctrl` to mid-rail (`vmid`) when `pre` is high, so every acquisition starts from the middle of the range.

## Simulation and results

![Preset and ramp](simulation/preset_and_ramp.png)

- The preset brings `vctrl` to mid-supply within 1 % in 60 ns. After release the voltage ramps linearly.
- A 60 uA step gives 0.783 V/us, so C = 76.6 pF (target 76.5 pF).
- The resistors and capacitors are ideal parts (`analogLib`), so there is no layout of this block.

## Files

`netlists/blk_loop_filter.scs`, `logs/`, `results/extra_blocks.txt`, `scripts/extra.py`, [`inference_from_block_report.txt`](inference_from_block_report.txt).
