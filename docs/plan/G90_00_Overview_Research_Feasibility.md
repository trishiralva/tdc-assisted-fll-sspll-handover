# 00 — Project Overview, Research Analysis and GPDK090 Feasibility Gate

Project: DVD_PBL — TDC-Assisted FLL and SSPLL Handover Controller
Technology: GPDK090 (90 nm CMOS) · Cadence Virtuoso + Spectre (+ Xcelium/AMS if licensed)
Revision: Plan v1, 06 Dec 2026 · Ports the earlier gpdk045 work (`IDAC_Step1_Runbook.md` Rev 2, `SRO_IDAC_Spec.md`) to gpdk090.

---

## 0. File map

| File | Content | Owner (team split) |
|---|---|---|
| `00_Overview_Research_Feasibility.md` (this file) | Paper analysis, spec verification, feasibility gate, frozen system numbers, Cadence/PDK setup, directory, schedule | All |
| `01_SRO_Design_Plan.md` | Block 1: switched ring oscillator cores (main VCO ring and TDC ring), transistor design, testbenches | Team 2 (TDC ring) + VCO owner |
| `02_TDC_Design_Plan.md` | Block 2: SRO-based TDC — timing, sampling, encoder, calibration, analog + Verilog, DNL/INL | Team 2 |
| `03_FLL_Design_Plan.md` | Block 3: coarse band search + fine TDC/IDAC FLL, controller RTL, loop model, acquisition tests | Team 1 (IDAC + controller) + Team 2 |
| `04_Handover_Controller_Assembly.md` | Assembly: SSL interface, handover FSM, loss-of-lock, recovery, top-level integration and verification | All, with Team 3 (SSPD + phase sync) |

### Labels used in every file

| Label | Meaning |
|---|---|
| **[HL]** | From Hong & Lin, *A Sub-Sampling PLL with a TDC-Based FLL*, VLSI-TSA/DAT 2023 (90 nm, 2.4 GHz). Your attached Fig. 2 is from this paper. |
| **[CHEN]** | From W. Chen et al., *A 21.8–41.6-GHz ... SSPLL With Dead Zone Automatic Controller*, IEEE TMTT 2024 (40 nm). |
| **[LI]** | From H. Li et al., *A 23.2-to-26-GHz ... Type-I FLL With Rapid Phase Alignment*, IEEE JSSC 2024 (28 nm). |
| **[WM]** | From H. Wang & O. Momeni, *... SSPLL With Subsampling Lock Detector*, IEEE TMTT 2021 (65 nm). |
| **[PROJ]** | From the existing behavioural project or the earlier runbook/spec. |
| **[DERIVED]** | Calculated in this plan from labelled values (calculation shown). |
| **[CHOICE]** | Design decision of this plan; can be changed at a decision gate. |
| **[EST]** | Hand estimate. Must be replaced by a Spectre number before it is quoted as a result. |
| **[VERIFY-PDK]** | Must be read from the installed GPDK090 documentation/models. Not assumed. |

No number in these files is a simulation result. Every result table has empty "measured" columns to be filled from Spectre logs.

---

## 1. What each paper actually contains (relevant parts)

### 1.1 [CHEN] — the paper the project is named after

