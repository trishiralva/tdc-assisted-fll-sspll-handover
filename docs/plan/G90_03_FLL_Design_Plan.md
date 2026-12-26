# 03 — Block 3: Frequency-Locked Loop (FLL) — Detailed Design Plan, GPDK090

Project DVD_PBL · Plan v1 · 06 Dec 2026 · Depends on files 00, 01 (SRO-V tuning interface) and 02 (TDC code contract). Re-uses the verified `idac_ctrl` RTL and the IDAC specification of `IDAC_Step1_Runbook.md` Rev 2 (gpdk045), ported here to GPDK090.

---

## 1. FLL in the papers

| Paper | Detection | Correction | Classification | Lock |
|---|---|---|---|---|
| **[HL]** (Fig. 2, 6) | TDC measures T_DIV/2 of the ÷32 output; code − FCW = period error | 5-bit + sign current DAC charges/discharges the LF directly (R1 bypassed via EN); ±1 LSB DZ; update at F_DIV/4 | **Mixed-signal** (digital error, analog current into analog LF) | Behavioural 93.4 ns (≈ 2 updates), transistor-sim average 160 ns; PM 50°, BW ≈ 4.2 MHz |
| [CHEN] (Fig. 16, 20) | Divider chain + PFD with controllable dead zone | CP into LF | Analog | DZAC enables FLL when QSSPD sees \|Δφ\| > π/2 |
| [LI] (Fig. 11, 14) | Coarse TDC (45 ps) and fine TDC (10 ps) vs REF | Digital: 6-bit SC array (coarse), 5-bit DAC-varactor (fine) | Digital type-I | Coarse ≤ 6–8 cycles, fine ≤ 18–23 cycles (K = 0.5 coarse) |

Our FLL keeps the **[HL] fine loop** (mixed-signal, IDAC into the loop filter) and adds a **coarse band search** in the spirit of [LI] because a ring VCO needs a wide digital band (file 01 §2.2). [HL] has no coarse search: its VCO covered only 2.3–2.5 GHz.

---

## 2. Proposed architecture

```
 REF 40 MHz ──► (calibration only, Block 2)
 SRO-V ──► ÷32 ──► F_DIV (75 MHz) ──► slot counter ──► UPD (F_DIV/4 edge), IN, STROBE
                         │
                         ▼
                   SRO-TDC ──► CODE[9:0], CODE_VLD
                         │
            ┌────────────┴─────────────────────────────┐
            ▼                                          ▼
   fll_ctrl.v  (sequencer)                     idac_ctrl.v  (verified RTL, runbook App. D)
   COARSE: 5-bit SAR on SRO-V band              err = CODE − FCW_eff, ±dz, gain_sel,
           (VCTRL preset to mid, IDAC off)      5b + sign, single output register
   FINE:   enables idac_ctrl, counts LOCK_M      up[4:0], dn[4:0], idac_en
           in-DZ updates → LOCKED                        │
   timeout / stuck → coarse retry → FAIL                  ▼
            │ COARSE[4:0], VPRESET               idac_core (5b + sign, 60 µA/LSB, GPDK090)
            ▼                                              │ IOUT
          SRO-V                                   VCTRL ◄──┘  (LF: C1 + C2 = 76.5 pF, R1 bypassed)
```

| # | Function from the brief | Implemented by |
|---|---|---|
| 1 | Reference clock interface | REF used only for TDC calibration and by the handover FSM (file 04); the FLL runs in the F_DIV domain |
| 2 | Oscillator feedback | ÷32 divider (transistor level: TSPC/CML first stages, 50 %-duty last ÷2) |
| 3–5 | Frequency measurement, counter, TDC interface | SRO-TDC code (file 02); counter path in §3.2 |
| 6–7 | Frequency estimator, error detector | `idac_err_dec` (code − FCW_eff) |
| 8 | Coarse tuning controller | `fll_ctrl` SAR on `COARSE[4:0]` |
| 9 | Fine tuning controller | `idac_ctrl` + `idac_core` |
| 10 | Oscillator tuning interface | `COARSE[4:0]` (digital) and `VCTRL` (analog) |
| 11 | Lock detector | `fll_ctrl`: LOCK_M consecutive valid in-DZ updates |
| 12 | Enable/disable | `run`, `fine_only` from handover FSM; `fll_en` to `idac_ctrl` |

---

## 3. Frequency measurement

