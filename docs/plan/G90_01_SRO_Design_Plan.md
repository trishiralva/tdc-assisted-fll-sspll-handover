# 01 — Block 1: Switched Ring Oscillator (SRO) — Detailed Design Plan, GPDK090

Project DVD_PBL · Plan v1 · 06 Dec 2026 · Read `00_Overview_Research_Feasibility.md` first (labels, frozen numbers, feasibility gate).

Block 1 delivers two oscillator cores built from one delay-cell methodology:

| Core | Cell | Function | Target |
|---|---|---|---|
| **1a SRO-V** | `sro_v_top` | Main oscillator tuned by FLL (coarse code + IDAC on VCTRL) and SSL (VCTRL) | 2.4 GHz nominal; coarse coverage ≈ 1.7–3.1 GHz; fine K_VCO ≈ 150 MHz/V |
| **1b SRO-T** | `sro_t_top` | TDC time base, rate switched by IN | f_L ≈ 635 MHz, f_H ≈ 1.27 GHz (from `SRO_IDAC_Spec.md`, rescaled for gpdk090 in §4) |

Neither architecture comes from [CHEN] (LC quad-core) or [HL] (LC-type VCO, DLL delay-line TDC). Both are **our implementation**, required by the GPDK090 feasibility gate (file 00 §3).

---

## 1. Architecture investigation

| Topology | f range in 90 nm | Tuning | Diff./quadrature | Supply sensitivity | Verdict |
|---|---|---|---|---|---|
| Conventional inverter ring (odd N) | Highest per stage | Only via VDD | No | Very high | Not tunable cleanly |
| Current-starved single-ended ring | Wide, ~linear f vs I | Current | No | Medium (current-fed top node) | **SRO-T** (simple, 2N phases, small) |
| Differential (Maneatis symmetric load) | Medium | V_bias, replica | Yes | Low | Good, but needs replica bias loop; lower swing; more area |
| Pseudo-differential: two current-starved inverter rings cross-coupled by small latch inverters | High | Current | **Yes, even N → quadrature at N = 4** | Medium | **SRO-V** |
| Multi-band ring (switched current/caps) | Wide | Digital band + analog fine | Depends | — | Used inside SRO-V as the coarse band |
| CCO (current-controlled) | — | I | — | — | SRO-V and SRO-T are both CCOs fed by DACs/V-I |
| LC VCO | Narrow, high Q | Varactor | Yes | Low | Rejected: GPDK090 RF models unverified (file 00 §3) |

### Why SRO-V is a 4-stage pseudo-differential current-fed ring

1. **Delay per stage:** t_d = 1/(2·N·f) = 52 ps at N = 4, 2.4 GHz — about 1.5 FO4 in 90 nm [EST], comfortable with tuning and buffer load.
2. **Quadrature for free:** a 4-stage differential ring gives 0°/45°/…/315° taps; 0°/90°/180°/270° feed the [CHEN]-style QSSPD region detector used for loss-of-lock (file 04). An odd single-ended ring cannot.
3. **Differential outputs** for the SSPD and for a 50 %-duty divider input.
4. **Current feed at the top node** makes f ≈ proportional to I and gives supply rejection; the band DAC and the VCTRL V-I add currents at the same node.

---

## 2. SRO-V (core 1a)

### 2.1 Frequency relation

Each of the 2N = 8 internal nodes charges once per period to the virtual supply V_X. With C_node the total node capacitance (inverter gates, latch inverter, drains, wiring, tap-buffer gates):

  I_tot ≈ f · (2N · C_node) · V_X    ⇒   f ≈ I_tot / (2N · C_node · V_X)        (1)

[EST] C_node ≈ 15 fF, V_X ≈ 0.9 V → 2N·C_node·V_X ≈ 108 fC → df/dI ≈ 9.3 MHz/µA, I_tot(2.4 GHz) ≈ 260 µA.
Equation (1) is first-order: V_X rises with I, so f(I) is sub-linear. Phase 3 replaces it by a measured f(I) curve.

