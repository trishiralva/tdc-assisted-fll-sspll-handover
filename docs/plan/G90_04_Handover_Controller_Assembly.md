# 04 — Assembly: TDC-Assisted FLL–SSPLL Automatic Handover Controller (GPDK090)

Project DVD_PBL · Plan v1 · 06 Dec 2026 · Integrates Block 1 (`01_SRO_Design_Plan.md`), Block 2 (`02_TDC_Design_Plan.md`), Block 3 (`03_FLL_Design_Plan.md`) with Team 3's sub-sampling loop. Rule: no block enters this assembly before its own gate (G2/G3/G4) has passed.

---

## 1. Top-level architecture

```
                 REF_CLK 40 MHz (crystal / ideal source)
                    │
        ┌───────────┼───────────────────────────────────────────────────────────┐
        │           ▼                                                           │
        │   ┌──────────────┐ Vsam  ┌──────┐ PG ┌──────────┐ I   ┌───────────────┐│
        │   │ SSPD (0°/180°)├──────►│ VIC/ │───►│ SSL_EN   ├────►│ LF: R1,C1,C2  ││
        │   │ QSSPD(90/270)│       │ Gm   │    │ switch   │     │ R1_BYP switch ││
        │   └──────▲──┬────┘       └──────┘    └──────────┘     │ VPRESET switch││
        │          │  │ Vsam90, Vsam270                         └───────┬───────┘│
        │          │  ▼                                                  │VCTRL   │
        │          │ COMP ─ Com ─► region detector ─ UL_QSSPD ─┐         │        │
        │  SSL (Team 3)                                        │         │        │
        └──────────┼───────────────────────────────────────────┼─────────┼────────┘
                   │ I/Q taps (0…V_X)                          │         │
           ┌───────┴─────────┐ COARSE[4:0]                     │         │
           │ SRO-V (Block 1a)│◄────────────────────┐           │         │
           └───────┬─────────┘◄────────────────────┼───────────┼─────────┘
                   │ CK_VCO (full swing)           │           │       ▲ IOUT
               ┌───▼───┐  F_DIV 75 MHz  ┌──────────┴──────┐    │  ┌────┴──────┐
               │ ÷32   ├───────────────►│ slot counter    │    │  │ idac_core │
               └───────┘                │ UPD, IN, STROBE │    │  └────▲──────┘
                                        └───┬─────────────┘    │       │ UP,DN,EN
                         ┌──────────────────▼───────┐          │  ┌────┴──────┐
                         │ SRO-TDC (Block 2)        │ CODE     │  │ idac_ctrl │
                         │ SRO-T + AFE + readout+cal├─────────►├─►│ fll_ctrl  │ (Block 3)
                         └──────────────────────────┘          │  └────┬──────┘
                                                               │       │ LOCKED, FAIL, IDLE, UL_TDC
                                                       ┌───────▼───────▼──────┐
                                                       │ handover_fsm (REF)   │
                                                       │ CAL→ACQ→HANDOVER→    │
                                                       │ PSETTLE→TRACK→UNLOCK │
                                                       │ →RELOCK→HANDOVER…    │
                                                       └──────────────────────┘
```

Sources: SSL blocks and LF switch EN from [HL] Fig. 2; QSSPD + comparator + region detector from [CHEN] Figs. 2–5; handover order and IDAC interplay from the runbook (F4/F5); lock/relock waiting times from [LI] Fig. 17.

---

## 2. Complete interface table (final widths and voltage domains)

