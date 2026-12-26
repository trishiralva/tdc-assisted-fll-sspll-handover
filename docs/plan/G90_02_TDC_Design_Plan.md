# 02 — Block 2: Time-to-Digital Converter (SRO-TDC) — Detailed Design Plan, GPDK090

Project DVD_PBL · Plan v1 · 06 Dec 2026 · Depends on `01_SRO_Design_Plan.md` (core 1b SRO-T) and `00_...` (labels, frozen numbers).

---

## 1. What the TDC must do (from [HL])

In [HL] Fig. 2 the TDC measures the delay between the rising edges of F_DIV,P and F_DIV,N, i.e. the **half period T_DIV/2 = 16·T_OUT** of the ÷32 output. Its 10-bit code is re-sampled by a DFF array at F_DIV,P/4 and compared with FCW. Required resolution (eq. (1)): 12.5 ps of the 6.667 ns half period, i.e. 0.78 ps of the VCO period, 4.5 MHz at 2.4 GHz; with the ±1 LSB dead zone the smallest corrected error is 9 MHz ≈ the SSL lock-in range f_REF/4.

### What happened to the paper's TDC

[HL] used a Lee–Abidi coarse-fine TDC (100 ps delay-by-ΔT buffers + arbiters + "10" detector + 8 time amplifiers with G_TA = 8 + fine TDC), with ΔT locked by a DLL (CP coarse + 7-bit SAR IDAC fine). In silicon (Sec. III): the DLL could not lock ΔT to 100 ps because of **gate leakage of the oversized ΔT cells**, and mismatched slopes between the delayed F_DIV,P and F_DIV,N paths gave **TA offsets > 4 LSB**. The TDC never encoded the VCO period and the FLL could not be measured. This is the main technical reason to change the TDC architecture.

### The "5-bit TDC" in the behavioural model

[HL]'s TDC output is **10 bits**; the 5 bits are the error word after subtracting FCW. The 5-bit TDC of the behavioural model should be renamed "5-bit + sign error word". A 5-bit TDC with 12.5 ps LSB would cover only 400 ps of the 6.667 ns interval.

---

## 2. Architecture comparison

| Architecture | Resolution in 90 nm | Range for 6.67 ns | Linearity | Power | Area | PVT | Calibration | Complexity | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Delay-line (flash) | 1 gate ≈ 20–35 ps | Needs ≈ 270 cells | DNL from mismatch | High (many flops) | Large | Strong | DLL | Medium | Too coarse, too big |
| Vernier | ≈ 5–10 ps | Needs very long lines | Mismatch-limited | High | Large | Strong | DLL ×2 | High | Too big for 6.67 ns |
| Coarse–fine with TA ([HL]) | 12.5 ps | OK | TA gain/offset | Medium | Medium | Strong | DLL + TA cal | High | **Failed in [HL] silicon** |
| Ring-oscillator TDC (counter) | 1/f_RO per count | Unlimited | Good | Low | Small | Scale ∝ f_RO | Against REF | Low | Too coarse alone |
| Gated RO (GRO) | Gate delay, noise-shaped | Unlimited | Good | Low | Small | Scale ∝ f | Against REF | Medium | Residue lost/leaks when stopped |
| **Switched RO (SRO)** | Gate delay, first-order noise-shaped, never stops | Unlimited | Good | Low | Small | Scale ∝ f | **Against REF (counting)** | Medium | **Selected** |
| Counter-assisted TDC | Count + fine | Unlimited | — | — | — | — | — | Medium | Our SRO *is* counter + phase |
| Phase-interpolation | Sub-gate | Limited | Interpolator mismatch | Medium | Medium | — | Yes | High | Not needed |

**Selected: SRO-TDC** (project decision in `SRO_IDAC_Spec.md`; [HL] function kept: 10-bit code of the F_DIV period, updated at F_DIV/4). Its scale comes from a frequency that is calibrated against the 40 MHz crystal by counting, which avoids the DLL that failed in [HL].

---

## 3. Transfer function (derivation)