### 2.2 Tuning plan

  I_tot = I_base + n_c · I_band + I_fine(VCTRL)

| Part | Value | Derivation | Label |
|---|---|---|---|
| Fine gain needed | K_VCO = 150 MHz/V | [HL]; keeps FLL loop gain K = 1.39 | [HL] |
| Fine transconductance | G_fine = K_VCO / (df/dI) = 150 / 9.3 ≈ **16 µA/V** | (1) | [DERIVED/EST] |
| Fine V-I | NMOS source-degenerated, R_deg ≈ 1/G_fine ≈ 60 kΩ, mirrored into the top node | Low G → linear, low K_VCO, low VCTRL noise injection | [CHOICE] |
| Fine range | VCTRL 0.30–0.90 V (at VDD = 1.2 V) → ±45 MHz around mid-rail | file 00 §4 | [DERIVED, VDD-dependent] |
| Band step | Δf_band ≈ 45 MHz (≈ ½ of the 90 MHz fine span → 2× overlap) → I_band ≈ 4.8 µA | (1) | [CHOICE/EST] |
| Bands | 5 bits (32 bands) → 32 × 45 MHz ≈ 1.44 GHz span; with I_base ≈ 170 µA → ≈ 1.6–3.1 GHz | covers ±30 % PVT around 2.4 GHz | [CHOICE/EST] |
| Coarse residual | ≤ ±½ step = ±22.5 MHz < ±25 MHz required by the fine FLL | Runbook F6 | [DERIVED] |

Binary band DAC: monotonic required; DNL up to ±0.5 band still leaves overlap because the fine span (90 MHz) is 2× the step.

### 2.3 Circuit (transistor level)

```
 VDD ─┬───────────────┬────────────────────┬──────────────
      │               │                    │
   MPB (I_base)   MPC<4:0> (n_c·I_band)  MPF (mirror of I_fine)
      │  gate VBP     │ via switch MSC<k>  │ gate VBPF
      └───────────────┴────────────┬───────┘
                                   │  X  (virtual supply, C_X decap ≥ 1 pF)
          ┌──────────┬─────────────┼────────────┬──────────┐
       stage 1    stage 2       stage 3       stage 4    (each = 2 main inverters
          │          │             │             │         + 2 latch inverters)
         VSS ... (NMOS sources to VSS; current set only at the top)

 Ring wiring: OUTP_i → INP_(i+1), OUTN_i → INN_(i+1), stage 4 → stage 1 CROSSED (OUTP4→INN1, OUTN4→INP1)
 Latch:       weak inverters OUTP_i ↔ OUTN_i (back-to-back), size ratio r = W_latch/W_main ≈ 0.3–0.4
 Fine V-I:    VCTRL → MNF (gate) with R_deg to VSS → I_fine → PMOS mirror MPF0/MPF → node X
 Taps:        8 phases, each loaded by an identical dummy-matched tap buffer (equal load on every node)
```

Even-N differential ring: the crossed last stage provides the inversion. The latch inverters force P/N to be complementary; ratio r < 0.5 so the latch never overpowers the main path (r too large → ring latches statically; r too small → P/N drift into in-phase/common mode). r is swept in Phase 4.

### 2.4 Device table (starting values — every W/L is replaced in Phase 3 from gm/Id data)

Instance names follow the schematic. Bulk: NMOS to VSS, PMOS to VDD. The ring PMOS sources sit at X (below VDD), so they see body effect; Phase 4 compares bulk-to-VDD (simpler, no separate n-well) with bulk-to-X and records the choice.

