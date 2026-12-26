# SRO-TDC bias IDAC: specification (draft)

Project DVD_PBL · companion to `IDAC_Step1_Runbook.md` (Rev 2) · 11 Nov 2026, sampling instant and calibration timing updated

This is **not** the FLL loop IDAC (60 µA/LSB into VCTRL) described in the runbook. It is the small current DAC that biases the switched ring oscillator (SRO) of the TDC and sets its two frequencies, f_L and f_H.

## Why the SRO needs an IDAC at all

The TDC in the original design gets its time scale from a DLL locked to the 40 MHz reference. An SRO free-runs, so its time scale is only as accurate as its frequency. The FLL must land within ±1 LSB of FCW = 533, which means the TDC scale must be right to about 0.19%; this plan targets 0.1%. A ring oscillator varies by ±30–40% over PVT. The IDAC provides trim to bring f_L and f_H into range, and a calibration against the reference measures the remaining error so the RTL can correct it digitally.

## Design point (assumptions, to be replaced by Spectre data)

- gpdk045, VDD = 1.0 V, same as the runbook.
- Ring: 7-stage single-ended current-starved ring, current fed into its top (virtual-supply) node. 2N = 14 phase states per period.
- The SRO is switched to f_H only during the slot-3 F_DIV high phase (T_hi = 6.667 ns) and sampled once per update, at the **end of that window** (the F_DIV falling edge in slot 3). Samples are still 128 VCO cycles (53.33 ns) apart, so the code formula below is unchanged. Sampling here leaves 6.67 ns for the readout before the loop controller's update edge (runbook Rev 2, Section 3.3, contract T1). Sampling on the update edge itself would add a full update of loop delay, which the loop model shows does not lock.
- Because Ts is itself 128 VCO periods, the code is D = 2N(8·f_L + Δf)·T_hi. For 1 code per 12.5 ps with f_H = 2·f_L this gives **f_L ≈ 635 MHz, f_H ≈ 1.27 GHz**.
- Ring current estimated as I ≈ f·C·VDD with about 4 fF per stage including tap buffers. This is the least certain number; measure f-versus-I of the real ring first and rescale.

## Specification

| ID | Parameter | Target | Reason |
|---|---|---|---|
| R1 | Structure | PMOS source into the ring's top node: base current I_L always on, plus ΔI steered into the ring while IN = 1 | Ring must never stop (the SRO's advantage over GRO) |
| R2 | Base current I_L (nominal) | ≈ 18 µA (sets f_L ≈ 635 MHz) | Estimate from the design point |
| R3 | Switched current ΔI (nominal) | ≈ 18 µA (f_H ≈ 1.27 GHz, f_H/f_L ≈ 2) | Estimate from the design point |
| R4 | Trim, each of I_L and ΔI | 5 bits, ±40% range, step ≈ 2.5%, monotonic | Cover ring PVT spread; monotonic for binary-search calibration |
| R5 | Minimum current | Lowest I_L code still oscillates at SS, −40 °C, 0.9 V | Ring must never stop |
| R6 | Stability after calibration (≈ 1–2 µs) | Current change < 0.05% | 0.1% TDC-scale budget |
| R7 | Noise averaged over 53.33 ns | < 0.03% rms (thermal estimate 0.028% at V_ov 0.15 V) | Per-update code noise ≈ 0.15 LSB; use long L to keep flicker down |
| R8 | Output resistance at ring node | > 1 MΩ | 10 mV movement of the ring node changes current < 0.05% |
| R9 | Compliance | Works with ring node up to VDD − 0.25 V (≈ 0.75 V) | Same headroom as runbook S7; reuse its PMOS mirror + cascode cell style |
| R10 | ΔI switching | Current steering (ΔI always flowing, switched between ring and a dummy node at the same voltage); settling < 100 ps; turn-on minus turn-off delay mismatch < 3 ps | 3 ps ≈ 0.25 LSB ≈ 1 MHz lock offset; edge transients are not removed by calibration |
| R11 | Bias isolation | Own bias branch, not shared with the loop IDAC's VBP/VCASP | Loop IDAC steps up to 1.86 mA would modulate the ring frequency |
| R12 | Supply current | < 60 µA including bias | Low-power TDC |

## Calibration (RTL)

1. Force IN = 0, count ring states over 64 cycles of the 40 MHz reference (1.6 µs, ≈ 14,000 states, 0.007% resolution). Binary-search the I_L trim to the target count.
2. Force IN = 1, repeat for the ΔI trim.
3. Store both final counts and compute the effective FCW in RTL, so the residual trim error (up to ±1.25%) is corrected digitally. The loop controller (`idac_ctrl`) only accepts a new `fcw` while its `fll_en` is low.
4. Recalibrate before every FLL acquisition. Hold `code_vld` = 0 while calibrating.

## Open decisions

- Readout timing (resolved by runbook Rev 2): the code and `code_vld` must reach `idac_ctrl` before the update edge. If the readout cannot finish in 6.67 ns, use the runbook's clocking B with gain ×0.5.
- Recalibration before a relock: a full calibration takes about 3.2 µs and would cancel the fast relock (3–4 updates with the loop IDAC bias kept on). Options: skip it on relock and recalibrate periodically during Track, or recalibrate only when temperature or supply has moved. Decide with the FSM owner.
- Clocking: this spec assumes the runbook's F_DIV/4 update and slot-3 measurement. Averaging all four F_DIV slots gives 4× more gain (lower f) but adds loop delay; the runbook model shows that measuring earlier slots slows or breaks lock, so re-run `fll_model.py` before choosing it.
- Ring capacitance per stage: replace the 4 fF estimate with measured f-versus-I from Spectre, then rescale R2, R3 and R12.