Per update period T_s (one F_DIV/4 period = 128·T_OUT) the ring runs at f_H for the measured window T_hi (slot-3 F_DIV high phase = 16·T_OUT) and at f_L otherwise. It never stops, so the number of ring states it advances per update is

  D = 2N · [ f_L·(T_s − T_hi) + f_H·T_hi ] = 2N · [ f_L·T_s + Δf·T_hi ],   Δf = f_H − f_L        (1)

With T_s = 128·T_OUT and T_hi = 16·T_OUT:

  D = 2N · T_OUT · (128·f_L + 16·Δf)                                                       (2)

  LSB in T_OUT:  τ_LSB = 1 / [ 2N · (128·f_L + 16·Δf) ]                                    (3)

Design point (N = 7, Δf = f_L, D = 533 at T_OUT = 416.67 ps) [DERIVED, verified numerically in this plan]:

| Quantity | Value |
|---|---|
| f_L / f_H | **634.5 MHz / 1.269 GHz** |
| D at 2.4 GHz (FCW) | 533.0 |
| τ_LSB | 0.782 ps of T_OUT (= 12.5 ps of T_DIV/2 — identical to [HL]) |
| Frequency LSB at 2.4 GHz | f²·τ_LSB = 4.50 MHz |
| Codes contributed by the switched part | 2N·Δf·T_hi = 59 of 533 |
| Duty-cycle sensitivity | 1 LSB per 112 ps error in T_hi (lenient; F_DIV duty from a ÷2 flop is fine) |
| Max code 1023 ↔ | T_OUT = 800 ps (f_OUT = 1.25 GHz); below that, overflow → `code_vld = 0` |

**Design insight (record in the report):** because T_s itself is 128 VCO periods, even an *unswitched* ring (Δf = 0) measures T_OUT (D = 474 at 2.4 GHz, τ_LSB = 0.88 ps). Switching adds gain and a degree of freedom (f_L/f_H can be trimmed separately). Keep `IN` switching as baseline (project spec), and keep "IN tied low" as a fallback mode with FCW recomputed by calibration.

### 3.1 Errors

| Error | Size | Treatment |
|---|---|---|
| Quantisation | ±1 LSB per sample, first-order shaped (the phase left over at one sample is carried to the next) | ±1 LSB dead zone ([HL]) |
| Scale error (f_L, f_H off) | ±30–40 % untrimmed | Trim (5-bit each) + digital FCW correction to < 0.1 % (§6) |
| Ring jitter accumulated over T_s | R7: < 0.03 % rms → ≈ 0.15 LSB | Long-L bias devices |
| DNL of one sample | Stage-delay mismatch → unequal state widths | Cancels across the first difference to first order (end-point phases both measured with the same ring); measured by code density (§8) |
| INL | f_L, f_H constant within a sample → linear in T_OUT; residual from f(V_X) disturbance by IN switching | Measured |
| Metastability | Sampling an asynchronous ring | SAFF + 3 ns resolution window + Johnson/popcount decode (error ≤ 1 state) |
| Bubbles | Tap skew at sampling instant | Popcount decode: a single bubble gives ≤ 1 state error ([VERIFIED] in RTL test, §7.3) |

---

## 4. Architecture (sections A–D)

```
           slot counter (÷4 of F_DIV) ── slot3 ──┐
 F_DIV ──► window gen ──────────── IN ───────────┼─► [A] SRO-T ring (7 st) + bias IDAC (I_L, ΔI trims)
           (IN = F_DIV high in slot 3)           │        │ taps P1..P7 (0..V_XT)
                                                 │        ▼
                                                 │   level restorers (VDD)
                                                 │        │ full-swing taps
 STROBE = F_DIV↓ in slot 3 ─────────────────────►│   [B] 7 SAFF + 2×10-bit cycle counters (cnt_a on tap0↑, cnt_b on state 7)
 STROBE_D = STROBE + 3 ns ─────────────────────► │        │ q[6:0], cnt_a, cnt_b (sampled)
                                                 │        ▼
                                                 │   [C] tdc_readout.v : Johnson popcount decode,
                                                 │       safe-counter select, first difference,
                                                 │       code[9:0], code_vld, ovf, d_raw
                                                 │        │
 REF 40 MHz ───────────────────────────────────► └─► [D] tdc_cal.v : trims I_L/ΔI (binary search),
                                                         computes FCW_eff
```