| Instance | Type | Model | W | L | m | D | G | S | B | Purpose / sizing basis |
|---|---|---|---|---|---|---|---|---|---|---|
| MNi_P / MNi_N (i=1..4) | NMOS | nmos1v [VERIFY] | 1.0 µm [EST] | L_min (≈ 0.10 µm) [VERIFY] | 1 | OUTP_i / OUTN_i | INP_i / INN_i | VSS | VSS | Main pull-down; t_d target 52 ps |
| MPi_P / MPi_N | PMOS | pmos1v | 2.0 µm [EST] | L_min | 1 | OUTP_i / OUTN_i | INP_i / INN_i | X | VDD | Main pull-up from virtual supply X; ratio ≈ µn/µp [VERIFY from char] |
| MNLi_P / MNLi_N | NMOS | nmos1v | 0.35 µm | L_min | 1 | OUTP_i / OUTN_i | OUTN_i / OUTP_i | VSS | VSS | Latch, r ≈ 0.35 |
| MPLi_P / MPLi_N | PMOS | pmos1v | 0.7 µm | L_min | 1 | OUTP_i / OUTN_i | OUTN_i / OUTP_i | X | VDD | Latch |
| MPB | PMOS | pmos1v | 20 µm | 0.5 µm | 1 | X | VBP | VDD | VDD | I_base ≈ 170 µA, V_dsat ≈ 0.15 V |
| MPC_k (k=0..4) | PMOS | pmos1v | W_u·2^k (W_u ≈ 0.6 µm) | 0.5 µm | 2^k | nC_k | VBP | VDD | VDD | Band unit I_band ≈ 4.8 µA |
| MSC_k | PMOS | pmos1v | 1.0 µm·2^k | L_min | 1 | X | CBn_k | nC_k | VDD | Band switch (on = gate low) |
| MNF | NMOS | nmos1v | 2 µm | 0.5 µm | 1 | nF | VCTRL | nR | VSS | Fine V-I input |
| RDEG | res | poly [VERIFY] | — | — | — | nR | — | VSS | — | ≈ 60 kΩ; sets G_fine ≈ 16 µA/V |
| MPF0 | PMOS | pmos1v | 4 µm | 0.5 µm | 1 | nF | nF | VDD | VDD | Diode of fine mirror |
| MPF | PMOS | pmos1v | 4 µm | 0.5 µm | 1 | X | nF | VDD | VDD | Fine mirror 1:1 |
| MBIAS0 / RBIAS | PMOS/res | — | — | 0.5 µm | — | — | — | — | — | Bias: ideal IREF first (Phase 3), then β-multiplier (Phase 6) |
| CX | cap | MIM/MOS [VERIFY] | — | — | — | X | — | VSS | — | ≥ 1 pF decap on X (kills per-edge ripple) |
| Tap buffers | inv | 0.5/1.0 µm | L_min | — | — | — | — | — | — | One identical buffer per node; 0°/90°/180°/270° buffers drive loads, the other four drive dummies |

### 2.5 Output, loading and voltage domain

- Ring nodes swing 0…V_X (≈ 0.7–1.0 V, not full VDD). **Do not drive the divider or TDC directly.**
- `sro_v_obuf`: AC-coupled self-biased inverter (resistive feedback) → full-swing CMOS inverter chain on VDD → `CK_VCO_P/N` for the ÷32 divider. Second, separate buffer for the SSPD (team 3) taken from the 0°/180° nodes (sine-like, smaller swing is acceptable for sampling) and for the QSSPD (90°/270°).
- Equal capacitive load on all 8 nodes (dummies) keeps phase spacing uniform (quadrature error budget for the QSSPD region detector: [CHEN] shows tolerance up to ≈ 60° — Fig. 14 — so this is not critical).

### 2.6 Startup

Pseudo-differential rings can (a) settle in a static latched state if r is too high, (b) oscillate in an unwanted mode (P and N in phase). Mitigation and checks:

1. r ≤ 0.4 (sweep 0.2–0.5 in Phase 4).
2. Transient from all nodes at 0 V and from random ICs (`ic` with ±10 mV offsets) at every corner; require oscillation within 20 ns.
3. `osc_en` (active-high): when low, MPB/MPC/MPF gates go to VDD (current off) and node OUTP1 is pulled low by a small NMOS → defined start state. Add `MEN` switch devices to the table in Phase 4.
4. Minimum band code at SS/125 °C/VDD−10 % must still oscillate (FLL may sit there).

### 2.7 Power [EST]