| Signal | Source | Destination | Type | Width | Domain / level | Function |
|---|---|---|---|---|---|---|
| REF_CLK | Reference | SSPD, PG, TDC cal, handover FSM | Digital clock | 1 | 40 MHz, VDD CMOS (sine → square in ref buffer, [HL]) | Reference |
| CK_VCO_P/N | SRO-V obuf | ÷32 | Clock | 2 (diff) | Full-swing VDD | Oscillator to divider |
| SS_I_P/N, SS_Q_P/N | SRO-V tap buffers | SSPD, QSSPD | Analog | 2 × diff | 0…V_X (≈ 0.7–1.0 V), sine-like | Sub-sampling inputs |
| F_DIV | ÷32 | TDC, FLL, watchdog | Digital clock | 1 | 75 MHz, VDD | Measurement & FLL clock |
| UPD, IN, STROBE | Slot counter | TDC, `idac_ctrl`, `fll_ctrl` | Digital | 1 each | F_DIV domain | Update strobe, measurement window, sample |
| TDC_CODE | TDC readout | `idac_ctrl`, `fll_ctrl` | Digital | 10 | F_DIV, valid before update edge | Period measurement |
| CODE_VLD | TDC readout | same | Digital | 1 | F_DIV | Invalid on overflow / cal / first sample |
| FREQ_COUNT | Counter path (optional) | Monitor / back-up SAR | Digital | 9–15 (W = 16…1024) | REF | Cycle count (file 03 §3.2) |
| FCW_EFF | TDC cal | `idac_ctrl`, `fll_ctrl` | Digital | 10 | Quasi-static | Calibrated target |
| FREQ_ERROR (`st_err`) | `idac_ctrl` | Handover FSM / TDC monitor | Digital, signed | 11 | F_DIV → REF via pulse sync (runbook F8) | Frequency error |
| COARSE_CODE | `fll_ctrl` | SRO-V | Digital | 5 | F_DIV, flop-driven | Coarse band |
| FINE_CODE (UP/DN) | `idac_ctrl` | `idac_core` | Digital | 5 + 5 | F_DIV, flop-driven | Fine correction (5 b + sign) |
| IDAC_EN | `idac_ctrl` | `idac_core` | Digital | 1 | F_DIV | Bias enable |
| VCTRL | LF | SRO-V | Analog | 1 | 0.30–0.90 V (at VDD 1.2 V) | Fine tuning |
| VPRESET | `fll_ctrl` | LF switch to V_MID | Digital → switch | 1 | F_DIV | Mid-rail during coarse search |
| R1_BYP | Handover FSM | LF switch across R1 | Digital → switch | 1 | REF | 1 during FLL ([HL] EN) |
| SSL_EN | Handover FSM | SSPD/PG/Gm | Digital | 1 | REF | Enable SSL |
| COM_QSSPD | QSSPD comparator | Handover FSM | Digital | 1 | REF (sampled each REF) | V_sam,90 > V_sam,270 |
| UL_TDC | TDC monitor | Handover FSM | Digital | 1 | F_DIV → REF sync | \|err\| > 4 twice |
| LOCK (`locked`) | `fll_ctrl` | Handover FSM | Digital | 1 | F_DIV → REF sync | Frequency lock |
| IDLE | `idac_ctrl` | Handover FSM | Digital | 1 | F_DIV → REF sync | IDAC output zero |
| RUN, FINE_ONLY | Handover FSM | `fll_ctrl` | Digital | 1/1 | REF → F_DIV sync | Start acquisition / relock |
| FLL_EN_A, BIAS_ON_A | Handover FSM | `idac_ctrl` | Digital | 1/1 | Async (synchronised inside) | |
| CAL_START / CAL_DONE | FSM / TDC cal | TDC cal / FSM | Digital | 1/1 | REF | TDC calibration |
| RESET (rst_n) | POR / FSM | All digital | Digital | 1 | Async assert, sync release | |
| ENABLE | Top | FSM | Digital | 1 | — | System enable |
| TRACK, ERROR, N_HANDOVER, N_RELOCK | FSM | Top / test | Digital | 1/1/8/8 | REF | Status |

### 2.1 Voltage domains and conversions

| Boundary | Issue | Conversion |
|---|---|---|
| SRO-V ring nodes (0…V_X) → divider | Not full swing | AC-coupled self-biased inverter + CMOS buffer (file 01 §2.5) |
| SRO-V nodes → SSPD | Sampling needs sine-like, not square | Separate small tap buffers; equal loads on all 8 nodes |
| SRO-T taps (0…V_XT) → SAFF | Not full swing | Skewed level restorers on VDD (file 02 §5) |
| Digital (DVDD) → IDAC, band, LF switches | Gate-only inputs | Same nominal core VDD; weak pull-downs (runbook S16/S17); **no level shifter as long as all domains use the core supply** |
| 2.5 V I/O devices | Not used in the core | Only in pads, if any |

Separate supply branches (same voltage): AVDD_VCO, AVDD_TDC, AVDD_IDAC, AVDD_SSL, DVDD. In simulation: separate ideal sources with series resistance and decap, to expose coupling.

### 2.2 Clock-domain crossing rules

REF (40 MHz) ↔ F_DIV (75 MHz, follows the VCO) ↔ SRO-T (asynchronous). Single-bit levels: 2-flop synchronisers. Multi-bit status (`st_err`): read only after a synchronised `st_upd` pulse. SRO-T phases: sampled by SAFF + 3 ns resolution (file 02). The FLL itself is entirely in the F_DIV domain (no crossing inside the loop).