### A. Analog timing generation
- SRO-T ring and its bias IDAC: file 01 §4 and `SRO_IDAC_Spec.md` (R1–R12), re-sized for GPDK090.
- Window generator: 2-bit slot counter on F_DIV (same divider that clocks the FLL — T3 same-domain rule); `IN = F_DIV & (slot == 3)`. Matched gates for rise and fall (R10, < 3 ps mismatch between turn-on and turn-off). Transistor level (it sets the measured interval).

### B. Sampling
- 7 sense-amplifier flip-flops (StrongARM + SR latch) on the level-restored taps, clocked by STROBE (F_DIV falling edge in slot 3). Second flop stage on STROBE_D = STROBE + 3 ns (delay line) for metastability resolution.
- Two 10-bit cycle counters: cnt_a clocked by tap 0 rising (state 13→0), cnt_b clocked at state 6→7. First 2 bits TSPC at up to 1.27 GHz (transistor level); upper bits standard cells at ≤ 320 MHz. Counter outputs sampled by the same STROBE/STROBE_D flops.
- Why two counters: the readout uses the counter whose increment is ≥ 4 states (≥ 220 ps at f_H) away from the sampling instant, so its sampled value is never mid-transition.

### C. Digital encoding — `tdc_readout.v` (written and simulated, §7.3)
- Johnson decode: 7 taps of an inverting ring (after a wiring mask) form a 7-bit Johnson code with 14 states; phase = popcount (if j[0] = 1) else 14 − popcount.
- Cycle index from the safe counter; first difference D = 14·Δcycles + Δphase (cycles modulo 2^10).
- `code_vld = 0` on the first sample after reset, on overflow (D < 0 or > 1023) and while `hold` (calibration) — matches runbook contract T5.
- One register stage on STROBE_D; code is ready ≈ 3 ns + decode (< 2 ns [EST]) after STROBE, i.e. before the update edge 6.67 ns later (runbook T1).

### D. Calibration — `tdc_cal.v`
Follows `SRO_IDAC_Spec.md`:
1. IN forced 0: count ring states over 64 REF cycles (1.6 µs, ≈ 14 000 states) by sampling `d_raw` with REF-derived strobes; binary-search TRIM_L (5 steps) to the target count 2N·f_L·1.6 µs = 14 213.
2. IN forced 1: repeat for TRIM_D (target 2N·f_H·1.6 µs = 28 426).
3. Store final counts C_L, C_H; compute **FCW_eff = 2N·T_OUT,target·(128·f_L,meas + 16·Δf_meas)** with f from the counts (exact integer arithmetic in RTL; constants for the target channel). This removes the residual ±1.25 % trim error.
4. Recalibrate before acquisition; during relock skip recalibration (decision in file 04).
`hold = 1` during calibration.

Is calibration needed? Yes: without it the TDC scale error (±30–40 %) maps directly into frequency error — far beyond the ±0.19 % allowed by ±1 LSB at FCW = 533.

---

## 5. Transistor-level analog front end

| Cell | Content | Key sizing basis | Pins |
|---|---|---|---|
| `tdc_sro_t_v1` | = `sro_t_top_v1` (file 01 §4) | f_L/f_H | `in trim_l<4:0> trim_d<4:0> en tap<6:0> vdd vss iref` |
| `tdc_restore_v1` | Skewed inverter (input 0…V_XT → output 0…VDD) + equal-load dummy | Switching threshold ≈ V_XT/2 at TT; check SS/FF | `in out vdd vss` |
| `tdc_win_v1` | AND of F_DIV and slot3, matched NAND/NOR paths, final driver to steering pair | Rise/fall mismatch < 3 ps | `fdiv slot3 in inb vdd vss` |
| `tdc_saff_v1` | StrongARM comparator + NAND SR latch | Offset irrelevant (full-swing inputs); regeneration τ < 20 ps [EST] | `d clk q qb vdd vss` |
| `tdc_tspc_cnt2_v1` | 2-bit TSPC ripple counter front end | Must toggle at f_H max (≈ 1.7 GHz at FF incl. trim) | `clk rst q<1:0> vdd vss` |
| `tdc_dly3n_v1` | Current-starved inverter delay ≈ 3 ns for STROBE_D | Not critical (± 50 %) | `in out vdd vss` |
| `tdc_afe_top_v1` | All of the above | — | see §9 |