### 3.1 Primary (fine and coarse): TDC code
From file 02 eq. (2): D = 2N·T_OUT·(128·f_L + 16·Δf) — directly proportional to the VCO period, updated every 128 VCO cycles. Frequency estimate f̂ = K_cal / D with K_cal = 533 × 2.4 GHz = 1.2792 × 10¹² (after calibration). FCW for another channel f_ch = K_cal / f_ch (e.g. 2.32 GHz → 551.4 → 551; rounding error 0.4 LSB, inside the ±1 DZ). Latency: 1 update (53.33 ns) + 1 register.

### 3.2 Counter path (project "counter + TDC", measurement window 16–1024 REF cycles)
Used for (a) cross-checking the TDC scale, (b) a back-up coarse search if the TDC is unavailable, (c) a slow frequency monitor in Track.

Count F_VCO/4 (from the first ÷4 of the divider, 600 MHz — TSPC-capable in 90 nm) during W reference cycles; add the TDC-style fractional phase at both ends:

  f̂_VCO = 4 · [ C + φ_end − φ_start ] / (W · T_REF)            (1)

| W (REF cycles) | Window | Resolution without fraction (4·f_REF/W) | Counter width (f_VCO ≤ 3.4 GHz) |
|---|---|---|---|
| 16 | 400 ns | 10 MHz | 9 bits |
| 64 | 1.6 µs | 2.5 MHz | 11 bits |
| 1024 | 25.6 µs | 156 kHz | 15 bits |

With the fractional term (14-state SRO phase of the ÷4 clock edges) resolution improves by ≈ 14×. **Counting F_DIV (75 MHz) instead gives 32·f_REF/W = 80 MHz at W = 16** — too coarse for band selection; this is why the ÷32 output alone is not suitable for the counter. Overflow: flag when C reaches 2^width − 1.

### 3.3 Is ÷32 suitable?
Yes for the TDC path: it sets T_s = 128·T_OUT and τ_LSB = 0.78 ps exactly as in [HL]; F_DIV = 75 MHz is easy for standard cells. The first two ÷2 stages run at 2.4 and 1.2 GHz → TSPC or CML at transistor level (verify toggle rate at SS/125 °C with the full 3.4 GHz band top). Last stage: plain ÷2 flop → 50 % duty (TDC needs T_hi = T_DIV/2; tolerance 112 ps/LSB, file 02).

---

## 4. Frequency correction

### 4.1 Coarse: 5-bit SAR on the SRO-V band (`fll_ctrl.v`)
- VCTRL preset to mid-rail, IDAC off.
- Trial bit k set → skip one update (the next code spans the band change) → compare: keep the bit if code invalid (overflow: VCO far too slow) or code > FCW − SAR_OFS; else clear.
- SAR_OFS = 5 codes ≈ ½ band (22.5 MHz). **Without it the SAR always ends on the band just below target and VCTRL finishes near the top of its window** (seen in the behavioural run, §6); with it the residual is ±½ band and the fine loop starts near mid-rail.
- 5 bits × 2 updates = 10 updates = 533 ns.
- Code limiter ([LI]): the SAR's largest jump is 16 bands; a current-starved ring does not stop when its current steps (unlike an LC tank switching capacitors), so no limiter is needed — verify in SV2/SV5 that the ring keeps oscillating through a 0 ↔ 31 band step.

### 4.2 Fine: [HL] TDC/IDAC loop (`idac_ctrl.v` + `idac_core`)
Period-domain model (from [HL] Fig. 6, numbers in file 00 §4):

  ΔV_CTRL per update = m · I_U · T_upd / C_TOT,   m ∈ {−31 … +31}
  ΔT_OUT per update  = K_VCO,T · ΔV_CTRL,  K_VCO,T = −26 ps/V
  loop gain K = (I_U · T_upd / C_TOT) · K_VCO / f_LSB = 41.8 mV × 150 MHz/V / 4.5 MHz = **1.39** (×1.00); 0.70 (×0.50)

The loop delay e^(−sT_d) with T_d = ½ update period ([HL]) is honoured by the runbook timing contract T1 (code ready before the update edge; single register).

### 4.3 IDAC — port of `idac_core` to GPDK090
Topology and specification S1–S20 of the runbook are kept (they were derived from the [HL] system numbers, which are unchanged). What changes:

| Item | gpdk045 (runbook) | GPDK090 (this plan) |
|---|---|---|
| Supply | 1.0 V | [VERIFY-PDK], expected 1.2 V |
| Compliance window S7 | 0.25–0.75 V | 0.30–0.90 V at 1.2 V ([CHOICE], 25–75 % of VDD) → fine range ±45 MHz |
| Unit cell devices | nmos1v/pmos1v 45 nm | GPDK090 core devices; re-size from gm/Id (mirror V_dsat 0.15 V, cascode ≤ 0.12 V; headroom per side 0.30 V) |
| Leakage S11 | < 5 nA | Expect lower at 90 nm; still measure all corners |
| Driver inverters | L = 45 nm | L_min of GPDK090 |
| Synthesis library | gsclib045 | 90 nm standard-cell library from the PDK audit |
| `fll_model.py` | 1.0 V window | Re-run with the new window before freezing |