---

## 3. Sub-sampling loop requirements (Team 3 interface)

| Item | Requirement | Basis |
|---|---|---|
| Lock-in range of the SSL | ≥ f_REF/4 = 10 MHz for integration over a full REF period | [HL] Sec. II-B |
| FLL residual at handover | within ±1 LSB DZ → ≤ ±9 MHz (behavioural runs: ≤ 4 MHz, file 03 §6) | [HL] eq. (1) |
| N_SS | f_OUT/f_REF = 60 | [DERIVED] |
| SSPD | Sampling switch + C_S1, sampled on REF falling edge, PG pulse into VIC/Gm; sample/hold kept running while SSL_EN = 0 so V_sam is valid at handover | [HL] Fig. 2; [LI] Fig. 20 |
| VIC/Gm enable | SSL_EN gates the Gm output current, not the sampler | Avoids a sampling transient at handover |
| Loop filter | C_TOT = C1 + C2 = 76.5 pF during FLL ([HL] Fig. 6 via runbook); R1 chosen by Team 3 for the SSL bandwidth (target 2–4 MHz [CHOICE], > ring VCO noise corner); R1 bypass switch driven by R1_BYP | [HL] |
| QSSPD | Two extra sampling switches on the 90°/270° taps, same timing; comparator on V_sam,90 vs V_sam,270 latched each REF | [CHEN] Fig. 4, Fig. 18–19 |
| Phase acquisition after handover | No cycle slip when \|Δf\| < lock-in range; locks to the nearest VCO edge; budget PHASE_WAIT = 60 REF cycles before unlock checks start | [LI] Sec. III-D (≤ 300 ns, waits 60 cycles) |
| Ring VCO phase noise | From SV8 (file 01) → Team 3 sets the SSL bandwidth | — |

---

## 4. Loss-of-lock detection

| Detector | Principle | Reacts to | Latency | Adopted |
|---|---|---|---|---|
| **QSSPD region detector** ([CHEN] DZAC, adapted) | Com = 1 ⇔ V_sam,90 > V_sam,270 ⇔ \|Δφ\| in (π/2, 3π/2] (region II). In [CHEN] EN switches the FLL's dead zone off; here **UL_N = 2 consecutive Com = 1 samples ⇒ UNLOCK ⇒ relock the TDC-FLL** | Phase leaving the SSPD's monotonic range | 2–3 REF cycles | **Primary** |
| TDC monitor (runbook F3 / [LI] loose-lock) | TDC keeps measuring in TRACK; unlock if \|st_err\| > 4 on 2 consecutive valid updates | Frequency steps too large for the phase detector to see (Δφ jumps > π per sample, aliasing) | 2 updates + sync ≈ 120 ns | Back-up |
| F_DIV watchdog | No F_DIV edge for 8 REF cycles | VCO stopped / divider dead | 200 ns | Safety (runbook F2) → full reset path |
| [WM] SSLD | Needs a second 900 MHz PLL | — | — | Not adopted |

Note on [CHEN]'s region III: a phase error in region III gives Com = 0 again; it can only be reached without passing through region II if the error jumps by more than π between REF samples — that case is caught by the TDC monitor. The two detectors together cover both.

---

## 5. Handover FSM

### 5.1 States and outputs

| State | fll_run | fine_only | fll_en_a | bias_on_a | R1_BYP | SSL_EN | Exit |
|---|---|---|---|---|---|---|---|
| RESET | 0 | 0 | 0 | 0 | 1 | 0 | → CAL (cal_start) |
| CAL (TDC calibration) | 0 | 0 | 0 | 0 | 1 | 0 | cal_done → ACQ; timeout → ERROR |
| ACQ (coarse SAR + fine FLL) | 1 | 0 | 1 | 1 | 1 | 0 | armed & locked & idle → HANDOVER; fail/clk_lost → RESET (≤ MAX_FAIL) |
| HANDOVER (one REF edge) | 1 | — | **0** | 1 | **0** | **1** | → PSETTLE |
| PSETTLE | 1 | — | 0 | 1 | 0 | 1 | PHASE_WAIT cycles → TRACK |
| TRACK (SSPLL phase tracking) | 1 | — | 0 | 1 (warm bias) | 0 | 1 | UL_QSSPD / UL_TDC → UNLOCK; clk_lost → RESET |
| UNLOCK (one REF edge) | 0 | — | 0 | 1 | **1** | **0** | → RELOCK |
| RELOCK | 0 → 1 after RELOCK_GAP | 1 | 0 → 1 | 1 | 1 | 0 | same as ACQ |
| ERROR | 0 | 0 | 0 | 0 | 1 | 0 | enable low |