| Item | What the paper has | Relevance |
|---|---|---|
| Process | 40 nm CMOS | Not 90 nm |
| Oscillator | **Quad-core LC oscillator** with E-M mixed-coupling resonance boosting and a 2-D mode-switch array; four modes 21.8–25.5, 23.8–29.2, 28.6–33.2, 32.7–41.6 GHz (Sec. III-A, Fig. 17) | **Not a ring oscillator.** The "switched" element is a resonance-mode switch, not switched delay cells |
| Reference | 100 MHz | Project uses 40 MHz |
| FLL | Divider chain (CML ÷2 ×2, TSPC ÷2/3 ×2, programmable TSPC) + three-state PFD/CP with **controllable dead zone** (Fig. 20) | Analog divider-based FLL, **no TDC** |
| Handover mechanism | **DZAC**: quadrature SSPD (QSSPD) samples I/Q of VCO/2; comparator Com = (V_sam,90° > V_sam,270°); region detector counts N0 cycles; EN enables/disables the FLL dead zone (Figs. 2–5, eq. (1)) | **This is the handover/loss-of-lock idea we reuse** (file 04) |
| Loop filter | R1 = 2 kΩ, C1 = 5 pF, C2 = 100 pF (off-chip in measurement) (Sec. III-D) | Reference values only |
| Results | 62.7–79.1 fs jitter, 18.3–23.6 mW, lock < 1.5 µs, DZAC 0.4 mW | Not achievable/claimable in 90 nm |

### 1.2 [HL] — the architecture in your attached Fig. 2 (same 90 nm node)

| Item | What the paper has |
|---|---|
| Process / ref / output | TSMC 90 nm, 40 MHz reference, 2.4 GHz output, VCO range 2.3–2.5 GHz, K_VCO ≈ 150 MHz/V |
| Main loop | SSPD + pulse generator (PG) + V-to-I converter (VIC) + 2nd-order LF (R1, C1, C2) + VCO + VCO buffer (Fig. 2) |
| FLL | ÷N divider (N = 32) → F_DIV,P/F_DIV,N (T_DIV = 13.33 ns) → TDC → DFF resampled at F_DIV,P/4 → subtract FCW → 5 bits + sign → IDAC controller → IDAC into LF; ±1 FCW LSB dead zone; R1 bypassed (EN) while IDAC injects (Fig. 2, Sec. II-A, II-D) |
| TDC | Coarse delay line (ΔT = 100 ps buffers + arbiters) + "10" detector + 8 time amplifiers (G_TA = 8) + fine TDC → **10-bit output**; resolution ΔT/G_TA = 12.5 ps (Fig. 3, Sec. II-B, after Lee & Abidi 2008) |
| Resolution equation | f_MIN = 2·f_RES = 2·(ΔT/G_TA)/(T_DIV/2)·f_OUT,N — eq. (1) |
| DLL | Locks ΔT = Tx/N_stage; CP coarse + arbiter/SAR/7-bit IDAC fine; leakage-suppressed CP (Fig. 4, Fig. 5) |
| Loop model | Period-domain linear model, IDAC I_U, C_TOT, K_VCO in ps/V, delay e^(−sT_d), T_d = ½ period of F_DIV,P/4; PM 50°, BW ≈ 4.2 MHz (Fig. 6, Sec. II-D) |
| Results | Behavioural lock 93.4 ns; transistor-level average 160 ns (simulated); **silicon: DLL failed to lock (gate leakage of oversized ΔT cells), TA path offsets > 4 LSB, FLL lock never measured** (Sec. III) |

### 1.3 [LI] — useful FLL/lock-detect techniques

Type-I digital FLL with coarse (C-TDC, 45 ps, 6-bit SC array) and fine (F-TDC, 10 ps flash, 5-bit DAC-varactor) loops; loop gain K = 0.5 (coarse) chosen for PVT margin (eqs. (12)–(16)); rapid phase aligner; **lock state controller: four consecutive TDC codes with all three differences within ±1** (Fig. 17(b)); **loose-lock detector: accumulated code difference C2 ≥ 2 or ≤ −2 → relock** (Fig. 17(a)); code limiter (max jump 20) so the VCO never dies during band switching; SS loop phase-locks in ≤ 300 ns once f_error is inside the lock-in range ≈ 2·f_BW, with no cycle slip.

### 1.4 [WM] — alternative frequency-acquisition/lock detection