I_tot ≈ 170–330 µA ring + ≈ 100–300 µA buffers at 1.2 V → ≈ 0.4–0.8 mW. Measured value goes in the table of §8.

### 2.8 PVT sensitivity

f ∝ I/(C·V_X): PVT spread of C and of V_X (V_th-dependent) gives ±25–35 % [EST]. The coarse band covers it; the bias current reference's own PVT spread adds to this. Supply pushing (df/dVDD) is reduced by the current feed; measure it ([CHEN] Fig. 36 reports 130–420 MHz/V for its LC — our target < 300 MHz/V).

### 2.9 Phase noise (needed by Team 3)

Ring VCOs are noisy; the SSPLL's wide bandwidth suppresses in-band VCO noise. Measure PSS + PNOISE at 2.4 GHz: L(1 MHz), L(10 MHz). These numbers feed the SSL bandwidth choice (file 04). No target is imposed here; report it.

---

## 3. SRO-V frequency-control interface

| Pin | Dir | Type | Domain | Notes |
|---|---|---|---|---|
| `VCTRL` | in | analog | 0.30–0.90 V | From LF (IDAC during FLL, Gm during SSL) |
| `COARSE<4:0>` | in | digital | DVDD (same VDD) | From coarse SAR (file 03); internally inverted for PMOS switch gates; flop-driven, changed only while FLL fine path is off |
| `OSC_EN` | in | digital | DVDD | Start/stop |
| `IREF_V` | in | current | — | 10 µA reference (ideal in Phases 3–5) |
| `CK_VCO_P/N` | out | full-swing CMOS | VDD | To ÷32 |
| `SS_I_P/N`, `SS_Q_P/N` | out | analog (sine-like) | 0…V_X | To SSPD/QSSPD (team 3) |
| `VDD_VCO`, `VSS` | supply | — | — | Separate analog supply pin from digital |

---

## 4. SRO-T (core 1b, TDC time base)

### 4.1 Topology

7-stage single-ended current-starved inverter ring, current injected into the top (virtual-supply) node X_T: I_L always on; ΔI steered into X_T while `IN = 1`, otherwise into a dummy node held at the same voltage (current steering, no on/off of a source). 2N = 14 phase states per period. This is `SRO_IDAC_Spec.md` R1/R10, unchanged in concept.

Why 7 stages: 14 phase states per period give 14× the phase resolution of a plain cycle counter while keeping the sampling bank (14 flops) small; per-stage delay at f_H = 1/(14·1.27 GHz) = 56 ps — comfortable in 90 nm. Why it never stops (SRO, not gated RO): no phase residue is lost between measurements, so the quantisation error is first-order noise-shaped by the first difference in the readout (file 02).

### 4.2 Design point (re-derived for gpdk090)

From file 02 eq. (3): D = 2N·T_OUT·(128·f_L + 16·Δf). For D = 533 at T_OUT = 416.67 ps with Δf = f_L (f_H = 2 f_L): **f_L = 634.5 MHz, f_H = 1.269 GHz** [DERIVED] — technology-independent.

Current [EST]: I ≈ N·C_stage·V_XT·f; C_stage ≈ 8 fF in 90 nm (vs 4 fF assumed in gpdk045), V_XT ≈ 0.8 V → I_L ≈ 28 µA, ΔI ≈ 28 µA. The SRO bias IDAC spec (R2, R3, R12) is rescaled with the measured f(I) curve in Phase 3; its structure (5-bit trims on I_L and ΔI, ±40 %, current steering, own bias branch) is unchanged.

### 4.3 Device table (starting values)