Maps to the brief's 12 system functions: 1 initialisation (RESET/CAL), 2–5 acquisition/measurement/coarse/fine (ACQ), 6 lock validation (`fll_ctrl` LOCK_M), 7 handover (HANDOVER), 8 phase tracking (PSETTLE/TRACK), 9 loss-of-lock (TRACK detectors), 10 recovery (UNLOCK/RELOCK), 11 reacquisition (RELOCK with `fine_only`; full ACQ after FAIL), 12 repeated handover (loop).

### 5.2 Ordering invariants (checked by assertions)

1. `SSL_EN` and `fll_en_a` are never both 1.
2. `R1_BYP = 0` only while `SSL_EN = 1` (R1 never opened while the IDAC may drive: runbook F4, E25).
3. Relock order: `SSL_EN` ↓ → `R1_BYP` ↑ on the same edge → wait RELOCK_GAP ≥ 3 REF cycles (> 1 update) → `fll_run`, `fll_en_a` ↑ (runbook F5).
4. A lock is accepted only if `locked` was seen low during the current attempt (`armed`). **This rule was added after the RTL simulation below caught a false immediate handover on relock: the synchronised `locked` from the previous lock is still high for 2–3 REF cycles after `fll_run` falls.**
5. Configuration (`FCW_EFF`, `gain_sel`) changes only while `fll_en_a` = 0 (runbook F9).

### 5.3 Handover in fewer than 4 REF cycles — why it is possible

Lock is declared after LOCK_M consecutive updates **inside the dead zone**, where `idac_ctrl` already drives zero current (`idle` = 1). Handing over therefore needs no IDAC turn-off wait: on the first REF edge where the synchronised `locked` and `idle` are both high, the FSM drops `fll_en_a`, opens R1's bypass and enables the SSL together. Latency = 2-flop synchroniser + 1 edge = **3 REF cycles (75 ns)** in the RTL simulation. Residual risk: an update edge between the lock decision and `fll_en_a` reaching `idac_ctrl` (2 F_DIV cycles = 27 ns in clocking B) could load one out-of-DZ code; at most one 1-LSB pulse (60 µA for ≤ 53 ns) through R1 — verify its VCTRL kick in AMS test H4 and accept it only if the SSL absorbs it without a cycle slip. Clocking A (F_DIV/4) would make that window 107 ns; **use clocking B** (decision D3).

### 5.4 RTL and evidence from this plan (Icarus Verilog, not Cadence)

Files: `07_Integration/Verilog/handover_fsm.v`, `tb_handover_fsm.v`, log `handover_fsm_results.txt`. The TB uses a behavioural FLL (locks 30 REF cycles after a full run, 8 after a fine-only run), injects unlock events alternating between the QSSPD comparator and the TDC monitor, a single-sample Com glitch, and a stopped F_DIV.

Result: 6 handovers and 6 relocks; every handover 3 REF cycles after the FLL lock; ordering invariants never violated; one-sample Com glitch ignored (UL_N = 2); watchdog returns to calibration. Log line: `handovers=6 relocks=6 worst handover latency=3 REF cycles errors=0 TB RESULT: PASS`. The first run failed on the stale-lock problem in 5.2-4; the fix is in the delivered RTL.

Parameters: PHASE_WAIT = 60, UL_N = 2, RELOCK_GAP = 3, CAL_TO = 255, MAX_FAIL = 3.

---

## 6. Integration verification plan

### 6.1 Levels

| Level | Content | Simulator | Purpose |
|---|---|---|---|
| I0 | All RTL + Verilog/Verilog-A behavioural analog (VCO with bands, ideal TDC, IDAC current, SSPD phase model) | Xcelium (or Icarus) | Sequencing, all 12 functions, long runs (100 handovers) |
| I1 | I0 + transistor `idac_core` + LF switches | AMS | VCTRL kicks at handover/unlock |
| I2 | I1 + transistor SRO-V + ÷32 + TDC front end | AMS | Real oscillator and TDC in the loop |
| I3 | I2 + Team 3 transistor SSPD/QSSPD/Gm | AMS (long, few cases) | Handover and phase tracking at transistor level |
| I4 | I3 at PVT corners (selected cases) | AMS | Acceptance |