Device-level tables (instance, type, W/L, D/G/S/B) are generated per cell in `05_TDC/Analog_Frontend/<cell>_devices.csv` by the same SKILL helpers as Block 1, with starting W/L from the Phase-2 gm/Id lookup. Example (SAFF, starting values [EST]):

| Inst | Type | W | L | D | G | S | B |
|---|---|---|---|---|---|---|---|
| M1 (tail) | nmos1v | 2 µm | L_min | ntail | clk | vss | vss |
| M2/M3 (input pair) | nmos1v | 1 µm | L_min | x1 / x2 | d / db | ntail | vss |
| M4/M5 (cross NMOS) | nmos1v | 0.5 µm | L_min | o1 / o2 | o2 / o1 | x1 / x2 | vss |
| M6/M7 (cross PMOS) | pmos1v | 1 µm | L_min | o1 / o2 | o2 / o1 | vdd | vdd |
| M8–M11 (reset PMOS) | pmos1v | 0.5 µm | L_min | o1, o2, x1, x2 | clk | vdd | vdd |
| SR latch | 2× NAND2 (std sizes) | — | — | q, qb | o1, o2 | — | — |

---

## 6. Resolution requirement summary

| Item | Value | Basis |
|---|---|---|
| Time resolution | 12.5 ps of T_DIV/2 (0.78 ps of T_OUT) | [HL] eq. (1); our eq. (3) |
| Frequency resolution | 4.5 MHz | [DERIVED] |
| Min measurable error (with DZ) | 9 MHz | [HL] |
| Max measurable interval | D ≤ 1023 → T_OUT ≤ 800 ps | [DERIVED] |
| Min | T_OUT where D ≥ 0: always (no lower limit); counter wrap at 2^10 cycles is far away | [DERIVED] |
| Bits | 10 (code), 15 (d_raw for calibration) | [HL] |
| Scale accuracy after cal | ≤ 0.1 % | `SRO_IDAC_Spec.md` |

---

## 7. Digital implementation (Verilog)

| File | Function | Status |
|---|---|---|
| `05_TDC/Verilog/tdc_readout.v` | Decode, counter select, first difference, valid/overflow | **Written; simulated with Icarus Verilog in this plan (not Cadence)** |
| `05_TDC/Verilog/tb_tdc_readout.v` | Self-checking TB with ideal ring phase model | Ran: 3502 checks, 0 errors |
| `05_TDC/Verilog/tdc_slot.v` | 2-bit slot counter, slot3, update strobe | To write (trivial) |
| `05_TDC/Verilog/tdc_cal.v` | Binary search on trims + FCW_eff | To write (spec §4-D) |
| `05_TDC/Verilog/tdc_top_dig.v` | Wrapper | To write |

### 7.3 Evidence from this plan (open-source simulator, not Cadence)

`iverilog -g2005 tdc_readout.v tb_tdc_readout.v` (Icarus Verilog): 3000 random increments 400–1022 states → every code equals the exact integer state difference; increment 1100 → `ovf = 1`, `code_vld = 0`; `hold` → `code_vld = 0`; 500 single-bubble cases next to the transition → every one off by exactly 1 state, none worse. Result `checks=3502 errors=0 TB RESULT: PASS`. Re-run in Xcelium as the first step of G3.

---

## 8. Testbenches and simulations

Stimulus for analog TDC tests: an **ideal VCO** (Verilog-A or `vsource type=pulse` with parameter `tout`) driving an ideal ÷32 (Verilog-A), so T_OUT can be swept with sub-ps steps.