| Instance | Type | W | L | D | G | S | B | Purpose |
|---|---|---|---|---|---|---|---|---|
| MNTi (i=1..7) | nmos1v | 0.6 µm | L_min | P_i | P_(i−1) (P_0 ≡ P_7) | VSS | VSS | Inverter pull-down |
| MPTi | pmos1v | 1.2 µm | L_min | P_i | P_(i−1) | X_T | VDD | Inverter pull-up from X_T |
| MPL (I_L source) | pmos1v | from IDAC spec | 0.5 µm+ | X_T | VBP_L (trim) | VDD | VDD | Always-on base current |
| MPD (ΔI source) | pmos1v | from IDAC spec | 0.5 µm+ | nD | VBP_D (trim) | VDD | VDD | Switched current |
| MSW_IN | pmos1v | 1 µm | L_min | X_T | IN_b | nD | VDD | Steer ΔI into ring when IN = 1 |
| MSW_DM | pmos1v | 1 µm | L_min | X_DM | IN | nD | VDD | Steer ΔI into dummy when IN = 0 |
| Dummy load | replica | — | — | X_DM | — | — | — | Holds X_DM ≈ V(X_T) (replica ring stage or diode-connected NMOS sized to match) — keeps nD constant → no switching transient (R10: turn-on/off mismatch < 3 ps) |
| Tap restorers | inv | 0.4/0.8 µm | L_min | — | P_i | — | — | One per tap, powered from **VDD**, input threshold placed for the 0…V_XT swing (skewed sizing) → full-swing taps for the sampling flops (file 02) |

### 4.4 SRO-T interface

| Pin | Dir | Notes |
|---|---|---|
| `IN` | in | Measurement window (slot-3 F_DIV high, generated in file 02); must have < 3 ps difference between rise and fall propagation to the steering pair |
| `TRIM_L<4:0>`, `TRIM_D<4:0>` | in | From TDC calibration logic |
| `PH<13:0>` (or `TAP<6:0>` full swing) | out | 7 taps × both edges = 14 states |
| `CNT_CLK` | out | Tap 0 (full swing) for the cycle counter |
| `EN` | in | Must stay on during all FLL/Track operation |

---

## 5. Can the SRO serve the TDC? (answer for the brief §5.1)

Yes, with three conditions derived here and in file 02: (1) its frequency must be calibrated against REF to 0.1 % (TDC scale accuracy; FLL must land within ±1 LSB of FCW, i.e. 1/533 = 0.19 %); (2) its taps must be level-restored to full VDD before sampling; (3) it must never stop. The **VCO ring (SRO-V) is not used as the TDC element**: it is the quantity being measured, and its frequency moves during acquisition.

---

## 6. Schematic generation (SKILL)

Library `SRO_TDC_FLL_G90`. Generated bottom-up by SKILL in `virtuoso -nograph`, each file ends with `exit()`; templates adapted from the runbook Appendix B (`idacMos`/`idacStub` helpers — rename to `g90Mos`/`g90Stub`).

| Cell | Pins | Script |
|---|---|---|
| `sro_v_stage_v1` | `inp inn outp outn x vdd vss` | `04_.../SKILL/10_sro_v_stage.il` |
| `sro_v_band_v1` | `cb<4:0> vbp x vdd` | `11_sro_v_band.il` |
| `sro_v_fine_v1` | `vctrl x vdd vss` | `12_sro_v_fine.il` |
| `sro_v_bias_v1` | `iref en vbp vdd vss` | `13_sro_v_bias.il` |
| `sro_v_obuf_v1` | `in out vdd vss` | `14_sro_v_obuf.il` |
| `sro_v_top_v1` | per §3 | `19_sro_v_top.il` |
| `sro_t_stage_v1`, `sro_t_steer_v1`, `sro_t_top_v1` | per §4.4 | `20_…`, `21_…`, `29_…` |

Wiring method: every terminal gets a short stub wire with a net label (connectivity by name), plus explicit wires for the ring loop so the schematic is readable. After each cell: `schCheck` must return 0 errors/0 warnings (floating nets, shorts), `dbSave`, symbol from pin list. **Connectivity verification:** netlist with OCEAN (`createNetlist`), diff against the hand Spectre netlist (`env/params_g90.scs` + `sro_*.scs`) with a script that compares instance → (model, W, L, m, D, G, S, B) tuples. Mismatch = fail.

---

## 7. Testbenches and simulations