### 6.2 Scenarios

| ID | Scenario | Pass |
|---|---|---|
| H1 | Power-up → CAL → ACQ → HANDOVER → TRACK at 2.4 GHz | Locked; f error at handover ≤ ±9 MHz; SSL phase-locked within PHASE_WAIT |
| H2 | Start from every coarse band extreme (code 0, 31) and VCTRL rails | H1 holds |
| H3 | Handover latency | ≤ 4 REF cycles from FLL lock to SSL_EN |
| H4 | VCTRL disturbance at handover (R1 switch charge, possible IDAC pulse) | No cycle slip; VCTRL kick < 5 mV [CHOICE] |
| H5 | Phase tracking: integrated jitter / phase noise in TRACK (PSS/PNOISE or long transient) | Report |
| H6 | Loss of lock by VCO supply step −10 % ([CHEN] Fig. 34) | UNLOCK within 5 REF cycles; RELOCK; new HANDOVER |
| H7 | Loss of lock by VCTRL kick ±100 mV | Same |
| H8 | Large frequency jump (re-program FCW → new channel 2.32 GHz) | Full ACQ (coarse) and handover |
| H9 | Repeated handover: 20 disturb/relock cycles | 20 handovers, 0 ERROR, no stuck |
| H10 | F_DIV stopped (divider fault) | Watchdog → RESET → re-acquire when restored |
| H11 | Noise robustness: transient noise on, 10 µs in TRACK | No false unlock (UL_N, TDC monitor thresholds) |
| H12 | Wrong IDAC polarity (fault injection) | `st_stuck` → coarse retry → FAIL → ERROR (no endless loop) |

Waveforms for the report: REF, F_DIV, TDC code, COARSE, UP/DN, VCTRL, LOCKED, SSL_EN, R1_BYP, Com, state, f_OUT (from a frequency probe).

---

## 7. Virtuoso hierarchy (library `SRO_TDC_FLL_G90`)

| Cell | Views | Content |
|---|---|---|
| `top_handover_v1` | schematic, config | All blocks below |
| `sro_v_top_v1`, `sro_t_top_v1` | schematic, symbol | Block 1 |
| `div32_v1` | schematic | TSPC/CML ÷2 ×2 + std-cell ÷8 |
| `tdc_afe_top_v1` | schematic | Block 2 analog |
| `tdc_dig_v1` | functional (Verilog) → later std-cell netlist | `tdc_readout`, `tdc_slot`, `tdc_cal` |
| `idac_core_v1` | schematic | Block 3 analog |
| `fll_dig_v1` | functional | `idac_ctrl`, `idac_err_dec`, `fll_ctrl` |
| `ssl_top_v1` | schematic (Team 3) | SSPD, QSSPD, comparator, PG, VIC/Gm |
| `lf_v1` | schematic | R1, C1, C2, R1_BYP and VPRESET switches |
| `handover_dig_v1` | functional | `handover_fsm` |
| `tb_top_*` | schematic + ADE/AMS state | Scenarios of §6.2 |

Verilog cells imported with `ihdl` as functional views (runbook App. B); `config` view selects functional vs schematic per cell, so the same top can run I0…I3.

---

## 8. Integration order and team responsibilities

1. Freeze interfaces (this file §2) — all teams sign off.
2. Team 2: SRO-T + TDC (G3) with ideal VCO.
3. Team 1: IDAC (GPDK090 port) + `idac_ctrl` + `fll_ctrl` (G4) with behavioural VCO/TDC.
4. VCO owner: SRO-V (G2) → replace the behavioural VCO.
5. Team 3: SSPD/QSSPD/Gm/LF with an ideal VCO (independent gate).
6. Assembly I0 → I4 with the handover FSM.

## 9. Risks at system level

| Risk | Effect | Mitigation |
|---|---|---|
| Ring VCO phase noise too high | Poor jitter in TRACK | Wider SSL bandwidth; more VCO current; report honestly |
| SSL lock-in < FLL residual | Cycle slips after handover | LOCK_M with tighter DZ (`dz_lsb` = 0 near lock) or ×0.5 gain; Team 3 widens lock-in |
| Gain ×1.00 limit cycle (file 03 §6) | No LOCKED | ×0.50 or gear shift (decision D5) |
| AMS runtime | Few transistor-level cases | I0 for coverage, I2–I3 for selected cases only |
| Generic PDK | Numbers not silicon-predictive | State it in every report |