Divider-less subsampling lock detector (SSLD): samples the mm-wave output with a 900 MHz auxiliary reference, counts V_det toggles in T_win = 400 ns with a 5-stage divider chain (f_th = 40 MHz), FSM S1/S2/S3 switches the SSPLL reference. Needs a second PLL (900 MHz). **Not adopted** (needs an extra PLL and is aimed at mm-wave divider power, which is not our constraint), but its state machine pattern (detect → acquire → re-phase → monitor) is used in file 04.

---

## 2. Verification of the existing project specifications

| Project spec | Value | In which paper? | Verdict for the transistor design |
|---|---|---|---|
| Reference | 40 MHz / 25 ns | **[HL]** yes; [CHEN], [LI] use 100 MHz | Keep |
| Oscillator range | 21.8–41.6 GHz | **[CHEN]** only (40 nm LC quad-core) | **Infeasible as a GPDK090 ring oscillator** — see Section 3. Replace by 2.4 GHz band ([HL]) for silicon-level work; keep mm-wave only in the behavioural model |
| TDC resolution | "5 bits" | Neither. In [HL] the **TDC output is 10 bits**; the **error word after subtracting FCW is 5 bits + sign** and drives a 5-bit IDAC | The behavioural model confused the error word with the TDC. Use a 10-bit TDC code, 5-bit + sign error |
| Measurement | Counter + TDC | [HL] mentions counter-based FLLs as prior art ([4] in [HL]); [LI] Sec. III-A discusses counters | Keep as **coarse/back-up** path (file 03); the fine FLL measures with the TDC only |
| Window | 16–1024 ref cycles | No | Valid only for the **coarse counter**. The fine FLL updates every 53.33 ns (≈ 2.1 ref cycles); a 16-cycle window there would make the loop 8–500× slower |
| Lock qualification | 8 consecutive | No. [LI] uses 4 codes (3 differences); [CHEN] uses N0 = 1…7 programmable | Make it a parameter `LOCK_M`, default 4, test 8 |
| Handover | < 4 ref cycles | No | Feasible **only** because the IDAC output is already zero inside the dead zone when lock is declared (file 04, Section 5.3) |
| Prescaler | ÷32 | **[HL]** N = 32 | Keep; also required by TSPC counter speed in 90 nm |
| Technology | GPDK090 | [HL] is 90 nm (TSMC) | Generic PDK: no RF-validated devices, no silicon correlation |

---

## 3. GPDK090 feasibility gate for 21.8–41.6 GHz

### 3.1 Required delay per stage

Ring oscillator: f_osc = 1 / (2 · N · t_d).

| Target | N = 3 (single-ended, minimum odd) | N = 2 (differential, minimum) | N = 4 (differential) |
|---|---|---|---|
| 21.8 GHz | t_d = 7.6 ps | 11.5 ps | 5.7 ps |
| 41.6 GHz | **t_d = 4.0 ps** | **6.0 ps** | **3.0 ps** |
| 2.4 GHz ([HL]) | 69 ps | 104 ps | **52 ps** |

### 3.2 What GPDK090 can deliver [EST — to be measured in TB `ring_limit`, file 01 §7]

- A 90 nm-class inverter has an FO1 delay of roughly 10–15 ps and an FO4 delay of roughly 30–40 ps. An unloaded 3-stage ring of minimum inverters therefore oscillates somewhere around 10–15 GHz at TT, lower at SS.
- Any useful oscillator adds tuning devices, a buffer, a divider input and wiring: realistic loaded rings in 90 nm sit at roughly 2–6 GHz.
- Required t_d at 41.6 GHz (4 ps) is **3–4× below** the unloaded FO1 delay. At 21.8 GHz (7.6 ps) it is still below FO1. **No ring topology in GPDK090 reaches the band.**
- An LC VCO is the only way to mm-wave, which is why [CHEN] uses one in 40 nm. In GPDK090 this needs validated inductor, varactor and RF MOS models and EM extraction of the tank. The generic kit is not characterised for this **[VERIFY-PDK: list the inductor/varactor PCells and whether their models are RF-valid]**. Even with an LC tank, a 40 GHz divider would need CML or injection-locked stages at high power.