Do not invent a different IDAC topology: the runbook's binary-weighted cascode-switched arrays already satisfy the established requirements.

---

## 5. Controller

### 5.1 States
The brief's suggested states mapped to the implementation (the "LOCKED → handover" and "RECOVERY" policy live in the handover FSM, file 04):

| Brief state | Implementation |
|---|---|
| IDLE | `fll_ctrl` S_IDLE (`run` = 0); `idac_ctrl` inactive |
| INITIALISE | Handover FSM: reset, TDC calibration (`tdc_cal`), FCW_eff load |
| FREQUENCY_MEASUREMENT / ERROR_CALCULATION | Every update, inside `idac_err_dec` (combinational) |
| COARSE_TUNING | `fll_ctrl` S_COARSE |
| FINE_TUNING | `fll_ctrl` S_FINE + `idac_ctrl` active |
| LOCK_VALIDATION | `fll_ctrl` S_FINE counting LOCK_M in-DZ updates |
| LOCKED | `fll_ctrl` S_LOCKED → handover FSM |
| RECOVERY | Handover FSM sets `fine_only` = 1 and re-runs (bias kept warm) |

### 5.2 Files

| File | Status |
|---|---|
| `06_FLL/Verilog/fll_ctrl.v` | **Written and simulated in a behavioural closed loop with Icarus Verilog (this plan, not Cadence)** |
| `06_FLL/Verilog/tb_fll_ctrl_loop.v` | Behavioural loop: band-switched VCO model (f = pvt·(1.65 GHz + 45 MHz·band) + 150 MHz/V·(VCTRL − 0.6)), ideal noise-shaped SRO-TDC, [HL] fine loop, ±1 DZ |
| `rtl/idac_ctrl.v`, `rtl/idac_err_dec.v` | Verified RTL (runbook Appendix D, open-source tools) — copy unchanged |
| `06_FLL/Verilog/fll_top.v` | To write: `fll_ctrl` + `idac_ctrl` + slot counter wiring |

Parameters: `LOCK_M` (default 4; project asked for 8), `FINE_TO_UPD` = 80 updates (4.3 µs, runbook F10), `RETRIES` = 1 (stuck/timeout → coarse once more, then FAIL), `SAR_OFS` = 5.

---

## 6. Evidence from this plan (behavioural, Icarus Verilog — not transistor level)

`iverilog -DLOCKM={4,8} -DGSEL={0,2} fll_ctrl.v tb_fll_ctrl_loop.v` — VCO PVT scale 0.8, 0.9, 1.0, 1.1, 1.2; then a −20 MHz kick and a `fine_only` relock. Log: `06_FLL/Verilog/fll_ctrl_loop_results.txt`.

| gain_sel | LOCK_M | First lock (coarse + fine), worst | Relock after −20 MHz | Result |
|---|---|---|---|---|
| ×1.00 (K = 1.39) | 4 | 955 ns; **PVT 0.8: no lock (limit cycle of exactly one IDAC step, 6.27 MHz)** | 321–534 ns | FAIL (1 of 9) |
| ×1.00 | 8 | 1168 ns; PVT 0.8 no lock; one relock missed | — | FAIL (2 of 9) |
| **×0.50 (K = 0.70)** | **4** | **1002 ns** (725–1002), final error ≤ 4 MHz, VCTRL 0.52–0.60 V | **≈ 270 ns** | **PASS (10/10)** |
| ×0.50 | 8 | 1215 ns | 481–854 ns | PASS (10/10) |

Findings to carry into Cadence:
1. **Gain ×1.00 can limit-cycle** at the dead-zone edge in this model (one IDAC step = 1.39 codes against a 3-code-wide DZ with a dithering, noise-shaped TDC). The runbook's Python model (different TDC model, latency included) did not show it. Decide D5 with the Cadence closed loop; this model recommends **×0.50 default** or a gear shift (×1.00 until the first in-DZ update, then ×0.50).
2. **LOCK_M = 8 costs ≈ 4 updates (≈ 210 ns)** per lock relative to 4 and is more sensitive to dither; 4 is recommended ([LI] also uses 4 codes).
3. The coarse search dominates first-lock time (10 updates = 533 ns). A relock with the band kept is 4–6 updates.
4. Lock time here is about 5× the [HL] number (160 ns) because [HL] had no coarse search and a narrow-range VCO.

