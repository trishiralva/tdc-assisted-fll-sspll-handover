# 03 Divide-by-32 (five TSPC divide-by-2 cells)

**What it is.** Divides the oscillator output by 32. At 2.4 GHz the result `fdiv` is 75 MHz. It is the clock of all the fast digital logic.

## Circuit and how it works

![Divide-by-32](schematics/div32.png)

Five identical divide-by-2 cells in a chain (`ck` to `c2`, `c4`, `c8`, `c16`, `fdiv`).

![TSPC divide-by-2 cell](schematics/tspc_divide_by_2.png)

Each cell is a **TSPC** (true single-phase clock) D flip-flop with its D input tied to its own inverted output, so it toggles on every clock. It needs no complementary clock, which keeps it fast and small. There are five PMOS and six NMOS devices per cell.

## Simulation and results

![Divider waveforms](simulation/waveforms.png)

| Metric | Result |
|---|---|
| Ratio at 1.6, 2.4 and 3.4 GHz input, three corners | exactly 32 (9 of 9 runs) |
| Duty cycle of `fdiv` | 50.1-50.5 % |
| Supply current | 92-245 uA, rising with input frequency |

Frequencies above 3.4 GHz were not tried, although the fast-corner oscillator can reach 4.83 GHz.

## Layout

| ![](layout/layout_tspc2.png) | ![](layout/layout_div32.png) |
|---|---|
| divide-by-2 cell | divide-by-32 |

Both pass Assura LVS and DRC: [`layout/assura_reports`](layout/assura_reports).

## Files

`netlists/` and `logs/` (`div32_<corner>_<MHz>`), `results/div32.json`, `results/div32.txt`, `scripts/div.py`, [`inference_from_block_report.txt`](inference_from_block_report.txt).