**Verdict:** The 21.8–41.6 GHz target fails the gate for a switched ring oscillator in GPDK090. The gate is closed formally only after TB `ring_limit` reports the measured maximum frequency at TT/SS/FF (file 01, §7, test SV0); record that number here:

| Corner | f_max 3-stage min-size ring (measured) | f_max 4-stage diff ring (measured) |
|---|---|---|
| TT 27 °C | ___ | ___ |
| SS 125 °C, VDD −10 % | ___ | ___ |
| FF −40 °C, VDD +10 % | ___ | ___ |

### 3.3 Options

| Option | What | Pros | Cons | Recommendation |
|---|---|---|---|---|
| **A** | Implement the [HL] system point: 40 MHz → **2.4 GHz** (2.3–2.5 GHz locked range, wider coarse-tuned range), N = 32, TDC/IDAC FLL | Same node as [HL]; every system number has a paper source; ring VCO feasible at t_d ≈ 52 ps | Not the mm-wave band in the project title | **Adopt for all transistor-level work** |
| B | LC VCO at the highest frequency GPDK090 supports (likely ≤ 10 GHz) | Closer to SSPLL practice | Kit RF models unverified; contradicts "switched ring oscillator" | Only if a guide requires an LC VCO |
| **C** | Keep 21.8–41.6 GHz in the **behavioural** system (Verilog-A/Simulink VCO), with the transistor blocks scaled by the frequency plan (divider ratio N_mm such that F_DIV stays ≈ 75 MHz) | Shows the algorithms work at the paper's band | Not silicon-level | **Adopt alongside A** for the system demo |

**Decision D0 (needed from you/guide):** confirm A + C. All other files assume it.

---

## 4. Frozen system numbers (2.4 GHz implementation)

| Quantity | Value | Label |
|---|---|---|
| f_REF / T_REF | 40 MHz / 25 ns | [HL] |
| f_OUT nominal / T_OUT | 2.4 GHz / 416.67 ps (N_SS = 60 = f_OUT/f_REF) | [HL] |
| Divider N, F_DIV, T_DIV | 32, 75 MHz, 13.33 ns | [HL] |
| Measured interval | F_DIV high time T_DIV/2 = 6.667 ns | [HL] |
| Update clock | F_DIV/4 = 18.75 MHz, T_upd = 53.33 ns = 128 VCO cycles | [HL] |
| TDC LSB | 12.5 ps of T_DIV/2 ↔ 0.78 ps of T_OUT ↔ 4.5 MHz | [HL] eq. (1), [DERIVED] |
| FCW at 2.4 GHz | 533 (= 6.667 ns / 12.5 ps) | [DERIVED] |
| Min detectable error (±1 LSB DZ) | 2 × 4.5 = 9 MHz ≈ SSL lock-in f_REF/4 = 10 MHz | [HL] |
| Error word / IDAC | 5 bits + sign, ±1 LSB dead zone; I_U = 60 µA | [HL]/[PROJ] |
| C_TOT during FLL | 76.5 pF (R1 bypassed) | [PROJ] from [HL] Fig. 6 |
| K_VCO (fine path) | 150 MHz/V (−26 ps/V) | [HL] |
| ΔV per LSB per update, loop gain K | 60 µA × 53.33 ns / 76.5 pF = 41.8 mV → 6.27 MHz → K = 6.27/4.5 = 1.39 | [DERIVED] |
| VDD core | **[VERIFY-PDK]** (expected 1.2 V for GPDK090 core devices) | — |
| VCTRL window | 0.25·VDD … 0.75·VDD ([CHOICE]); at 1.2 V: 0.30–0.90 V → ±45 MHz fine range | [DERIVED, VDD-dependent] |
| Coarse band | 5-bit, step ≈ 45 MHz, coverage ≈ 1.7–3.1 GHz (±30 % PVT) | [CHOICE], file 01 |