All runs: Spectre, command line, PSF ASCII, parsed by `scripts/parse_psf.py`; logs in `logs/`. Measurements by OCEAN/Python (`frequency()`, `riseTime`, average current).

| ID | Testbench | Analyses | Extracts | Acceptance |
|---|---|---|---|---|
| SV0 | `tb_ring_limit` | tran: 3-stage min ring; 4-stage diff ring with no load | f_max at TT/SS/FF → file 00 §3.2 | Recorded (closes feasibility gate) |
| SV1 | `tb_sro_v_dc` | dcOp with OSC_EN = 0 and 1 (+ ic) | V(X), currents, region of every bias device | Bias devices saturated with ≥ 50 mV margin |
| SV2 | `tb_sro_v_start` | tran 0–50 ns from zero IC, random IC (10 seeds) | Start time to 90 % amplitude | Oscillates < 20 ns, correct differential mode, every corner |
| SV3 | `tb_sro_v_ss` | tran 200 ns, skip 100 ns | f, duty, amplitude on all 8 nodes, P/N phase, quadrature error | Duty after buffer 50 ± 2 %; quadrature error reported |
| SV4 | `tb_sro_v_fvc` | VCTRL 0–VDD sweep (tran per point or parametric) at codes 0, 8, 16, 24, 31 | f(VCTRL), K_VCO in window | K_VCO 150 MHz/V ± 30 %, monotonic over 0–VDD (runbook V1), never stops |
| SV5 | `tb_sro_v_fcode` | code 0–31 at VCTRL = mid | f(code), step, DNL in bands | Monotonic; step 30–60 MHz; adjacent bands overlap ≥ 20 MHz within the VCTRL window |
| SV6 | `tb_sro_v_pwr` | tran, average I(VDD_VCO) | P vs f (code sweep) | Report; P–f plot |
| SV7 | `tb_sro_v_pvt` | SV4/SV5 at corners × VDD ±10 % × −40/27/125 °C | Coverage of 2.4 GHz at mid-VCTRL by some code | **2.4 GHz reachable with VCTRL inside 0.35–0.85 V at every corner** |
| SV8 | `tb_sro_v_pn` | PSS + PNOISE at 2.4 GHz | L(100 kHz…10 MHz) | Report (input to SSL design) |
| SV9 | `tb_sro_v_push` | VDD step 1.08 → 1.2 → 1.32 V | Supply pushing | < 300 MHz/V [CHOICE] |
| SV10 | `tb_sro_v_mc` | Monte Carlo 200 runs (if statistical models exist) | f at code 16 / mid VCTRL, K_VCO | σ reported; coverage holds at ±3σ |
| ST1 | `tb_sro_t_ss` | tran, IN = 0 and 1 | f_L, f_H, ratio | f_L 635 MHz ± 40 % untrimmed, trim brings within ±1.25 % |
| ST2 | `tb_sro_t_switch` | IN pulse 6.667 ns every 53.33 ns | Phase accumulated vs ideal; rise/fall propagation mismatch | Mismatch < 3 ps (R10) |
| ST3 | `tb_sro_t_trim` | trim codes 0–31 each | Monotonic trim, ±40 % range | R4 |
| ST4 | `tb_sro_t_pvt` / MC | corners, MC | f_L, f_H spread; minimum code still oscillates (R5) | R5 |
| ST5 | `tb_sro_t_noise` | PNOISE or tran noise | Accumulated jitter over 53.33 ns | < 0.03 % rms (R7) ≈ 16 ps rms of 53 ns |

Waveforms to save as PNG/PDF from each: SV2 startup, SV3 differential output, SV4 f–VCTRL family, SV5 f–code, SV6 P–f, SV7 PVT overlay, ST2 switching.

### Spectre netlist skeleton (TEMPLATE — device lines from `03_PDK_Audit/device_lines.txt`)