---

## 7. Simulation plan (Cadence)

| Level | Setup | Purpose |
|---|---|---|
| F0 | Xcelium: `fll_ctrl` + `idac_ctrl` + Verilog behavioural loop (port of `tb_fll_ctrl_loop.v` and runbook `tb_fll_loop.v`) | Regression, coverage |
| F1 | AMS: RTL controllers + **transistor `idac_core`** + Verilog-A VCO (runbook App. C, with band input) + behavioural TDC | IDAC non-idealities in the loop (runbook L1–L8) |
| F2 | AMS: + transistor **SRO-V** + transistor ÷32 + behavioural TDC | VCO band/K_VCO reality, divider |
| F3 | AMS: + transistor **SRO-TDC front end** + `tdc_readout` RTL | Full FLL with only digital blocks in RTL |
| F4 | PVT on F3 (TT/SS/FF × VDD ±10 % × −40/27/125 °C) | Acceptance |

### Required waveforms and measurements

Waveforms: REF; F_DIV (oscillator feedback); TDC code / frequency estimate; error (st_err); COARSE[4:0]; up/dn (fine code); LOCKED; VCTRL acquisition.

| Measurement | Definition | Target |
|---|---|---|
| Acquisition time | `run` ↑ → `locked` ↑ | < 1.5 µs first lock; < 500 ns relock |
| Final frequency error | f_OUT − f_target after lock | within ±9 MHz (< SSL lock-in 10 MHz) |
| Convergence | Error per update | Monotonic envelope, no limit cycle |
| Iterations | `n_upd` | ≤ 10 coarse + ≤ 12 fine |
| Power | FLL (TDC + IDAC + controllers + divider) | Report; [HL] FLL was 44 % of 4.41 mW |
| Stability | 100 locks with random start band/VCTRL | 0 failures, `st_stuck` never in good locks |
| Disturbance | VCO supply −10 % step ([CHEN] Fig. 34 style); VCTRL kick 50 mV | Relock via `fine_only` |

---

## 8. Interface (Block 3 ports)

| Signal | Source → Dest | Type | Width | Domain |
|---|---|---|---|---|
| `F_DIV`, `UPD` | divider/slot counter → `fll_ctrl`, `idac_ctrl`, TDC | digital clock/strobe | 1/1 | F_DIV |
| `CODE`, `CODE_VLD` | TDC → `fll_ctrl`, `idac_ctrl` | digital | 10/1 | F_DIV |
| `FCW_EFF` | TDC cal → `fll_ctrl`, `idac_ctrl` | digital, quasi-static | 10 | change only while `fll_en` = 0 |
| `COARSE[4:0]` | `fll_ctrl` → SRO-V | digital, flop-driven | 5 | F_DIV |
| `VPRESET` | `fll_ctrl` → LF switch to V_MID | digital → analog switch | 1 | F_DIV |
| `UP[4:0]`, `DN[4:0]`, `IDAC_EN` | `idac_ctrl` → `idac_core` | digital, flop-driven | 5/5/1 | F_DIV |
| `IOUT` / `VCTRL` | `idac_core` → LF → SRO-V | analog | 1 | 0.30–0.90 V |
| `RUN`, `FINE_ONLY` | handover FSM → `fll_ctrl` | digital | 1/1 | async → 2-flop sync |
| `FLL_EN_A`, `BIAS_ON_A` | handover FSM → `idac_ctrl` | digital | 1/1 | async (synchronised inside) |
| `LOCKED`, `FAIL`, `ST_*`, `IDLE` | FLL → handover FSM | digital | — | F_DIV → REF via synchronisers (runbook F8) |

All digital signals are core-VDD CMOS; the only analog–digital boundaries are the IDAC switch drivers (inside `idac_core`), the VPRESET and R1-bypass switches, and the SRO-V band switches (inverted in the SRO-V for PMOS gates). No level shifters are needed as long as the whole FLL uses the core supply; if the IDAC or VCO get separate analog supplies, keep them at the same nominal voltage (runbook S17).

## 9. Acceptance (gate G4)

Measures oscillator frequency (TDC code tracks f_OUT); error computed correctly (bit-exact RTL); tuning signals in the right direction (sign test, `st_stuck` on wrong polarity); converges to within ±9 MHz at every PVT corner; lock detected (LOCK_M); recovers from an introduced disturbance (supply step, VCTRL kick) by `fine_only` relock.