**Consequence of porting from gpdk045 (1.0 V) to gpdk090:** the VCTRL window, IDAC compliance and every device size change; the loop gain K does not (it depends on I_U, T_upd, C_TOT, K_VCO only). Re-run `fll_model.py` with the new window before freezing file 03.

---

## 5. One-page system architecture

```
                         40 MHz REF ──┬───────────────────────────────────────┐
                                      │                                       │
              ┌──────────── SSL (main loop, Team 3) ─────────────┐            │
              │  SSPD (+QSSPD I/Q)  → PG → VIC/Gm → LF(R1,C1,C2) ─┼─ VCTRL ─┐  │
              └──────────▲───────────────────────────▲───────────┘         │  │
                         │ VCO I/Q (sine-like)       │ EN_SSL, R1_BYP      │  │
   ┌─────────────────────┴──────────┐                │                     ▼  │
   │ BLOCK 1a: SRO-V  band-switched │◄── COARSE[4:0] ┤               (IDAC   │
   │ 4-stage diff ring VCO 2.4 GHz  │◄── VCTRL ──────┼────────────── into LF)│
   └─────────────┬──────────────────┘                │                     ▲  │
                 │ CK_VCO (full swing)               │                     │  │
          ┌──────▼──────┐  F_DIV (75 MHz, 50 %)  ┌───┴─────────────────┐   │  │
          │ ÷32 divider ├───────────────────────►│ BLOCK 2: SRO-TDC     │   │  │
          └──────┬──────┘  slot/update strobes   │ (Block 1b ring +     │   │  │
                 │                               │  IDAC bias, sampler, │   │  │
                 │                               │  encoder, cal)       │   │  │
                 │                               └───┬─────────────────┘   │  │
                 │                                   │ CODE[9:0], CODE_VLD  │  │
                 │                               ┌───▼─────────────────┐   │  │
                 └──────────────────────────────►│ BLOCK 3: FLL         │───┘  │
                                                 │ coarse SAR + idac_ctrl│      │
                                                 │ + IDAC (5b+sign)      │      │
                                                 └───┬─────────────────┘      │
                                                     │ status                 │
                                                 ┌───▼──────────────────────▼─┐
                                                 │ ASSEMBLY: handover FSM,     │
                                                 │ lock/unlock (DZAC-style),   │
                                                 │ recovery, watchdog          │
                                                 └─────────────────────────────┘
```

### 5.1 Naming resolution: what "switched ring oscillator" means here

The project brief uses SRO for two different things: the oscillator the FLL tunes, and the TDC's timing element. [CHEN] has neither (it uses an LC quad-core). [HL] has an LC-style VCO and a DLL-referenced delay-line TDC. The earlier project spec (`SRO_IDAC_Spec.md`) already defines the SRO as the **TDC time base**. This plan resolves it as one Block-1 deliverable with two cores sharing one delay-cell methodology:

| Core | Name | Function | "Switched" means | Why |
|---|---|---|---|---|
| 1a | **SRO-V** | Main oscillator, tuned by FLL + SSL | 5-bit **band switching** of the stage current (coarse) + continuous VCTRL (fine) | A ring is the only GPDK090 oscillator without RF models; band switching gives a low K_VCO (150 MHz/V) over a wide PVT range |
| 1b | **SRO-T** | TDC time base | Rate switched between f_L and f_H by the measured window (never stops) | Project decision; replaces the [HL] DLL/TA TDC that failed in silicon |

---

## 6. Research-to-circuit mapping (RESEARCH_ANALYSIS table)