```spectre
// 04_Switched_Ring_Oscillator/Testbench/sro_v_stage.scs
simulator lang=spectre
subckt sro_v_stage inp inn outp outn x vdd vss
  MN_P  (outp inp vss vss) nmos1v w=wn  l=lmin
  MP_P  (outp inp x   vdd) pmos1v w=wp  l=lmin
  MN_N  (outn inn vss vss) nmos1v w=wn  l=lmin
  MP_N  (outn inn x   vdd) pmos1v w=wp  l=lmin
  MNL_P (outp outn vss vss) nmos1v w=wn*r l=lmin
  MPL_P (outp outn x   vdd) pmos1v w=wp*r l=lmin
  MNL_N (outn outp vss vss) nmos1v w=wn*r l=lmin
  MPL_N (outn outp x   vdd) pmos1v w=wp*r l=lmin
ends sro_v_stage

subckt sro_v_ring x vdd vss p1 n1 p2 n2 p3 n3 p4 n4
  S1 (n4 p4 p1 n1 x vdd vss) sro_v_stage   // crossed feedback: INP1=OUTN4, INN1=OUTP4
  S2 (p1 n1 p2 n2 x vdd vss) sro_v_stage
  S3 (p2 n2 p3 n3 x vdd vss) sro_v_stage
  S4 (p3 n3 p4 n4 x vdd vss) sro_v_stage
ends sro_v_ring
```

```spectre
// tb_sro_v_fvc.scs
simulator lang=spectre
include "<GPDK090_MODEL_FILE>" section=<TT>          // [VERIFY-PDK]
include "../../env/params_g90.scs"
include "sro_v_top.scs"
parameters vc=0.6 code=16
VDD  (vdd 0) vsource dc=vdd_nom
VC   (vctrl 0) vsource dc=vc
IREF (vdd iref) isource dc=10u
// code -> cb<4:0> (bit sources), osc_en=1
X1 (vctrl cb4 cb3 cb2 cb1 cb0 en iref ckp ckn sip sin sqp sqn vdd 0) sro_v_top
ic X1.XR.p1=0.6 X1.XR.n1=0.0
tr tran stop=200n maxstep=2p
swp sweep param=vc start=0 stop=vdd_nom step=0.05 { tr2 tran stop=120n maxstep=2p }
```

---

## 8. Results tables (to be filled from logs only)

| Metric | Target | TT | SS/125 °C/−10 % | FF/−40 °C/+10 % | Log file |
|---|---|---|---|---|---|
| f at code 16, VCTRL mid | 2.4 GHz ± 30 % | | | | |
| K_VCO in window | 150 MHz/V ± 30 % | | | | |
| Band step (mean / max) | 45 / ≤ 60 MHz | | | | |
| Band overlap (min) | ≥ 20 MHz | | | | |
| Start-up time | < 20 ns | | | | |
| Power at 2.4 GHz | report | | | | |
| L(1 MHz) | report | | | | |
| Supply pushing | < 300 MHz/V | | | | |
| SRO-T f_L / f_H untrimmed | 635 / 1269 MHz | | | | |
| SRO-T switch mismatch | < 3 ps | | | | |

---

## 9. Acceptance (gate G2)

SRO-V: starts reliably at all corners; sustained oscillation in the correct differential mode; monotonic f(VCTRL) over 0–VDD; 2.4 GHz reachable at every corner inside the VCTRL window; band overlap met; power, phase noise and pushing documented; schematic netlist = hand netlist.
SRO-T: f_L/f_H trim range covers corners; switching mismatch < 3 ps; never stops at the lowest code; accumulated jitter within R7.

## 10. Risks

| Risk | Mitigation |
|---|---|
| f(I) much more sub-linear than (1) → K_VCO varies across bands | Measure per band; FLL gain select (×0.5…×1.25) in `idac_ctrl`; or make I_fine proportional to band current |
| Latch ratio wrong → no start or wrong mode | r sweep, OSC_EN reset device |
| Ring phase noise too high for the SSL | Report early to Team 3; larger C/I (more power) trades noise |
| V_X too high at FF (devices leave saturation) | Cap code range; check SV1 at FF |
| Generic PDK lacks statistical models | State MC as not available; use corners only |