| ID | Testbench | What | Extracts | Acceptance |
|---|---|---|---|---|
| T1 | `tb_tdc_conv` (AMS or Spectre + VA readout) | T_OUT = 416.67 ps, 40 updates | Codes vs time, conversion time (STROBE → code valid) | Codes 533 ± 1; conversion < 6 ns |
| T2 | `tb_tdc_sweep` | T_OUT 400 → 434 ps in 0.05 ps steps, 20 updates each | Transfer curve D(T_OUT), slope τ_LSB | Slope 0.78 ps ± 2 % after cal; monotonic average |
| T3 | `tb_tdc_codedensity` | Slow T_OUT ramp, histogram of codes | **DNL, INL** (per code) | DNL within ±0.5 LSB, INL within ±1 LSB [CHOICE]; **no missing codes** in 500–570 |
| T4 | `tb_tdc_noise` | Fixed T_OUT, transient noise on | σ(code) | < 0.3 LSB rms |
| T5 | `tb_tdc_cal` | Ring at SS and FF, run `tdc_cal` | Trims chosen, residual scale error, FCW_eff | Residual < 0.1 % after digital correction |
| T6 | `tb_tdc_meta` | Tap transition placed within ±5 ps of STROBE (sweep) | Decode error | ≤ 1 state, no larger outliers |
| T7 | `tb_tdc_pwr` | — | I(VDD_TDC) | < 150 µA [CHOICE] (ring + IDAC < 60 µA per R12) |
| T8 | `tb_tdc_pvt` | T2 + T5 at corners/T/VDD | Post-cal slope | All within 0.1 % |
| T9 | `tb_tdc_with_sro_v` | Replace ideal VCO by transistor SRO-V + divider | Codes vs VCTRL | Consistent with SV4 f(VCTRL) |
| D1 | Xcelium `tb_tdc_readout` | RTL regression | — | PASS |
| D2 | Xcelium `tb_tdc_cal` | Calibration FSM with behavioural ring | Converges in 10 searches | PASS |

Plots: TDC input (F_DIV, IN, STROBE) waveform; output code waveform; transfer curve; DNL; INL; calibration convergence.

---

## 9. Interface (Block 2 ports)

| Signal | Dir | Width | Domain | To/From |
|---|---|---|---|---|
| `FDIV_P` | in | 1 | full-swing, VDD | ÷32 |
| `SLOT<1:0>` / `UPD` | in | 2/1 | F_DIV domain | Shared slot counter (FLL) |
| `REF_CLK` | in | 1 | 40 MHz | Calibration |
| `CAL_START`, `CAL_DONE` | in/out | 1/1 | REF domain | Handover FSM |
| `CODE<9:0>` | out | 10 | F_DIV domain, valid ≥ setup before update edge | `idac_ctrl.code` |
| `CODE_VLD` | out | 1 | same | `idac_ctrl.code_vld` |
| `FCW_EFF<9:0>` | out | 10 | quasi-static | `idac_ctrl.fcw` (changed only while `fll_en` = 0) |
| `D_RAW<14:0>` | out | 15 | same | Coarse SAR / debug |
| `TDC_EN` | in | 1 | async | FSM |
| `VDD_TDC`, `VSS` | supply | — | — | Separate analog supply branch |

## 10. Acceptance (gate G3)

Valid codes for every T_OUT in the 2.3–2.5 GHz range; τ_LSB within 2 % (0.1 % after digital correction); DNL/INL measured and no unexplained missing codes; conversion time documented and inside the 6.67 ns contract; calibration converges at all corners; power documented; RTL regression passes in Xcelium.

## 11. Risks

| Risk | Mitigation |
|---|---|
| Readout latency > 6.67 ns | Clocking B with ×0.5 gain (runbook T2) |
| IN switching transient disturbs f_H | Current steering into dummy node (R10); measure in ST2 |
| Counter LSB too slow at FF/high trim | TSPC front end sized for 1.7 GHz; cap trim range |
| Supply coupling from the 2.4 GHz VCO into the ring | Separate supply branch, decap on X_T |