| Proposed circuit | Source | Paper location | Type |
|---|---|---|---|
| SSL: SSPD, PG, VIC, LF with R1 bypass switch EN | [HL] | Fig. 2, Sec. II-A, II-D | Paper |
| QSSPD + comparator + region detector for loss-of-lock | [CHEN] | Figs. 2–5, eq. (1), Fig. 19 | Paper, adapted (drives relock of a TDC-FLL instead of a PFD dead zone) |
| ÷32 divider producing F_DIV,P/F_DIV,N | [HL] | Fig. 2, Sec. II-B | Paper |
| TDC measuring T_DIV/2, 10-bit code, resampled at F_DIV/4 | [HL] | Fig. 2, Fig. 3, eq. (1) | Paper (function) |
| SRO-based TDC implementation | Project | `SRO_IDAC_Spec.md` | **Our implementation**, replaces [HL] Fig. 3/4 |
| FCW subtraction, ±1 LSB DZ, 5 b + sign, IDAC controller, IDAC | [HL] | Fig. 2, eq. (1) | Paper |
| `idac_ctrl` RTL with single output register | Project | Runbook Rev 2 Sec. 5–6 | Our implementation (verified RTL, open-source tools) |
| Period-domain loop model, K, PM | [HL] | Fig. 6, Sec. II-D | Paper; our model `fll_model.py` |
| Coarse band search with code limiter | [LI] | Sec. III-B, III-E | Other research, adapted to a ring current DAC |
| Lock detector (consecutive codes within ±1) | [LI] | Fig. 17(b) | Other research |
| Loose-lock detector in Track | [LI] | Fig. 17(a) | Other research (back-up to DZAC) |
| Band-switched ring VCO (SRO-V) | — | — | **Our implementation**; required by GPDK090 (Section 3) |
| Supply/headroom, sizes, VCTRL window | — | — | **GPDK090 modification** |

---

## 7. Cadence environment and connectivity (Phase 0)

You run Claude Code on Windows; Cadence runs on the college Linux server (and/or your VMware VM). Do not assume a shared filesystem.

| Step | Action | Output |
|---|---|---|
| 0.1 | From Windows (WSL or PowerShell): `ssh <user>@<server>`; confirm key-based login works non-interactively (`ssh -o BatchMode=yes <server> hostname`) | Remote shell works |
| 0.2 | File transfer: `scp`/`rsync -av SRO_TDC_FLL_GPDK090/ <server>:~/DVD_PBL/` (or `sshfs` if allowed) | Plan + scripts on server |
| 0.3 | Find the exact Cadence start sequence (the `source /…/cshrc.cadence` or module load you use). Capture it in `env/cadence_env.sh` so `ssh server 'bash -lc "source env/cadence_env.sh; spectre -version"'` works | Non-interactive tools |
| 0.4 | GUI only for viewing: X11 forwarding (`ssh -X`, VcXsrv/MobaXterm on Windows) or the college VNC. All generation is scripted (SKILL in `virtuoso -nograph`) | — |
| 0.5 | Tool inventory: `which virtuoso spectre ocean xrun genus pvs assura` + `-version` for each; `xrun -ams -version` for AMS | `03_PDK_Audit/tools.txt` |
| 0.6 | If the server is unreachable from your PC: work in the VM, or prepare scripts locally and run them by hand; never report a Cadence result that was not run | — |

### 7.1 PDK audit checklist → `PDK_AUDIT.md` (never assume)

1. GPDK090 install path and `cds.lib` entry; library name (expected `gpdk090`).
2. Spectre model file and section names for corners (expected e.g. NN/FF/SS/FS/SF) and whether Monte Carlo statistical sections exist.
3. Core MOS cell names (expected `nmos1v`, `pmos1v`) and I/O MOS (expected `nmos2v`, `pmos2v`); HVT/LVT variants if any.
4. Nominal and maximum VDD of core devices from the PDK reference manual.
5. L_min, W_min, grid, finger/multiplier CDF parameters; whether `w` is per-finger or total.
6. Resistor (poly/high-res), MIM/MOS capacitor cells and models.
7. Inductor/varactor PCells and whether they have RF models (for the feasibility record).
8. Standard-cell library for 90 nm (e.g. gsclib090) — liberty, Verilog models, CDL, LEF; DFF and TSPC-capable cells.
9. DRC/LVS decks (PVS/Assura), availability of PEX.
10. Smoke tests: (a) Spectre DC sweep of one `nmos1v`; (b) SKILL-generated schematic netlisted by OCEAN — check that W/L survive (CDF callbacks do not run from SKILL); (c) Xcelium compile of one Verilog file.

Never edit the PDK. Create library `SRO_TDC_FLL_G90` attached to the gpdk090 tech library.

---

## 8. Directory structure

```
SRO_TDC_FLL_GPDK090/
  00_References/          papers (read-only), Fig. 2 image
  01_Research_Analysis/   RESEARCH_ANALYSIS.md  (Sections 1, 2, 6 of this file)
  02_Architecture/        system diagrams (SVG master, PNG/PDF exports)
  03_PDK_Audit/           PDK_AUDIT.md, tools.txt, device_lines.txt, char/ (gm/Id lookup)
  04_Switched_Ring_Oscillator/  Architecture/ Schematics/ SKILL/ Testbench/ Simulations/ Results/ Documentation/
  05_TDC/                 Architecture/ Analog_Frontend/ Digital_Backend/ Schematics/ SKILL/ Verilog/ Testbench/ Simulations/ Calibration/ Results/ Documentation/
  06_FLL/                 Architecture/ Analog_Circuits/ Digital_Controller/ Schematics/ Verilog/ Testbench/ Simulations/ Results/ Documentation/
  07_Integration/         Interface_Specification/ Mixed_Signal/ Testbench/
  08_PVT_MonteCarlo/
  09_Reports/
  10_Final_Documentation/
  env/                    cadence_env.sh, params_g90.scs (single source of truth for sizes)
  logs/                   every run writes a log here
  STATUS.md               phase, date, what ran, pass/fail per spec with file reference
```

Versioning: every cell gets a suffix `_v1`, `_v2`…; a new version is a new cell, never an overwrite.

---

## 9. Sequence, gates and schedule

| Gate | Content | Depends on | Est. effort |
|---|---|---|---|
| G0 | Environment + PDK audit + smoke tests; D0 decided | — | 2–3 days |
| G1 | Device characterisation (gm/Id tables, inverter FO1/FO4, `ring_limit`) → feasibility table §3.2 filled | G0 | 2 days |
| G2 | Block 1: SRO-V and SRO-T verified (file 01 acceptance) | G1 | 1–2 weeks |
| G3 | Block 2: TDC verified with ideal VCO input, then with SRO-V (file 02) | G2 (SRO-T) | 2 weeks |
| G4 | Block 3: IDAC (ported) + controller + coarse SAR; closed loop with behavioural VCO, then SRO-V (file 03) | G2, G3 | 2 weeks |
| G5 | Assembly: handover FSM + SSL interface + unlock/recovery; system scenarios (file 04) | G4 + Team 3 SSPD | 1–2 weeks |
| G6 | PVT/MC, documentation, optional layout | G5 | 1 week |

Hard rules (from the brief, enforced at every gate): never fabricate results; never claim a run without its log; never edit the PDK; never overwrite; never integrate an unverified block; every number carries a label.

### Decision points

| ID | Question | Recommended |
|---|---|---|
| D0 | Frequency plan | Option A (2.4 GHz silicon-level) + C (mm-wave behavioural) |
| D1 | VDD and devices | From PDK audit; core devices only |
| D2 | `LOCK_M` | 4 (test 8 as the project asked) |
| D3 | Clocking of `idac_ctrl` | Mode B (clk = F_DIV) — needed for the < 4-ref-cycle handover (file 04) |
| D4 | Unlock detector | DZAC-style QSSPD region detector primary, TDC monitor back-up |
| D5 | Layout | Only if required by the course |
