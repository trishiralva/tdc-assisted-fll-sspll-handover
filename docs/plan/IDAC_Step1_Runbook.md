---
title: "Loop IDAC (gpdk045) and IDAC Controller (Verilog): Step 1 Execution Runbook"
subtitle: "Revision 2 · analog IDAC in Cadence Virtuoso/Spectre with gpdk045, controller in synthesizable Verilog · written for Claude Code to execute"
---

<div class="meta">Project DVD_PBL (TDC-assisted FLL and SSPLL handover controller) · Step 1 of 2 · Rev 2 · 11 Nov 2026 · supersedes Rev 1 of 10 Nov 2026</div>

# 0. Read this first

## 0.1 What changed from Rev 1

| Area | Rev 1 | Rev 2 | Reason |
|------------|----------------------|------------------------------------|------------------------------|
| IDAC controller | Verilog-A model, gate-level version optional | **Synthesizable Verilog-2001** (`rtl/idac_ctrl.v`), simulated in Xcelium, synthesized in Genus, co-simulated with the transistor IDAC in AMS | Project decision |
| Register placement | Fig. 2 order: DFF, subtractor, combinational controller | DFF, subtractor, controller and dead-zone block merged into one module with its **single register at the output** | Analog switches driven straight from flip-flops (no glitches); latency unchanged |
| TDC | DLL-based TDC of Fig. 2 | Switched ring oscillator (SRO) TDC from the project summary; this runbook fixes the **timing contract** the TDC must meet | Project summary |
| Lock target | ±20 to ±130 MHz in under 500 ns | **Fine FLL: any start inside the VCTRL window, ≤ ±75 MHz, in under 500 ns.** Larger errors need the coarse band | Fig. 6 VCO gain × IDAC compliance = ±37 MHz from mid-rail; ±130 MHz needs 0.87 V of VCTRL travel in a 1.0 V supply |
| Controller features | Decode and dead zone only | Plus: code-valid, programmable dead zone, gain select, polarity invert, bias power sequencing, test force mode, stuck detector, status for the FSM | Edge cases found in this revision (Section 7) |
| Analog spec | S1 to S15 | Plus S16 to S20: floating-input safety, supply mismatch, sign-correct outside compliance, bias start-up, input capacitance | Interface with a separate digital block |
| Verification status | Only the Python model had been run | **Controller verified here with open-source simulators** (Appendix G). Analog work is still entirely to do in Cadence | |

## 0.2 Scope

**In scope (this runbook):**

1. **Loop IDAC** `idac_core`: 5-bit + sign current DAC, 60 µA per LSB, gpdk045, designed and verified in Cadence Virtuoso / Spectre.
2. **IDAC controller** `idac_ctrl`: synthesizable Verilog, verified in Xcelium, synthesized to gsclib045 in Genus.
3. Their integration: mixed-signal (AMS) simulation of the Verilog controller driving the transistor IDAC, and a closed-loop FLL test with behavioural models of the rest of the loop.

**Out of scope, but their interfaces are fixed here (Section 3):** the SRO TDC and its readout (`sro_tdc_readout.v`), the SRO bias IDAC (`SRO_IDAC_Spec.md`), the handover FSM and lock detector, the coarse-band search, the VCO, divider, SSPD + charge pump and loop-filter switches.

## 0.3 Sources and labels

The system numbers come from two figures supplied with the project ("Fig. 2" block diagram, "Fig. 6" period-domain model), most likely from Y.-M. Hong and T.-H. Lin, *A Sub-Sampling Phase-Locked Loop with a TDC-Based Frequency-Locked Loop*, VLSI-TSA/VLSI-DAT 2023. The full text, including the paper's own IDAC circuit, was not available. Every number carries a label:

- **[FIG]** printed in Fig. 2 or Fig. 6.
- **[DERIVED]** calculated from [FIG] values by `fll_model.py` (Appendix F).
- **[CHOICE]** a design decision made in this plan, open to change at a decision gate.
- **[VERIFIED]** measured in this revision by running the delivered RTL and testbenches (Appendix G). None of it was run in Cadence.

## 0.4 What is already done, and what Claude Code does

Done in this revision, with Icarus Verilog 12, Verilator 5 and Yosys 0.70 (not Cadence):

- RTL `idac_err_dec.v` + `idac_ctrl.v` written; bit-exact against the Python reference on **54,064 golden vectors**.
- Self-checking testbench: 15 directed scenarios, 11 continuous monitors, 40,000-cycle random stress, in **four builds** (clocking A/B × `SKIP_N` 0/1); SystemVerilog assertions under Verilator. All pass, lint clean.
- Synthesis: **no latches; all 11 analog-facing output bits driven directly by flip-flops**; the synthesized netlist passes the same testbench in all four builds.
- Closed loop (RTL + behavioural VCO/TDC/IDAC): lock times **match the Python model within 2 ns**.
- Fault injection: 17 deliberate bugs; every one that can be observed in a build is caught.

Claude Code's job: everything in Cadence, Phases 0 to 12 (Section 9): rerun the controller regression in Xcelium, synthesize it in Genus, design and verify the analog IDAC in gpdk045, co-simulate both, run the closed loop with the transistor IDAC, and capture the result in Virtuoso.

# 1. System context

<div class="fig">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 330" width="720" font-family="DejaVu Sans, Arial, sans-serif" font-size="12">
<defs><marker id="ar" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#333"/></marker>
<marker id="ab" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1f5fbf"/></marker></defs>
<rect x="10" y="30" width="120" height="56" rx="6" fill="#fff" stroke="#888"/>
<text x="70" y="54" text-anchor="middle">SRO TDC</text><text x="70" y="72" text-anchor="middle" font-size="10">+ readout</text>
<rect x="190" y="18" width="190" height="80" rx="6" fill="#e3edfb" stroke="#1f5fbf" stroke-width="2.5"/>
<text x="285" y="44" text-anchor="middle" font-weight="bold">idac_ctrl</text>
<text x="285" y="62" text-anchor="middle" font-size="11">Verilog RTL, gsclib045</text>
<text x="285" y="78" text-anchor="middle" font-size="10">subtract, dead zone, gain, register</text>
<rect x="440" y="18" width="150" height="80" rx="6" fill="#e7f5ea" stroke="#1d7a35" stroke-width="2.5"/>
<text x="515" y="46" text-anchor="middle" font-weight="bold">idac_core</text>
<text x="515" y="64" text-anchor="middle" font-size="11">gpdk045 transistors</text>
<text x="515" y="80" text-anchor="middle" font-size="10">±31 × 60 µA</text>
<rect x="440" y="160" width="150" height="56" rx="6" fill="#fff" stroke="#888"/>
<text x="515" y="184" text-anchor="middle">Loop filter</text><text x="515" y="202" text-anchor="middle" font-size="10">76.5 pF during FLL</text>
<rect x="640" y="160" width="130" height="56" rx="6" fill="#fff" stroke="#888"/>
<text x="705" y="184" text-anchor="middle">VCO</text><text x="705" y="202" text-anchor="middle" font-size="10">2.4 GHz</text>
<rect x="640" y="262" width="130" height="50" rx="6" fill="#fff" stroke="#888"/>
<text x="705" y="292" text-anchor="middle">÷32 divider</text>
<rect x="190" y="160" width="190" height="56" rx="6" fill="#fff" stroke="#888"/>
<text x="285" y="184" text-anchor="middle">Handover FSM</text><text x="285" y="202" text-anchor="middle" font-size="10">+ lock detector</text>
<rect x="10" y="160" width="120" height="56" rx="6" fill="#fff" stroke="#888"/>
<text x="70" y="184" text-anchor="middle">SSPD + CP</text><text x="70" y="202" text-anchor="middle" font-size="10">40 MHz ref</text>
<line x1="130" y1="58" x2="188" y2="58" stroke="#333" marker-end="url(#ar)"/><text x="138" y="50" font-size="10">code</text>
<line x1="380" y1="58" x2="438" y2="58" stroke="#333" marker-end="url(#ar)"/><text x="384" y="50" font-size="10">up, dn, en</text>
<line x1="515" y1="98" x2="515" y2="158" stroke="#333" marker-end="url(#ar)"/><text x="522" y="132" font-size="10">IOUT = VCTRL</text>
<line x1="590" y1="188" x2="638" y2="188" stroke="#333" marker-end="url(#ar)"/>
<line x1="705" y1="216" x2="705" y2="260" stroke="#333" marker-end="url(#ar)"/>
<polyline points="640,287 4,287 4,58 8,58" fill="none" stroke="#333" marker-end="url(#ar)"/><text x="300" y="281" font-size="10">F_DIV = 75 MHz, update clock F_DIV/4</text>
<line x1="300" y1="158" x2="300" y2="100" stroke="#1f5fbf" stroke-dasharray="5,3" marker-end="url(#ab)"/>
<text x="306" y="136" font-size="10" fill="#1f5fbf">fll_en, bias_on</text>
<line x1="250" y1="100" x2="250" y2="158" stroke="#1f5fbf" stroke-dasharray="5,3" marker-end="url(#ab)"/>
<text x="150" y="136" font-size="10" fill="#1f5fbf">status, idle</text>
<line x1="190" y1="188" x2="132" y2="188" stroke="#1f5fbf" stroke-dasharray="5,3" marker-end="url(#ab)"/>
<line x1="380" y1="200" x2="438" y2="200" stroke="#1f5fbf" stroke-dasharray="5,3" marker-end="url(#ab)"/>
<text x="384" y="226" font-size="10" fill="#1f5fbf">R1 bypass</text>
<line x1="70" y1="216" x2="70" y2="240" stroke="#333"/><polyline points="70,240 430,240 430,200 438,200" fill="none" stroke="#333"/>
</svg>
<div class="cap">Figure 1. The two blocks of this runbook (bold outlines) inside the project. Dashed blue lines are FSM controls and status.</div>
</div>

Each update the TDC measures the F<sub>DIV</sub> high time in one slot, the controller subtracts the frequency command word (FCW) and the IDAC pushes a proportional current into the loop capacitance for the next 53.33 ns. When the error is inside the dead zone the FSM turns the FLL off and hands control to the SSPLL.

## 1.1 System numbers

| Quantity | Value | Label |
|------------------------------------------|--------------------------------------|--------------------|
| Reference / output | 40 MHz / 2.4 GHz (416.67 ps) | project summary |
| IDAC unit current I<sub>U</sub> | 60 µA per LSB | [FIG] |
| Loop capacitance during FLL, C<sub>TOT</sub> = C1 + C2 | 76.5 pF | [FIG] |
| VCO gain (period domain) | −26 ps/V, ≈ +150 MHz/V | [FIG] / [DERIVED] |
| Divider N, F<sub>DIV</sub> | 32, 75 MHz | [FIG] / [DERIVED] |
| Update period (F<sub>DIV</sub>/4) | 53.33 ns = 128 VCO cycles | [DERIVED] |
| TDC resolution | 12.5 ps of the 6.667 ns F<sub>DIV</sub> high time (0.78 ps of VCO period, ≈ 4.5 MHz) | [FIG] / [DERIVED] |
| FCW at 2.4 GHz | 533 | [DERIVED] |
| Error word | 5 bits + sign, dead zone ±1 LSB | [FIG] |
| ΔV<sub>CTRL</sub> per LSB per update | 41.8 mV | [DERIVED] |
| Discrete loop gain per update K, phase margin | 1.39, 50.1° | [DERIVED] |
| Full scale | ±31 × 60 µA = ±1.86 mA, 24.3 V/µs on 76.5 pF | [DERIVED] |
| VCTRL window (IDAC compliance) | 0.25 to 0.75 V | [CHOICE] S7 |
| Fine-FLL frequency range | ±37 MHz from mid-rail; ±75 MHz edge to edge | [DERIVED] |

## 1.2 Five consequences that drive the design

**1. The IDAC holds a DC current between updates.** It changes once per 53.33 ns, so it is a slow, moderate-accuracy DAC; glitch charge is integrated on 76.5 pF.

**2. Gain accuracy matters more than linearity.** IDAC gain error multiplies K directly. The model locks every start case in under 500 ns for IDAC gain 0.85 to 1.15 (S3) when there is no extra latency; the gain-select input (×0.75, ×0.5, ×1.25) is the safety margin if silicon or latency is worse.

**3. Only one register between TDC code and IDAC, and the code must be ready before the update edge.** Worst lock time over the six start points, from `fll_model.py` [DERIVED]:

| gain_sel | IDAC gain | 0 ns extra | 3.33 ns | 6.67 ns | 10 ns | 13.33 ns | 20 ns |
|---|---|---|---|---|---|---|---|
| ×1.00 | 0.85 | 215 | 215 | 376 | 482 | 482 | 642 |
| ×1.00 | 1.00 | 425 | 322 | 322 | 425 | 589 | 958 |
| ×1.00 | 1.15 | 321 | 428 | 639 | 639 | 905 | no lock |
| ×0.75 | 1.00 | 215 | 322 | 376 | 481 | 481 | 642 |
| ×0.50 | 0.85 | 217 | 217 | 323 | 371 | 370 | 377 |
| ×0.50 | 1.00 | 163 | 163 | 270 | 270 | 317 | 323 |
| ×0.50 | 1.15 | 163 | 269 | 269 | 318 | 429 | 477 |

"Extra" is delay after the update edge before the current changes. A second register stage (53 ns) is far off this table and does not lock. Hence the timing contract in Section 3.3.

**4. The fine FLL covers only the VCTRL window.** 150 MHz/V × ±0.25 V = ±37 MHz around mid-rail. The coarse band must leave the VCO within about ±25 MHz of target with VCTRL at mid-rail; a relock that starts at one window edge may need up to 75 MHz. A target outside the window is detected by the stuck flag (consequence 5).

**5. A loop that cannot converge must be detected.** In every good lock the model never issues more than **4** same-polarity updates in a row; with wrong polarity or an unreachable target it issues **18 to 19**. The controller flags `st_stuck` at **8**.

**Sign convention [DERIVED].** error = code − FCW. Positive error = period too long = VCO slow = VCTRL must rise. **Positive → `up` (PMOS array sources). Negative → `dn` (NMOS array sinks).** `pol_inv = 1` swaps them without changing the RTL.

# 2. Handover sequence (who does what, in which order)

| FSM state (project summary) | fll_en_a | bias_on_a | SSPD + CP | R1 bypass | VCTRL preset | Controller does | IDAC current |
|---------------|--------|---------|---------|----------|---------|------------------------|----------------|
| Init (reset, TDC calibration) | 0 | 0 | off | closed | on (0.5 V) | Reset; config follows inputs | 0, bias off |
| Coarse band search | 0 | 0 or 1 | off | closed | on | Status only (monitor) | 0 |
| Fine FLL | **1** | 1 | off | closed | **off** | Bias settle, skip, then 1 update per 53.33 ns | ±31 × 60 µA |
| Lock detect | 1 | 1 | off | closed | off | `st_dz` for M consecutive valid updates | 0 inside dead zone |
| Handover | **0** | 1 (recommended) | off → on | closed → **open** | off | Outputs zero within 3 clk; `idle` = 1 | 0 |
| Track (SSPLL) | 0 | 1 | on | open | off | Monitor: `st_err`, `st_dz`; bias kept warm | 0 |
| Relock | 1 | 1 | **on → off** | **open → closed** | off | Skip 1 update, then correct | ±31 × 60 µA |

**Handover order (FSM requirement F4):** (1) lock detected; (2) `fll_en_a` low; (3) wait for synchronised `idle` = 1; (4) only then open the R1 bypass and enable the SSPD and charge pump. Opening R1 while the IDAC drives would put I·R1 straight onto VCTRL.

**Relock order (F5):** (1) disable SSPD and CP; (2) close the R1 bypass; (3) wait at least one update; (4) `fll_en_a` high. With the bias kept on, the first correction comes 3 to 4 updates later [VERIFIED]; from cold it takes 34 to 36 updates because of the bias settle.

# 3. Interface contract

## 3.1 `idac_ctrl` ports

| Port | Dir | Width | Connects to | Domain | Reset | Meaning |
|---------------|-----|-------|------------|---------|------|----------------------------------------------|
| `clk` | in | 1 | divider | — | — | Mode A: F<sub>DIV</sub>/4. Mode B: F<sub>DIV</sub> |
| `rst_n` | in | 1 | FSM / POR | async | — | Active low. Asserts asynchronously (works with `clk` stopped), releases after 2 `clk` edges |
| `upd` | in | 1 | divider | clk | — | Update strobe. Mode A: tie 1. Mode B: 1 on the update edge only |
| `code` | in | 10 | SRO readout | clk | — | Unsigned TDC code, larger = longer period. Sampled when `upd` = 1 |
| `code_vld` | in | 1 | SRO readout | clk | — | 0 = do not use this code (overflow, calibration, first sample) |
| `fcw` | in | 10 | calibration RTL | quasi-static | — | Frequency command word (533 nominal) |
| `gain_sel` | in | 2 | config | quasi-static | — | 0 ×1.00, 1 ×0.75, 2 ×0.50, 3 ×1.25 |
| `dz_lsb` | in | 2 | config | quasi-static | — | Dead-zone half width 0 to 3 LSB (1 nominal) |
| `pol_inv` | in | 1 | config | quasi-static | — | 1 swaps source and sink |
| `fll_en_a` | in | 1 | FSM | async | — | Run the FLL path |
| `bias_on_a` | in | 1 | FSM | async | — | Keep the IDAC bias on while the FLL is off |
| `force_en_a` | in | 1 | test | async | — | Drive `force_neg`/`force_mag` directly (characterisation) |
| `force_neg`, `force_mag` | in | 1, 5 | test | async bus | — | Forced sign/magnitude; accepted when stable for 2 samples |
| `up` | out | 5 | `idac_core` | clk, flop | 0 | Source branch enables, bit k = weight 2<sup>k</sup> |
| `dn` | out | 5 | `idac_core` | clk, flop | 0 | Sink branch enables |
| `idac_en` | out | 1 | `idac_core` `en` | clk, flop | 0 | Analog bias enable |
| `bias_rdy` | out | 1 | FSM | clk | 0 | Bias has had `BIAS_SETTLE` updates |
| `active` | out | 1 | FSM | clk | 0 | FLL path armed; drives from the next update edge |
| `idle` | out | 1 | FSM | clk | 1 | `up` = `dn` = 0 (registered) |
| `st_upd` | out | 1 | FSM | clk | 0 | One-clk pulse after each update edge: status refreshed |
| `st_vld` | out | 1 | FSM | clk | 0 | `code_vld` of the last update |
| `st_err` | out | 11 signed | FSM | clk | 0 | `code − fcw` of the last valid update |
| `st_dz`, `st_clip` | out | 1, 1 | FSM | clk | 0 | Last valid update inside dead zone / clipped at 31 |
| `st_stuck` | out | 1 | FSM | clk | 0 | `STUCK_N` same-polarity non-zero updates in a row |

Parameters: `CODE_W` = 10, `BIAS_SETTLE` = 32 updates, `SKIP_N` = 1, `STUCK_N` = 8 [CHOICE].

## 3.2 `idac_core` pins

`up<4:0>`, `dn<4:0>`, `en` (digital in, active high, 1.0 V logic, weak pull-down inside); `iref` (15 µA sunk into the cell from VDD); `iout` (to VCTRL); `vdd`, `vss` (analog 1.0 V supply). Bit k switches 2<sup>k</sup> unit cells.

## 3.3 Timing contract

<div class="fig">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 200" width="720" font-family="DejaVu Sans, Arial, sans-serif" font-size="11">
<defs><marker id="at" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#333"/></marker></defs>
<text x="8" y="40">F_DIV</text>
<polyline points="70,48 70,28 140,28 140,48 210,48 210,28 280,28 280,48 350,48 350,28 420,28 420,48 490,48 490,28 560,28 560,48 630,48 630,28 700,28 700,48 740,48" fill="none" stroke="#333"/>
<text x="100" y="20">slot 0</text><text x="240" y="20">slot 1</text><text x="380" y="20">slot 2</text><text x="520" y="20">slot 3</text>
<rect x="490" y="56" width="70" height="18" fill="#fde9c8" stroke="#c77700"/><text x="494" y="69" font-size="10">measured</text>
<text x="8" y="100">code</text>
<polyline points="70,92 560,92" stroke="#999" fill="none"/><rect x="560" y="84" width="180" height="16" fill="#e3edfb" stroke="#1f5fbf"/>
<text x="572" y="96" font-size="10">new code valid (≥ setup)</text>
<text x="8" y="140">clk A</text>
<polyline points="70,148 70,128 350,128 350,148 630,148 630,128 740,128" fill="none" stroke="#333"/>
<text x="8" y="178">up/dn</text>
<rect x="70" y="166" width="560" height="16" fill="#f1f1f1" stroke="#999"/><text x="250" y="178" font-size="10">previous IDAC code (DC current)</text>
<rect x="630" y="166" width="110" height="16" fill="#e7f5ea" stroke="#1d7a35"/><text x="640" y="178" font-size="10">new code</text>
<line x1="630" y1="20" x2="630" y2="190" stroke="#c00" stroke-dasharray="4,3"/><text x="636" y="118" fill="#c00" font-size="10">update edge</text>
<line x1="560" y1="110" x2="628" y2="110" stroke="#333" marker-end="url(#at)"/><text x="565" y="122" font-size="10">6.67 ns</text>
</svg>
<div class="cap">Figure 2. One update period (53.33 ns). The TDC measures the slot-3 F<sub>DIV</sub> high phase; its code must be valid before the next update edge, where the controller's single register loads the new IDAC code.</div>
</div>

- **T1. Code ready before the edge.** `code` and `code_vld` are stable from at least the setup time before the update edge to the hold time after it. In clocking A the budget is the 6.67 ns from the end of the slot-3 window to the edge, minus the readout's own delay. **The SRO must therefore be sampled at the end of the slot-3 window (the F<sub>DIV</sub> falling edge in slot 3), not on the update edge itself.** Sampling on the update edge adds one full update of delay, which does not lock.
- **T2. Latency.** If the readout cannot finish in 6.67 ns, use clocking B and load the code on the first F<sub>DIV</sub> edge after it is ready, and select ×0.50 gain: worst lock 429 ns at +13.33 ns extra delay and 1.15 IDAC gain (table in 1.2).
- **T3. Same clock domain.** `code`, `code_vld` and `upd` are generated from the same divider as `clk`.
- **T4. Clock range.** `clk` follows the VCO. The controller is constrained at 150 MHz (F<sub>DIV</sub> up to 150 MHz, VCO up to 4.8 GHz) so it never limits acquisition.

## 3.4 Power, reset and clocks

- **Supplies.** IDAC analog on AVDD/AVSS; controller on DVDD/DVSS; both 1.0 V ± 10 %. No level shifter: the IDAC's first driver stage on AVDD sees only gates (S17).
- **Power-up in any order.** With DVDD off, `en`, `up`, `dn` float; weak pull-downs inside `idac_core` keep every branch and the bias off (S16).
- **Reset.** `rst_n` clears `up`, `dn`, `idac_en` immediately, with or without a clock [VERIFIED S1b].
- **Clock loss.** `clk` comes from the VCO. If the VCO stops while the IDAC is driving, the outputs hold and the IDAC keeps pushing VCTRL [VERIFIED S1b]. **Only `rst_n` can clear it**, so the FSM needs a clock-loss watchdog on the 40 MHz reference (F2).

## 3.5 Requirements on the neighbouring blocks

| ID | Block | Requirement |
|------|-------------|---------------------------------------------------------------------------------|
| F1 | FSM | Raise `fll_en_a` only after `rst_n` is released and at least 8 F<sub>DIV</sub> edges have been seen on the reference clock (no runt clocks) |
| F2 | FSM | Clock-loss watchdog: no F<sub>DIV</sub> edge for 2 update periods (≈ 107 ns) while `fll_en_a`, `bias_on_a` or `force_en_a` is high → assert `rst_n` and preset VCTRL to 0.5 V |
| F3 | FSM | Lock = `st_dz` on M consecutive valid updates (M = 4 recommended). Unlock in Track = `|st_err|` > 4 for 2 consecutive valid updates, or `st_stuck` |
| F4 | FSM | Handover order of Section 2; never move the loop-filter switches while `idle` = 0 |
| F5 | FSM | Relock order of Section 2 |
| F6 | FSM / coarse band | `fll_en_a` low during the capacitor-bank search, VCTRL preset to 0.5 V; residual error after the search ≤ ±25 MHz |
| F7 | FSM | `st_stuck` → back to coarse band; if it repeats straight after a coarse search, flag a polarity fault (set `pol_inv` only after a deliberate characterisation) |
| F8 | FSM | If the FSM runs on the 40 MHz reference: carry `st_upd` across with a pulse synchroniser, and read the multi-bit `st_err` only after the synchronised pulse (it changes only on update edges). `idle`, `bias_rdy`, `active`, `st_stuck` through 2-flop synchronisers |
| F9 | FSM / calibration | Change `fcw`, `gain_sel`, `dz_lsb`, `pol_inv` only while `fll_en_a` is low, and at least 3 `clk` before raising it |
| F10 | FSM | Acquisition timeout: no lock 4 µs after `fll_en_a` → back to coarse band |
| T1–T4 | SRO readout | Section 3.3 |
| T5 | SRO readout | `code_vld` = 0 on counter overflow, during SRO calibration and for the first sample after reset |
| V1 | VCO | Monotonic over VCTRL 0 to 1 V and never stops oscillating in that range (otherwise F2 is the only recovery) |
| L1 | Loop filter | R1 bypass closed during FLL (C<sub>TOT</sub> = 76.5 pF); VCTRL preset switch open before `fll_en_a` rises |

# 4. Analog IDAC specification (`idac_core`)

| ID | Parameter | Target | Label | Verified by |
|-----|------------------------------|-----------------------------------|---------------|---------------|
| S1 | Resolution | 5-bit magnitude + sign, codes −31…+31 | [FIG] | TB1, M1 |
| S2 | LSB current, TT, 27 °C, V<sub>OUT</sub> = 0.5 V | 60 µA ± 5 % | [FIG] / [CHOICE] | TB1 |
| S3 | LSB over PVT, ideal IREF | 60 µA ± 15 % | [DERIVED] from K budget | TB5 |
| S4 | Source vs sink at the same code | within 5 % typ, 10 % at 3σ | [CHOICE] | TB1, TB6 |
| S5 | DNL | within ±0.5 LSB at 3σ, monotonic | [CHOICE] | TB1, TB6 |
| S6 | INL (best-fit line per polarity) | within ±0.5 LSB at 3σ | [CHOICE] | TB1, TB6 |
| S7 | Compliance | 0.25 to 0.75 V with current within 10 % of mid-rail value | [CHOICE] | TB2 |
| S8 | Settling after a code change | within 10 % in under 2 ns | [CHOICE] | TB3 |
| S9 | Code-change glitch on 76.5 pF, incl. +31 → −31 with up to 100 ps skew between `up` and `dn` edges | VCTRL error < 4 mV | [CHOICE] | TB3, M3 |
| S10 | Turn-off kick (all codes to 0, then `en` low) | \|ΔV<sub>CTRL</sub>\| < 1 mV | [CHOICE] | TB4, M4 |
| S11 | Off-state leakage into VCTRL | < 5 nA at TT 27 °C; report all corners | [CHOICE] | TB4, TB5 |
| S12 | Bias-line disturbance on a full-scale step | VCASN, VCASP move < 30 mV | [CHOICE] | TB3 |
| S13 | Supply current | enabled, code 0: < 150 µA; `en` low: < 1 µA at TT 27 °C | [CHOICE] | TB8 |
| S14 | Closed-loop lock with this IDAC | in dead zone, and staying there, < 500 ns for every start in Section 9 Phase 9 | [DERIVED] | L1–L4 |
| S15 | Supply | 1.0 V, 0.9 to 1.1 V | [CHOICE] D1 | all |
| S16 | Floating-input safety: `en`, `up`, `dn` floating (DVDD off) | \|I<sub>OUT</sub>\| < 5 nA; supply current < 1 µA | [CHOICE] | TB9, M5 |
| S17 | Input levels: DVDD and AVDD each anywhere 0.9 to 1.1 V | correct logic, < 1 µA static current per input | [CHOICE] | TB10 |
| S18 | Sign-correct for V<sub>OUT</sub> anywhere 0 to 1 V | source never sinks, sink never sources (beyond S11 leakage) | [CHOICE] | TB11 |
| S19 | Bias start-up, `en` rising to I<sub>LSB</sub> within 1 % | < 1 µs (controller waits 32 updates ≥ 1.2 µs even with the VCO at 3.4 GHz) | [CHOICE] | TB12 |
| S20 | Input capacitance per digital pin | report the number; it sets `set_load` in the SDC | [CHOICE] | TB10 |

# 5. Controller specification (`idac_ctrl`)

| ID | Requirement | Status |
|------|------------------------------------------------------------------|----------------------------|
| C1 | Error path bit-exact with `ctrl_ref()` in `fll_model.py`: subtract, dead zone on \|err\|, gain on the magnitude, clip at 31, polarity | [VERIFIED] 54,064 vectors |
| C2 | One register stage: the code present at an update edge sets `up`/`dn` at that edge | [VERIFIED] M7, closed loop |
| C3 | `up`, `dn`, `idac_en` driven directly by flip-flops (buffers/inverters allowed after synthesis) | [VERIFIED] Yosys; Genus in Phase 7 |
| G1 | `up` and `dn` never both non-zero | [VERIFIED] M1, SVA |
| G2 | Outputs change to a non-zero value only on an update edge (or in force mode) | [VERIFIED] M2, SVA |
| G3 | Zero while in reset, inactive, with an invalid code, in the dead zone, and within 3 `clk` of `fll_en_a` falling | [VERIFIED] S4, S5, M9 |
| G4 | Asynchronous reset clears the outputs with the clock stopped | [VERIFIED] S1b |
| G5 | Non-zero output only with `idac_en` = 1 and `bias_rdy` = 1 | [VERIFIED] M3, SVA |
| G6 | `idac_en` falls only after the outputs have been zero for one clk; `bias_rdy` after exactly `BIAS_SETTLE` updates | [VERIFIED] M4, M12, SVA |
| G7 | Configuration frozen while the synchronised `fll_en` is high | [VERIFIED] S6, SVA |
| G8 | First `SKIP_N` updates after (re)activation drive zero | [VERIFIED] S2, S7 |
| G9 | Force mode has priority, needs `bias_rdy`, takes a bus value only when stable for two samples, and never leaves its value behind | [VERIFIED] S8, S8b, M11 |
| C4 | Status outputs as in 3.1; `st_stuck` at 8 same-polarity updates | [VERIFIED] S9, closed loop |
| C5 | Synthesizable Verilog-2001, no latches, lint clean | [VERIFIED] Yosys, Verilator |
| C6 | Timing met at 150 MHz in gsclib045, slow corner | Phase 7 |
| C7 | Xcelium: all four builds pass, all assertions pass, code coverage ≥ 95 % statement and branch on `idac_ctrl` | Phase 6 |
| C8 | Gate-level simulation with SDF (min and max) passes all four builds | Phase 7 |

# 6. Architecture

## 6.1 Analog IDAC [CHOICE]

<div class="fig">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 330" width="700" font-family="DejaVu Sans, Arial, sans-serif" font-size="12">
<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#333"/></marker></defs>
<rect x="10" y="120" width="130" height="90" fill="#e3edfb" stroke="#1f5fbf" stroke-width="2"/>
<text x="75" y="148" text-anchor="middle" font-weight="bold">idac_ctrl</text>
<text x="75" y="166" text-anchor="middle">Verilog RTL</text>
<text x="75" y="182" text-anchor="middle">output flops</text>
<text x="75" y="198" text-anchor="middle" font-size="10">(DVDD)</text>
<rect x="210" y="30" width="150" height="70" fill="#fdf1e3" stroke="#333"/>
<text x="285" y="58" text-anchor="middle" font-weight="bold">P switch drivers</text>
<text x="285" y="76" text-anchor="middle">rails VDD / VCASP</text>
<rect x="210" y="230" width="150" height="70" fill="#fdf1e3" stroke="#333"/>
<text x="285" y="258" text-anchor="middle" font-weight="bold">N switch drivers</text>
<text x="285" y="276" text-anchor="middle">rails VCASN / VSS</text>
<rect x="430" y="30" width="170" height="70" fill="#e9f6ec" stroke="#333"/>
<text x="515" y="56" text-anchor="middle" font-weight="bold">PMOS source array</text>
<text x="515" y="74" text-anchor="middle">weights 1, 2, 4, 8, 16</text>
<text x="515" y="90" text-anchor="middle">unit = 60 µA</text>
<rect x="430" y="230" width="170" height="70" fill="#e9f6ec" stroke="#333"/>
<text x="515" y="256" text-anchor="middle" font-weight="bold">NMOS sink array</text>
<text x="515" y="274" text-anchor="middle">weights 1, 2, 4, 8, 16</text>
<text x="515" y="290" text-anchor="middle">unit = 60 µA</text>
<rect x="210" y="130" width="150" height="70" fill="#f3ecfa" stroke="#333"/>
<text x="285" y="156" text-anchor="middle" font-weight="bold">idac_bias</text>
<text x="285" y="174" text-anchor="middle">IREF 15 µA, en</text>
<text x="285" y="190" text-anchor="middle">VBN VCASN VBP VCASP</text>
<line x1="140" y1="140" x2="175" y2="140" stroke="#333"/><line x1="175" y1="140" x2="175" y2="65" stroke="#333"/><line x1="175" y1="65" x2="208" y2="65" stroke="#333" marker-end="url(#a)"/>
<text x="150" y="58">up[4:0]</text>
<line x1="140" y1="190" x2="175" y2="190" stroke="#333"/><line x1="175" y1="190" x2="175" y2="265" stroke="#333"/><line x1="175" y1="265" x2="208" y2="265" stroke="#333" marker-end="url(#a)"/>
<text x="150" y="284">dn[4:0]</text>
<line x1="140" y1="165" x2="208" y2="165" stroke="#333" marker-end="url(#a)"/><text x="150" y="160" font-size="10">idac_en</text>
<line x1="360" y1="65" x2="428" y2="65" stroke="#333" marker-end="url(#a)"/>
<line x1="360" y1="265" x2="428" y2="265" stroke="#333" marker-end="url(#a)"/>
<line x1="360" y1="150" x2="395" y2="150" stroke="#333"/><line x1="395" y1="150" x2="395" y2="85" stroke="#333"/><line x1="395" y1="85" x2="428" y2="85" stroke="#333" marker-end="url(#a)"/>
<line x1="360" y1="180" x2="395" y2="180" stroke="#333"/><line x1="395" y1="180" x2="395" y2="245" stroke="#333"/><line x1="395" y1="245" x2="428" y2="245" stroke="#333" marker-end="url(#a)"/>
<line x1="515" y1="100" x2="515" y2="230" stroke="#333"/>
<line x1="515" y1="165" x2="668" y2="165" stroke="#333" marker-end="url(#a)"/>
<circle cx="515" cy="165" r="3" fill="#333"/>
<text x="610" y="157">IOUT</text>
<text x="610" y="183">to VCTRL</text>
<line x1="690" y1="165" x2="690" y2="200" stroke="#333"/><line x1="676" y1="200" x2="704" y2="200" stroke="#333"/><line x1="676" y1="207" x2="704" y2="207" stroke="#333"/><line x1="690" y1="207" x2="690" y2="230" stroke="#333"/><line x1="670" y1="165" x2="690" y2="165" stroke="#333"/>
<text x="670" y="248">76.5 pF</text>
</svg>
<div class="cap">Figure 3. Everything right of <code>idac_ctrl</code> is the analog macro <code>idac_core</code> in gpdk045 (AVDD). Weak pull-downs on <code>up</code>, <code>dn</code> and <code>en</code> sit at the core's inputs.</div>
</div>

<div class="fig">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300" width="700" font-family="DejaVu Sans, Arial, sans-serif" font-size="12">
<line x1="60" y1="25" x2="700" y2="25" stroke="#333"/><text x="20" y="29">VDD</text>
<line x1="60" y1="280" x2="700" y2="280" stroke="#333"/><text x="20" y="284">VSS</text>
<rect x="290" y="40" width="180" height="42" fill="#e9f6ec" stroke="#333"/>
<text x="380" y="58" text-anchor="middle" font-weight="bold">MP_cs: PMOS mirror</text><text x="380" y="74" text-anchor="middle">gate = VBP, long L</text>
<rect x="290" y="96" width="180" height="42" fill="#e9f6ec" stroke="#333"/>
<text x="380" y="114" text-anchor="middle" font-weight="bold">MP_sw: PMOS cascode</text><text x="380" y="130" text-anchor="middle">gate = gp[k]</text>
<rect x="290" y="168" width="180" height="42" fill="#e9f6ec" stroke="#333"/>
<text x="380" y="186" text-anchor="middle" font-weight="bold">MN_sw: NMOS cascode</text><text x="380" y="202" text-anchor="middle">gate = gn[k]</text>
<rect x="290" y="224" width="180" height="42" fill="#e9f6ec" stroke="#333"/>
<text x="380" y="242" text-anchor="middle" font-weight="bold">MN_cs: NMOS mirror</text><text x="380" y="258" text-anchor="middle">gate = VBN, long L</text>
<line x1="380" y1="25" x2="380" y2="40" stroke="#333"/><line x1="380" y1="82" x2="380" y2="96" stroke="#333"/>
<line x1="380" y1="138" x2="380" y2="168" stroke="#333"/><line x1="380" y1="210" x2="380" y2="224" stroke="#333"/><line x1="380" y1="266" x2="380" y2="280" stroke="#333"/>
<line x1="380" y1="153" x2="560" y2="153" stroke="#333"/><circle cx="380" cy="153" r="3" fill="#333"/><text x="570" y="157" font-weight="bold">IOUT</text>
<rect x="70" y="92" width="150" height="50" fill="#fdf1e3" stroke="#333"/>
<text x="145" y="112" text-anchor="middle">driver, last stage</text><text x="145" y="130" text-anchor="middle">rails VDD / VCASP</text>
<line x1="220" y1="117" x2="290" y2="117" stroke="#333"/><text x="228" y="110">gp[k]</text><text x="72" y="84">from up[k] (active high)</text>
<rect x="70" y="164" width="150" height="50" fill="#fdf1e3" stroke="#333"/>
<text x="145" y="184" text-anchor="middle">driver, last stage</text><text x="145" y="202" text-anchor="middle">rails VCASN / VSS</text>
<line x1="220" y1="189" x2="290" y2="189" stroke="#333"/><text x="228" y="182">gn[k]</text><text x="72" y="232">from dn[k] (active high)</text>
<text x="490" y="112">on: gp = VCASP</text><text x="490" y="128">off: gp = VDD</text>
<text x="490" y="184">on: gn = VCASN</text><text x="490" y="200">off: gn = VSS</text>
</svg>
<div class="cap">Figure 4. One P and one N unit with the last driver stage. Branch k uses 2<sup>k</sup> units sharing one driver. The driver's first stage (full-rail inverter on AVDD) sets the polarity so that both <code>up</code> and <code>dn</code> are active high.</div>
</div>

**Decisions and why.**

- **Binary-weighted arrays of identical unit cells**, 31 units per side. With about 2.5 % unit mismatch the worst DNL (15 → 16) is about 0.14 LSB (1σ); no thermometer decoder needed, so the controller drives the bits directly.
- **Unit cell = long-channel mirror + cascode used as the switch.** Two stacked devices fit in 1.0 V; the mirror stays biased, so turn-on is fast.
- **Driver last stage between the cascode bias and the rail** (VCASN/VSS for N, VDD/VCASP for P): its output is exactly "bias" or "off", no analog multiplexer.
- **One external reference, 15 µA into `iref`.** Each 60 µA unit is 4 fingers of 15 µA; ratios set by finger count only.
- **Bias cell = two self-biased wide-swing branches** (resistor ≈ 0.2 V ÷ 15 µA ≈ 13 kΩ to start); no start-up loop.
- **Decoupling ≥ 20 pF on VCASN and VCASP** keeps a full-scale step's dip near 20 mV (S12).
- **`en` low:** IREF path open, VBN to VSS, VBP to VDD, all cascode gates at their off rail.
- **New in Rev 2: weak pull-downs** (one long-channel NMOS per input, ≈ 50 nA when the input is high) on `en`, `up<4:0>`, `dn<4:0>` (S16).

**Cell list.**

| Cell | Type | Pins |
|----------------|----------------------------------|--------------------------------------------------|
| `idac_unit_n` | schematic | `iout vbn gn vss` |
| `idac_unit_p` | schematic | `iout vbp gp vdd` |
| `idac_drv_n` | schematic | `in out vcasn vss vdd` (stage 1 full-rail, stage 2 on VCASN/VSS) |
| `idac_drv_p` | schematic | `in out vdd vcasp vss` |
| `idac_pd` | schematic | `in vss` weak pull-down |
| `idac_bias` | schematic | `iref en vbn vcasn vbp vcasp vdd vss` |
| `idac_core` | schematic | `up<4:0> dn<4:0> en iref iout vdd vss` |
| `idac_ctrl` | functional (Verilog), later synthesized netlist | Section 3.1 |
| `idac_top` | schematic + config view | `idac_ctrl` + `idac_core` for AMS in ADE |

**Starting sizes** (hand estimates from about 300 µA/V² NMOS and 120 µA/V² PMOS; Phase 2 replaces them with data):

| Device | W per finger | L | Fingers per 60 µA unit | Target |
|---|---|---|---|---|
| NMOS mirror | 3 µm | 0.5 µm | 4 | V<sub>dsat</sub> 0.12 to 0.15 V at 15 µA/finger |
| NMOS cascode | 2 µm | 0.15 µm | 4 | V<sub>dsat</sub> ≤ 0.10 V |
| PMOS mirror | 7.5 µm | 0.5 µm | 4 | V<sub>dsat</sub> 0.12 to 0.15 V |
| PMOS cascode | 5 µm | 0.15 µm | 4 | V<sub>dsat</sub> ≤ 0.10 V |
| Driver inverters | N 0.24 µm, P 0.48 µm | 0.045 µm | 1 (×4 for the 8 and 16 branches) | edge < 100 ps |
| Input pull-down | 0.12 µm | 4 µm | 1 | ≈ 50 nA at 1 V |

## 6.2 Controller RTL

<div class="fig">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 290" width="720" font-family="DejaVu Sans, Arial, sans-serif" font-size="11">
<defs><marker id="ac" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#333"/></marker></defs>
<rect x="5" y="5" width="770" height="280" rx="8" fill="none" stroke="#1f5fbf" stroke-dasharray="6,3"/>
<text x="14" y="22" fill="#1f5fbf" font-weight="bold">idac_ctrl.v</text>
<rect x="20" y="40" width="130" height="58" fill="#f4f6f8" stroke="#333"/><text x="85" y="62" text-anchor="middle">rst_n synchroniser</text><text x="85" y="78" text-anchor="middle" font-size="10">async assert,</text><text x="85" y="91" text-anchor="middle" font-size="10">2-edge release</text>
<rect x="20" y="112" width="130" height="58" fill="#f4f6f8" stroke="#333"/><text x="85" y="134" text-anchor="middle">2-flop syncs</text><text x="85" y="150" text-anchor="middle" font-size="10">fll_en, bias_on, force</text>
<rect x="20" y="184" width="130" height="58" fill="#f4f6f8" stroke="#333"/><text x="85" y="206" text-anchor="middle">config shadows</text><text x="85" y="222" text-anchor="middle" font-size="10">frozen while fll_en</text>
<rect x="200" y="184" width="170" height="80" fill="#fdf1e3" stroke="#333"/><text x="285" y="204" text-anchor="middle" font-weight="bold">idac_err_dec</text><text x="285" y="220" text-anchor="middle" font-size="10">code − fcw, |err| ≤ dz,</text><text x="285" y="234" text-anchor="middle" font-size="10">gain on |err|, clip 31,</text><text x="285" y="248" text-anchor="middle" font-size="10">polarity (combinational)</text>
<rect x="200" y="40" width="170" height="58" fill="#f3ecfa" stroke="#333"/><text x="285" y="62" text-anchor="middle">bias sequencer</text><text x="285" y="78" text-anchor="middle" font-size="10">idac_en, settle counter,</text><text x="285" y="91" text-anchor="middle" font-size="10">bias_rdy</text>
<rect x="200" y="112" width="170" height="58" fill="#f3ecfa" stroke="#333"/><text x="285" y="134" text-anchor="middle">activation</text><text x="285" y="150" text-anchor="middle" font-size="10">run request, skip counter,</text><text x="285" y="163" text-anchor="middle" font-size="10">force priority</text>
<rect x="430" y="90" width="150" height="120" fill="#e7f5ea" stroke="#1d7a35" stroke-width="2"/><text x="505" y="118" text-anchor="middle" font-weight="bold">output register</text><text x="505" y="136" text-anchor="middle" font-size="10">up[4:0], dn[4:0], idac_en</text><text x="505" y="152" text-anchor="middle" font-size="10">the ONLY pipeline stage</text><text x="505" y="168" text-anchor="middle" font-size="10">loads on upd edges,</text><text x="505" y="182" text-anchor="middle" font-size="10">clears on any edge</text>
<rect x="430" y="226" width="150" height="46" fill="#f4f6f8" stroke="#333"/><text x="505" y="246" text-anchor="middle">status + stuck</text><text x="505" y="262" text-anchor="middle" font-size="10">st_*, idle, active</text>
<line x1="150" y1="213" x2="198" y2="213" stroke="#333" marker-end="url(#ac)"/>
<line x1="150" y1="141" x2="198" y2="141" stroke="#333" marker-end="url(#ac)"/>
<line x1="150" y1="69" x2="198" y2="69" stroke="#333" marker-end="url(#ac)"/>
<line x1="370" y1="224" x2="428" y2="170" stroke="#333" marker-end="url(#ac)"/>
<line x1="370" y1="141" x2="428" y2="141" stroke="#333" marker-end="url(#ac)"/>
<line x1="370" y1="69" x2="428" y2="110" stroke="#333" marker-end="url(#ac)"/>
<line x1="370" y1="248" x2="428" y2="248" stroke="#333" marker-end="url(#ac)"/>
<line x1="580" y1="150" x2="650" y2="150" stroke="#333" marker-end="url(#ac)"/><text x="655" y="146">to idac_core</text><text x="655" y="160" font-size="10">(flop outputs)</text>
<line x1="580" y1="249" x2="650" y2="249" stroke="#333" marker-end="url(#ac)"/><text x="655" y="253">to FSM</text>
<text x="200" y="182" font-size="10">code, code_vld</text>
</svg>
<div class="cap">Figure 5. Structure of the controller. One register stage between the TDC code and the IDAC; everything else is control.</div>
</div>

Output rule, evaluated on every `clk` edge, in priority order: force active → forced value; FLL path not armed → 0; update edge → decoded code (0 if `code_vld` = 0); between updates → hold (0 if nothing valid has been loaded yet).

# 7. Edge-case register

Every row names the situation, the danger, how it is handled and where it is checked. "RTL" checks are already passing; the others are Cadence work in Section 9.

| # | Situation | Danger | Handling | Checked by |
|----|---------------------|--------------------|------------------------------------|-------------------|
| E1 | AVDD up, DVDD off at power-up | Floating `up`/`dn`/`en` turn branches on | Pull-downs in `idac_core`; `en` low kills the bias | TB9, M5 (S16) |
| E2 | DVDD up, AVDD off | Back-powering AVDD through the inputs | Inputs drive gates only; no path | TB10 |
| E3 | DVDD and AVDD at opposite ends of ±10 % | Wrong logic level, static current | Driver stage 1 threshold ≈ AVDD/2 | TB10 (S17) |
| E4 | Reset while the clock is stopped | Outputs stay on | Asynchronous reset assertion | RTL S1b, M6 |
| E5 | Reset released before F<sub>DIV</sub> runs | Undefined state | Release needs 2 `clk` edges; stays in reset without a clock | RTL S1 |
| E6 | Runt clocks from the divider at start-up | Bad updates | F1: FSM enables only after 8 good F<sub>DIV</sub> edges | FSM |
| E7 | VCO stops while the IDAC drives (clock loss) | IDAC pushes VCTRL to the rail forever | F2 watchdog asserts `rst_n`; V1 VCO never stops in 0–1 V | RTL S1b, M6, FSM |
| E8 | `code_vld` = 0 (overflow, SRO calibration, first sample) | Garbage correction | Zero for that update; status marks invalid | RTL S4 |
| E9 | Code at 0 or 1023, FCW at 0 or 1023 | Arithmetic overflow | 11-bit signed subtract; clip at 31 with flag | RTL S14, vectors |
| E10 | Error inside dead zone | Hunting around lock | Zero output, `st_dz` | RTL S3, S9 |
| E11 | Error exactly at ±dz, ±dz+1, ±31, ±32 | Off-by-one | Boundaries in the golden vectors | vectors, fault injection |
| E12 | Gain select on negative errors | Asymmetric rounding (arithmetic shift rounds toward −∞) | Gain applied to the magnitude, then the sign | vectors |
| E13 | +31 → −31 in one update | Shoot-through, VCTRL glitch | Registered outputs, skew ≤ 100 ps; G1 never both | TB3, M3 (S9), SVA |
| E14 | Code change at 15 → 16 (all bits toggle) | Glitch from bit skew | Registered outputs; matched driver delays | TB3 (S9) |
| E15 | Wrong loop polarity (VCO sign, wiring) | Positive feedback, VCTRL to the rail | `st_stuck` after 8 updates (good locks ≤ 4); F7 | model, RTL loop, L5 |
| E16 | Lock point outside the VCTRL window (bad coarse band) | Never locks | `st_stuck`; F7 back to coarse band | model, RTL loop, L6 |
| E17 | Target more than ±37 MHz from mid-rail | Beyond fine range | F6: coarse residual ≤ ±25 MHz | model |
| E18 | VCTRL outside compliance | Current collapses | Sign must stay correct (S18); stuck flag if it never recovers | TB11 |
| E19 | IDAC gain ±15 % from PVT | Slow lock, limit cycle | K budget; `gain_sel` trims | model, L3 |
| E20 | TDC code later than the update edge | Extra update of latency, no lock | T1/T2 contract; clocking B with ×0.5 | model table |
| E21 | FLL enabled with the bias cold | Wrong current during bias start-up | 32 updates of settle before any current | RTL S2, M12, TB12 |
| E22 | Fast relock with the bias kept on | Needless delay | `bias_on_a` keeps `bias_rdy`; 3–4 updates | RTL S7 |
| E23 | Disable while current flows (abort) | Current left on | Zero within 3 `clk` of `fll_en_a` falling, any phase | RTL S5, M9 |
| E24 | `idac_en` dropped while outputs on | Bias collapses under load, kick | `idac_en` falls one `clk` after outputs are zero | RTL M4, SVA |
| E25 | Handover with R1 switched too early | I·R1 step on VCTRL | `idle` flag; F4 order | M4, L7 |
| E26 | Charge injection at turn-off | VCTRL kick at handover | S10 < 1 mV | TB4, M4, L7 |
| E27 | `fll_en_a` pulse shorter than one `clk` | Partial operation | Synchroniser: either ignored or a full off/on cycle with skip | RTL random stress |
| E28 | Config changed while running | Inconsistent decode | Shadows frozen while enabled (G7) | RTL S6, SVA |
| E29 | Config changing just as the FLL starts | Metastable config | F9: stable 3 clk before enable; shadows follow only while disabled | FSM, RTL S6b |
| E30 | Force mode entered while the FLL runs | Two drivers | Force has priority; FLL resumes after skip | RTL S8 |
| E31 | Force bus changing (other clock domain) | Partial value | Value taken only when two samples agree | RTL S8 |
| E32 | Force released at any phase of `upd` | Forced value left driving | Zero until the next real update | RTL S8b, M11 |
| E33 | Stuck flag false alarm in a good lock | Needless coarse search | Threshold 8, good locks ≤ 4 | model |
| E34 | Limit cycle ±2 LSB around lock | Lock detector never fires | Dead zone; M consecutive; `gain_sel` | model, L3 |
| E35 | TDC noise near the dead-zone edge | `st_dz` chatter | F3 hysteresis (M in, 2 out) | FSM, L1 |
| E36 | Leakage while the IDAC idles in Track | VCTRL droop | 5 nA / 76.5 pF = 65 µV/µs, SSPLL corrects | TB4 (S11) |
| E37 | Status read by an FSM on another clock | Torn multi-bit `st_err` | F8: read after the synchronised `st_upd` | FSM |
| E38 | Fast VCO during acquisition | Controller timing | Constrained at 150 MHz | Phase 7 |
| E39 | Glitches from synthesized logic | Spurious IDAC current | Output flops only; `check_out_flops.py` on the netlist | Yosys done, Genus Phase 7 |
| E40 | X propagation in simulation | Hidden reset bugs | No X on outputs after reset (monitor + SVA) | RTL M6, SVA |
| E41 | Simultaneous switching of 10 drivers | Supply bounce into the bias | Decoupling; separate driver supply branch | TB3 (S12) |
| E42 | Mismatch between unit cells | DNL/INL | Unit-cell arrays, common-centroid layout | TB6 |

# 8. Rules of engagement for Claude Code

1. **Script everything; never depend on the GUI.** Spectre and Xcelium run from the command line; Virtuoso is driven with SKILL in `-nograph` mode; Genus in `-batch`. Every run writes a log under `logs/`.
2. **The RTL in `rtl/` is verified. Do not edit it** unless a Cadence tool reports a real problem. Any edit must be mirrored in `ctrl_ref()` in `fll_model.py`, the golden vectors regenerated, and the whole regression rerun. Record the reason in `STATUS.md`.
3. **Analog: netlist first, schematic capture second.** Size and verify with hand-written Spectre netlists, then generate the Virtuoso schematics by SKILL, netlist them from Virtuoso and rerun; results must agree within 1 %.
4. **One source of truth:** analog sizes in `netlist/params.scs`; controller parameters in the RTL defaults; constraints in `syn/idac_ctrl.sdc`.
5. **Keep `STATUS.md` current**: phase, date, what ran, pass/fail per spec ID with the number and the result file, next action. The licence needs college Wi-Fi; a new session must be able to resume from `STATUS.md` alone.
6. **Gates are hard stops.** On a failed gate: at most three iterations, then stop and report numbers.
7. **Ask the user only at decision points D1 to D8** (Section 10) or when a tool or licence is missing.
8. **Never edit the PDK, the standard-cell library or the Cadence install.**
9. **Files marked TEMPLATE** (Cadence scripts, SKILL, AMS) were written without this machine's Cadence versions: run, read the error, fix. Files marked VERIFIED (`rtl/`, `tb/tb_idac_ctrl.v`, `tb/idac_ctrl_sva.sv`, `tb/fll_tdc_model.v`, `tb/tb_fll_loop.v`, `fll_model.py`, `scripts/check_out_flops.py`) ran here.
10. **Never report a spec as met without the number and the file it came from.**

**Directory layout**

```
~/DVD_PBL/idac45/
  RUNBOOK.md  STATUS.md  spec.md  fll_model.py
  rtl/      idac_err_dec.v  idac_ctrl.v                       (VERIFIED)
  tb/       tb_idac_ctrl.v  idac_ctrl_sva.sv  fll_tdc_model.v  tb_fll_loop.v
  sim/      golden_vectors.txt  mutate.py  synth*.ys  results of every run
  syn/      genus_idac_ctrl.tcl  idac_ctrl.sdc  out/            (Genus results)
  ams/      amscf_idac.scs  tb_ams_dc.vams  tb_ams_loop.vams   (TEMPLATE)
  scripts/  regress_open.sh  regress_xcelium.sh  check_out_flops.py
            run_tb.sh  parse_psf.py  inl_dnl.py
  env/      cadence_env.sh  pdk_facts.md  device_lines.txt
  char/     gm/Id sweeps
  netlist/  params.scs  idac_unit_n.scs ... idac_core.scs
  va/       vco_period_va.va  fll_dig_va.va
  tb_a/     tb1_dc_codes.scs ... tb12_bias_start.scs   (analog testbenches)
  skill/    00_make_lib.il ... 90_netlist.ocn
  virtuoso/ cds.lib and library IDAC45
  report/   idac_results.md and plots
  logs/
```

# 9. Phase-by-phase procedure

## Phase 0. Environment discovery and smoke tests

**Goal:** prove Claude Code can run every Cadence tool unattended and record every path the later phases need.

0.1 Ask the user for the exact commands used to start Cadence (shell, file sourced, start directory). Write `env/cadence_env.sh` so the tools work from a non-interactive shell (for csh-only setups: `csh -c "source <file>; <cmd>"`).

0.2 Tools and licences. `which virtuoso spectre xrun genus imc ocean ihdl`, then `-version` for each. Note which are missing. **AMS:** run `xrun -ams -version` and record whether AMS Designer is licensed. **Optional:** `lec` (Conformal), `innovus`.

0.3 PDK and libraries. From the user's `cds.lib` or by searching likely roots (`/home/install`, `/opt`, `/cad`, `/tools`, `$CDSHOME/..`), record in `env/pdk_facts.md`:

- gpdk045 library path; Spectre model file and its `section` names (corners; Monte Carlo statistics present or not);
- 1 V device cell names (`nmos1v`, `pmos1v`, HVT/LVT variants), resistor and capacitor cells, model names;
- rated and maximum supply of the 1 V devices, minimum L/W, grid (PDK reference manual);
- **gsclib045**: root, liberty files per corner (`timing/*.lib`), Verilog cell models, CDL/Spectre cell netlists, LEF, and the flip-flop cell names.

0.4 Create the tree of Section 8; `virtuoso/cds.lib` including the PDK, `analogLib`, `basic`; library `IDAC45` attached to gpdk045 (`skill/00_make_lib.il`). Copy the delivered files into place.

0.5 Smoke A (Spectre): one `nmos1v`, V<sub>GS</sub> sweep, PSF ASCII, parsed by `scripts/parse_psf.py`.

0.6 Smoke B (Virtuoso batch): schematic `smoke_nmos` by SKILL, netlist with OCEAN; copy the device lines into `env/device_lines.txt` (golden template for hand netlists). Check that the netlisted W/L are what SKILL set (CDF callbacks do not run from SKILL; if stale, use one finger per instance and the `m` multiplier).

0.7 Smoke C (Xcelium): `xrun -64bit rtl/idac_err_dec.v rtl/idac_ctrl.v tb/tb_idac_ctrl.v +VEC=sim/golden_vectors.txt` (generate the vectors first with `python3 fll_model.py --vectors sim/golden_vectors.txt`). Must print `TB RESULT: PASS`.

0.8 Smoke D (AMS, if licensed): a 10-line Verilog module toggling a pin into a Spectre resistor through `ams/amscf_idac.scs` style `amsd` block; confirm a connect module is inserted and the analog node toggles.

**Gate G0.** Smokes A, B, C pass; D passes or AMS is reported missing (then decision D9 fallback, Phase 8); `pdk_facts.md` complete; D1 to D4 answered; ask for the full IDAC paper (D2) and, if supplied, list its differences from Section 6 in `STATUS.md`.

## Phase 1. Freeze the specification

1.1 Run `python3 fll_model.py`; the first lines must read FCW = 533, update period 53.33 ns, K = 1.392, PM = 50.1°, and the worst-lock table must equal Section 1.2.

1.2 Write `spec.md`: Sections 3, 4 and 5 with any value changed at G0.

**Gate G1.** Model output matches Appendix F; `spec.md` written.

## Phase 2. Device characterisation

2.1 NMOS and PMOS 1 V devices (SVT first, HVT/LVT if present), L = 0.10, 0.15, 0.20, 0.30, 0.50, 1.0 µm, W = 1 µm: DC sweep of V<sub>GS</sub> 0 to 1 V at V<sub>DS</sub> = 0.3 and 0.5 V; save gm, gds, id, vth, vdsat.

2.2 `char/lookup_<dev>.csv`: I<sub>D</sub>/W vs V<sub>dsat</sub>, gm/I<sub>D</sub>, intrinsic gain, off-current at V<sub>GS</sub> = 0 at 27 °C and 125 °C.

2.3 Choose sizes: mirror at V<sub>dsat</sub> 0.12 to 0.15 V and 15 µA per finger with the longest L that fits; cascode L 0.10 to 0.20 µm, V<sub>dsat</sub> ≤ 0.10 V, off-current × 124 fingers within S11. Headroom per side: V<sub>dsat,cs</sub> + V<sub>dsat,sw</sub> + 50 mV ≤ 0.25 V (S7). Pull-down: longest L that gives ≈ 50 nA.

2.4 Write `netlist/params.scs` with a comment against each value citing its lookup row.

**Gate G2.** Sizes from data; headroom satisfied on paper for both polarities.

## Phase 3. Bias cell

3.1 `idac_bias.scs` (Section 6.1). Testbench: ideal 15 µA into `iref`, each bias output loaded by one dummy unit.

3.2 DC: every device saturated with V<sub>DS</sub> − V<sub>dsat</sub> ≥ 50 mV; record VBN, VCASN, VBP, VCASP.

3.3 Sweeps: VDD 0.9 to 1.1 V, −40 to 125 °C, all corners, resistor ±20 %; copied current within S3.

3.4 Power-down: `en` low → supply current within S13, VBN/VBP at the off rails. Start-up: `en` low → high, time for a dummy unit to reach 1 % of final (S19).

**Gate G3.** S13 and S19 met, saturation margins met at all corners.

## Phase 4. Unit cells, drivers and pull-downs

4.1 `idac_unit_n/p`, `idac_drv_n/p`, `idac_pd` netlists from `params.scs`.

4.2 DC: I versus V<sub>OUT</sub> 0 to VDD with the unit on; compliance edge, mid-rail output resistance, N/P match (S4), and the sign check for V<sub>OUT</sub> outside the window (S18).

4.3 Transient: toggle one unit into an ideal 0.5 V source; 10 % settling (S8) and the charge error at turn-on/off.

4.4 Off state at 0.25, 0.5, 0.75 V: leakage per unit at 27 °C and 125 °C.

4.5 Drivers: input at 0.9 V high with AVDD 1.1 V and the reverse (S17); input capacitance (S20); delay mismatch between the P and N paths (feeds S9).

**Gate G4.** Unit 60 µA ± 5 % at TT; S7, S8, S11, S17, S18 consistent after scaling by 31.

## Phase 5. Analog core verification (digital inputs from ideal sources)

5.1 Assemble `idac_core.scs`: bias, five P and five N branches (multiplier 1, 2, 4, 8, 16), ten drivers, eleven pull-downs, decoupling.

5.2 Testbenches in `tb_a/`, run by `scripts/run_tb.sh`, parsed into `results/<tb>/summary.csv`:

| TB | Setup | Extracts | Specs |
|---------------|---------------------------------------------|-------------------------|---------------|
| TB1 DC codes | Output held at 0.5 V; signed code −31…+31; repeat at 0.25 and 0.75 V | I(code), I<sub>LSB</sub>, DNL, INL, source/sink ratio | S1, S2, S4–S6 |
| TB2 compliance | Codes ±1, ±16, ±31; V<sub>OUT</sub> 0 to VDD | window at 10 % | S7 |
| TB3 transient | 76.5 pF reset to 0.5 V; steps 0→+1, 0→+31, +15→+16, +31→−31 (skew 0, ±50 ps, ±100 ps) | slope vs I/C, settling, glitch, bias dip | S8, S9, S12 |
| TB4 off state | Code 0 after a full-scale burst, then `en` low; 10 µs on 76.5 pF; DC leakage at 0.25/0.5/0.75 V | kick, droop, leakage | S10, S11 |
| TB5 PVT | TB1 mid-rail and TB4 leakage over corners × 0.9/1.0/1.1 V × −40/27/125 °C | I<sub>LSB</sub> spread, leakage | S3, S11 |
| TB6 Monte Carlo | TB1 mid-rail, 200 runs (if the PDK has statistics; else a hand estimate, stated as such) | σ(I<sub>LSB</sub>), 3σ DNL/INL, 3σ ratio | S4–S6 |
| TB8 power | Code 0, ±31, `en` low | I<sub>DD</sub> | S13 |
| TB9 floating inputs | `en`, `up`, `dn` driven by nothing (open), AVDD on; 0 → 10 µs | I<sub>OUT</sub>, I<sub>DD</sub> | S16 |
| TB10 supply mismatch | Inputs from a 0.9 V and a 1.1 V source with AVDD 1.1 V and 0.9 V | logic correct, static current, C<sub>in</sub> | S17, S20 |
| TB11 full-range sign | Codes ±1, ±31; V<sub>OUT</sub> 0 to 1 V | sign never reverses beyond leakage | S18 |
| TB12 bias start-up | `en` 0→1 with code +16 applied 1 µs later | I<sub>OUT</sub> settling | S19 |

5.3 Fix order on failure: gain → mirror W or reference ratio; compliance → lower V<sub>dsat</sub> or LVT cascode; leakage → longer or HVT cascode; bias dip → more decoupling; kick or glitch → smaller cascode, dummy half-size devices on driver edges, or match P/N driver delays.

**Gate G5.** S1–S13 and S16–S20 each have a number and pass/fail in `report/idac_results.md`.

## Phase 6. Controller regression in Xcelium

6.1 `bash scripts/regress_xcelium.sh` (TEMPLATE; fix flags as needed). Four builds (A, B, SKIP0 A, SKIP0 B) with `tb/idac_ctrl_sva.sv` bound in and coverage on.

6.2 Every build must print `TB RESULT: PASS` with the same check counts as Appendix G (± a few, from simulator ordering), and zero assertion failures.

6.3 Coverage with IMC: statement and branch ≥ 95 % on `idac_ctrl` and `idac_err_dec` (C7). List any uncovered line in `STATUS.md` with the reason (for example, the parameter-check `initial` block).

6.4 Lint with Xcelium HAL if licensed; record findings. Expected: the reset-synchroniser and the waived width warnings only.

6.5 Fault injection in Xcelium: adapt `sim/mutate.py` to call `xrun`; every fault the open-source run caught must also be caught.

**Gate G6.** C7 met; four builds pass; fault injection matches Appendix G.

## Phase 7. Synthesis (Genus) and gate-level simulation

7.1 Fill `<GSCLIB045_ROOT>` and liberty names in `syn/genus_idac_ctrl.tcl` from `pdk_facts.md`. Run `genus -batch -files syn/genus_idac_ctrl.tcl`.

7.2 Requirements: `LATCHES: 0`; `check_design` clean of unresolved and undriven; slack ≥ 0 at 150 MHz in the slow corner (C6); record area and power.

7.3 `python3 scripts/check_out_flops.py syn/out/idac_ctrl_netlist.v --flop-re '<regex of gsclib045 flop names>'` must report 11/11 (C3). If Genus inserted buffers, they are allowed; any multi-input gate is a failure: add `set_dont_touch` on the output flops or `set_db [get_ports up*] .boundary_opto false` and rerun.

7.4 Gate-level simulation: the gsclib045 Verilog cell models + `syn/out/idac_ctrl_netlist.v` + `tb/tb_idac_ctrl.v` with `-define GATE`, annotated with the SDF (`-sdf_cmd_file` or `$sdf_annotate`) at min and max. Synthesize a second netlist with `SKIP_N` = 0 for the SKIP0 builds (`elaborate idac_ctrl -parameters {{SKIP_N 0}}`). All four builds pass (C8).

7.5 Optional: Conformal LEC RTL vs netlist.

**Gate G7.** C3, C6, C8 met.

## Phase 8. Mixed-signal integration: Verilog controller + transistor IDAC

Use AMS Designer (`xrun -ams`) with `ams/amscf_idac.scs` and the `amsd` block (TEMPLATE). Interface element: 1.0 V, 20 ps edges, thresholds 0.4/0.6 V.

| TB | Setup | Pass |
|--------------------|----------------------------------------------------|----------------------------|
| M1 DC through the controller | `ams/tb_ams_dc.vams`: force mode, codes −31…+31, output held at 0.5 V | Same I(code) as TB1 within 1 % |
| M2 code steps | Controller in FLL mode, code stream that steps 0→+31→−31→+16→0 on 76.5 pF | slopes = I/C, S8 |
| M3 polarity reversal | +31 → −31 with the real flop outputs | S9 |
| M4 handover turn-off | `fll_en_a` falls with +31 applied; then `bias_on_a` falls | outputs zero in 3 clk; `en` falls after; S10 |
| M5 power sequencing | DVDD ramps 10 µs after AVDD (digital supply as an analog source to the interface element) | S16 throughout |
| M6 reset with clock stopped | Stop `clk` while +31 is applied, assert `rst_n` | current to zero within the driver delay |

Repeat M1 to M4 with the Genus netlist instead of the RTL (gate cells from gsclib045 Verilog models).

**If AMS is not licensed (fallback, D9):** convert the Genus netlist to Spectre with the gsclib045 transistor netlists (CDL) and drive it from vector sources (`vsource type=pwl` generated from the Xcelium VCD), or as a last resort write a Verilog-A twin of the controller and prove it equal on the golden vectors before use. Say which was done.

**Gate G8.** M1–M6 pass.

## Phase 9. Closed-loop FLL with the transistor IDAC

`ams/tb_ams_loop.vams`: `vco_period_va` (Appendix C) → `fll_tdc_model.v` → `idac_ctrl` → `idac_core` → 76.5 pF. Initial VCTRL by `ic`. 2 µs per case, `maxstep` 10 ps.

| Case | Setup | Pass |
|--------|----------------------------------------------------------|----------------------------------|
| L1 | Starts −75, −37, −20, +20, +37, +75 MHz, TT, mode A | S14; compare with Appendix G RTL-loop numbers (difference ≤ 1 update) |
| L2 | L1 in mode B | same lock times as L1 |
| L3 | ±75 MHz at SS/0.9 V/125 °C and FF/1.1 V/−40 °C | S14; if not, try `gain_sel` 1 or 2 (D5) |
| L4 | ±75 MHz with `gain_sel` 0, 1, 2 | choose the default (D5) |
| L5 | `pol_inv` = 1 (wrong polarity) | `st_stuck` within 8 updates |
| L6 | VCO model centred 0.8 V beyond the rail | `st_stuck` |
| L7 | After lock: `fll_en_a` low | VCTRL kick < 1 mV, drift < 0.1 mV/µs |
| L8 | Relock with bias on: VCO model step of +20 MHz at 1 µs | relock in ≤ 4 updates + lock time |

**Gate G9.** L1–L8 pass; D5 decided.

## Phase 10. Capture in Virtuoso

10.1 Analog schematics by SKILL (Appendix B), bottom-up in the order of the cell list; check-and-save clean; symbols from pin lists.

10.2 Controller: import `rtl/idac_ctrl.v` and `rtl/idac_err_dec.v` as `functional` views with `ihdl` (or File → Import → Verilog), creating symbols. Optionally import the Genus netlist as a `schematic` of gsclib045 cells.

10.3 `idac_top`: schematic with `idac_ctrl` (functional) + `idac_core` (schematic); `config` view selecting functional/schematic; runs AMS from ADE.

10.4 Netlist `idac_core` from Virtuoso; rerun TB1, TB3, TB4, L1 on it; within 1 % of the hand netlist.

10.5 Leave `tb_idac_dc` (ADE, analog only) and `tb_idac_top` (ADE AMS, force-mode code sweep) for demonstrations; ask the user to open them once.

**Gate G10.** 1 % agreement; user has opened the cells.

## Phase 11. Optional: layout and place-and-route (D7)

Analog: common-centroid unit rows with dummies, bias inside the row, wide metal on IOUT for 1.86 mA, decoupling at the edges; DRC/LVS/PEX with PVS or Assura; rerun TB1, TB3, TB4 on the extracted view. Digital: Innovus place-and-route of `idac_ctrl` with the same SDC; post-route SDF gate-level simulation.

## Phase 12. Report

`report/idac_results.md`: every S and C spec with measured value and pass/fail; I-vs-code, INL/DNL, compliance curves, transients, closed-loop waveforms; PVT and Monte Carlo tables; final sizes; synthesis area/timing/power; coverage; deviations from the paper; open items.

# 10. Decision points

| ID | Question | Recommended | When |
|-----|--------------------------------------|------------------------------------------|---------------|
| D1 | Supply and devices | 1.0 V, `nmos1v`/`pmos1v` | G0 |
| D2 | Full IDAC paper available? | Supply it; otherwise follow Section 6 | G0 |
| D3 | Reference current | External ideal 15 µA for Step 1 | G0 |
| D4 | Clocking mode (with the TDC owner) | A, with the SRO sampled at the end of the slot-3 window | G0 |
| D5 | Default `gain_sel` | ×1.00 (paper's K); ×0.50 if L3 fails or latency is worse | G9 |
| D6 | Keep the IDAC bias on in Track | Yes: relock in 3–4 updates instead of ≈ 36 | G9 |
| D7 | Layout / place-and-route | Only if the course requires it | after G10 |
| D8 | M (lock) and unlock thresholds in the FSM | M = 4, unlock at \|err\| > 4 twice | with FSM owner |
| D9 | AMS not licensed | Spectre with the netlist as transistors, else Verilog-A twin | G0 |

# 11. Risk register

| Risk | Effect | Mitigation |
|----------------------------------|----------------------|--------------------------------------------|
| Paper's IDAC circuit differs from Section 6 | Equivalent, not a copy | G0 reconciliation; system numbers honoured |
| FCW 533 and 2.4 GHz are inferred | Wrong lock point in the loop tests | Only the VCO model centre depends on them; `fcw` is an input |
| SRO readout cannot meet T1 | Extra latency | Clocking B + ×0.5 (Section 1.2); D4 with the TDC owner |
| Coarse band leaves > ±37 MHz | Fine FLL cannot reach | F6; stuck flag returns to coarse band |
| 1.0 V headroom for two stacked devices at 1.86 mA | S7 fails | LVT cascodes, lower V<sub>dsat</sub>, or accept 0.30–0.70 V and record the narrower range |
| Leakage of 124 cascode fingers | S11 at hot/fast | HVT or longer cascode; report corners honestly |
| No Monte Carlo data in the PDK | S4–S6 not statistical | Hand estimate, flagged |
| AMS not licensed | Phase 8/9 harder | D9 fallback |
| gsclib045 missing | No Genus mapping | Synthesize to Genus generic gates for checks; report |
| CDF callbacks not run from SKILL | Wrong sizes in schematics | Phase 0.6 check; 1 % rule in 10.4 |
| Licence drops with Wi-Fi | Runs die | Short runs, `STATUS.md`, re-runnable scripts |

# 12. Acceptance checklist for Step 1

- `spec.md` frozen; `fll_model.py` output archived.
- Controller: four builds pass in Xcelium with assertions; coverage ≥ 95 %; Genus netlist with no latches, flop-driven outputs, timing met; gate-level with SDF passes.
- Analog: S1–S13 and S16–S20 measured with result files.
- Integration: M1–M6 and L1–L8 pass with the transistor IDAC.
- Library `IDAC45`: schematics and symbols for every analog cell, functional views for the controller, `idac_top` config view, clean check-and-save.
- `report/idac_results.md` complete, including deviations from the paper.

<div class="pagebreak"></div>

# Appendix A. Spectre netlist skeletons (TEMPLATE)

Replace the model path, section and device lines using `env/pdk_facts.md` and `env/device_lines.txt`.

```
// netlist/params.scs  -- single source of truth for analog sizes
simulator lang=spectre
parameters vdd=1.0 iref=15u \
  wn_cs=3u  ln_cs=500n  wn_sw=2u  ln_sw=150n \
  wp_cs=7.5u lp_cs=500n wp_sw=5u lp_sw=150n \
  w_pd=120n l_pd=4u nf_unit=4 rbias=13k cdec=20p
```

```
// netlist/idac_unit_n.scs
subckt idac_unit_n (iout vbn gn vss)
  MCS (x    vbn vss vss) <nmos_model> w=wn_cs l=ln_cs m=nf_unit
  MSW (iout gn  x   vss) <nmos_model> w=wn_sw l=ln_sw m=nf_unit
ends idac_unit_n

// netlist/idac_pd.scs  -- weak pull-down on a digital input
subckt idac_pd (in vss)
  MPD (in vdd_tie vss vss) <nmos_model> w=w_pd l=l_pd
ends idac_pd
// vdd_tie: connect the gate to the core's vdd in idac_core (pull-down always on)
```

```
// tb_a/tb1_dc_codes.scs  -- signed code sweep at fixed output voltage
simulator lang=spectre
include "<PDK_MODEL_FILE>" section=<TT_SECTION>
include "../netlist/params.scs"
include "../netlist/idac_core.scs"
parameters code=0 vout=0.5
parameters mag=abs(code) pos=(code>0 ? 1 : 0) neg=(code<0 ? 1 : 0)
parameters b0=floor(mag)-2*floor(mag/2)   b1=floor(mag/2)-2*floor(mag/4) \
           b2=floor(mag/4)-2*floor(mag/8) b3=floor(mag/8)-2*floor(mag/16) \
           b4=floor(mag/16)-2*floor(mag/32)
VDD  (vdd 0) vsource dc=vdd
VEN  (en  0) vsource dc=vdd
IREF (vdd iref) isource dc=iref
VU0 (up0 0) vsource dc=vdd*pos*b0
// ... VU1..VU4, and VD0..VD4 with neg instead of pos
VOUT (iout 0) vsource dc=vout
X1 (up4 up3 up2 up1 up0 dn4 dn3 dn2 dn1 dn0 en iref iout vdd 0) idac_core
save VOUT:p
swp sweep param=code start=-31 stop=31 step=1 { dcop dc }
```

Run: `spectre tb1_dc_codes.scs +escchars -format psfascii -raw ../results/tb1 +log ../logs/tb1.log`. The current in `VOUT` is negative when the IDAC sources; `inl_dnl.py` fixes the sign, fits a line per polarity and reports I<sub>LSB</sub>, DNL, INL and the source/sink ratio. TB9: leave the input nodes connected only to `idac_core` (add a 1 TΩ resistor to ground on each so Spectre has a DC path).

# Appendix B. SKILL, OCEAN and import templates (TEMPLATE)

Run with `virtuoso -nograph -replay skill/<file>.il -log logs/<file>.log` from `virtuoso/` (`-restore` if `-replay` is not accepted). Each file ends with `exit()`.

```
; skill/00_make_lib.il
unless( ddGetObj("IDAC45")
  ddCreateLib("IDAC45" strcat(getWorkingDir() "/IDAC45"))
  techBindTechFile(ddGetObj("IDAC45") "gpdk045")
)
exit()
```

```
; skill/10_unit_cells.il  -- pattern for every generated schematic
procedure( idacStub(cv inst termName netName)
  let( (term pt p2 w)
    term = car(setof(x inst~>master~>terminals x~>name == termName))
    pt   = dbTransformPoint(centerBox(car(term~>pins)~>fig~>bBox) inst~>transform)
    p2   = list(xCoord(pt)+0.25 yCoord(pt))
    w    = car(schCreateWire(cv "draw" "full" list(pt p2) 0.0625 0.0625 0.0))
    schCreateWireLabel(cv w p2 netName "lowerLeft" "R0" "stick" 0.0625 nil)
  )
)
procedure( idacMos(cv cellName instName xy w l mult d g s b)
  let( (m i)
    m = dbOpenCellViewByType("gpdk045" cellName "symbol")
    i = schCreateInst(cv m instName xy "R0")
    i~>w = w   i~>l = l   i~>m = mult
    idacStub(cv i "D" d) idacStub(cv i "G" g) idacStub(cv i "S" s) idacStub(cv i "B" b)
    i
  )
)
let( (cv pinIO)
  cv = dbOpenCellViewByType("IDAC45" "idac_unit_n" "schematic" "schematic" "w")
  idacMos(cv "nmos1v" "MCS" 0:0 "3u" "500n" "4" "x"    "vbn" "vss" "vss")
  idacMos(cv "nmos1v" "MSW" 0:2 "2u" "150n" "4" "iout" "gn"  "x"   "vss")
  pinIO = dbOpenCellViewByType("basic" "iopin" "symbol")
  foreach( p '(("iout" 3:3) ("vbn" -2:0) ("gn" -2:2) ("vss" 0:-2))
    schCreatePin(cv pinIO car(p) "inputOutput" nil cadr(p) "R0"))
  schCheck(cv) dbSave(cv)
  schPinListToView("IDAC45" "idac_unit_n" "symbol" schSchemToPinList("IDAC45" "idac_unit_n" "schematic"))
)
exit()
```

Check on first use: terminal names of `nmos1v`, whether `w` is finger or total width, pin masters in `basic`, and the pin-list function name. Compare against the smoke-B netlist.

```
; skill/90_netlist.ocn  -- ocean -nograph < skill/90_netlist.ocn
simulator('spectre)
design("IDAC45" "idac_core_shell" "schematic")
resultsDir("./sim_netlist")
createNetlist(?recreateAll t ?display nil)
exit()
```

Verilog import (functional views and symbols), from `virtuoso/`:

```
ihdl -param skill/ihdl.params -cdslib cds.lib ../rtl/idac_err_dec.v ../rtl/idac_ctrl.v
# skill/ihdl.params:
#   dest_sch_lib := IDAC45
#   structural_views := functional
#   power_net := vdd!
#   ground_net := gnd!
```

# Appendix C. Verilog-A models (TEMPLATE)

```
// va/vco_period_va.va -- period-domain VCO, Fig. 6 gain, optional frequency step
`include "constants.vams"
`include "disciplines.vams"
module vco_period_va(vctrl, out);
  input vctrl; output out; electrical vctrl, out;
  parameter real t0 = 416.6667p;   // period at v0
  parameter real v0 = 0.5;
  parameter real kt = -26p;        // s/V
  parameter real vdd = 1.0;
  parameter real tmin = 150p;
  parameter real tstep = 1.0;      // time of a period step (L8); 1 s = never
  parameter real dt_step = 0.0;    // period change at tstep (e.g. -3.4p for +20 MHz)
  real per, freq;
  analog begin
    per = t0 + kt*(V(vctrl) - v0) + (($abstime > tstep) ? dt_step : 0.0);
    if (per < tmin) per = tmin;
    freq = 1.0/per;
    $bound_step(0.02/freq);
    V(out) <+ 0.5*vdd*(1.0 + sin(`M_TWO_PI*idtmod(freq, 0.0, 1.0, -0.5)));
  end
endmodule
```

The divider/TDC/update-clock model for AMS is `tb/fll_tdc_model.v` (Verilog, VERIFIED in the digital loop). For a Spectre-only fallback, the Rev 1 `fll_dig_va.va` can stand in for it, but the controller must then be the transistor-level netlist (D9).

# Appendix D. Controller RTL (VERIFIED)

**`rtl/idac_err_dec.v`**

```
// ============================================================================
// idac_err_dec.v -- combinational error path of the IDAC controller
// Project DVD_PBL, TDC-assisted FLL.  Rev 2, 11 Nov 2026.
//
// err = code - fcw  (positive = VCO period too long = VCO slow)
// |err| <= dz_lsb            -> dead zone, both outputs zero
// mag   = gain_sel(|err|)    -> x1.00 / x0.75 / x0.50 / x1.25 on the MAGNITUDE
// mag   > 31                 -> clip to 31, clip = 1
// err > 0 (pol_inv = 0)      -> up = mag  (IDAC sources, VCTRL rises)
// err < 0 (pol_inv = 0)      -> dn = mag  (IDAC sinks,   VCTRL falls)
//
// Bit-exact reference: ctrl_ref() in fll_model.py.  Any change here must be
// made there too, and the golden vectors regenerated.
// Pure combinational, no state.  Synthesizable Verilog-2001.
// ============================================================================
`default_nettype none

module idac_err_dec #(
    parameter integer CODE_W = 10
) (
    input  wire [CODE_W-1:0]   code,      // TDC code (unsigned)
    input  wire [CODE_W-1:0]   fcw,       // frequency command word (unsigned)
    input  wire [1:0]          gain_sel,  // 0:x1.00 1:x0.75 2:x0.50 3:x1.25
    input  wire [1:0]          dz_lsb,    // dead-zone half width, 0..3 LSB
    input  wire                pol_inv,   // 1 swaps source and sink
    output wire [4:0]          up_mag,    // source magnitude (0 if sinking)
    output wire [4:0]          dn_mag,    // sink magnitude   (0 if sourcing)
    output wire                in_dz,
    output wire                clip,
    output wire signed [CODE_W:0] err     // code - fcw, two's complement
);
    // ---- subtract (one extra bit, cannot overflow) -------------------------
    assign err = $signed({1'b0, code}) - $signed({1'b0, fcw});

    wire              neg = err[CODE_W];
    wire [CODE_W:0]   err_u = err;                       // raw bits
    /* verilator lint_off UNUSEDSIGNAL */
    wire [CODE_W:0]   mag_w = neg ? (~err_u + 1'b1) : err_u;
    /* verilator lint_on UNUSEDSIGNAL */
    // |err| <= 2^CODE_W - 1, so the top bit of mag_w is always 0
    wire [CODE_W-1:0] mag = mag_w[CODE_W-1:0];

    // ---- dead zone on the raw magnitude --------------------------------------
    assign in_dz = (mag <= {{(CODE_W-2){1'b0}}, dz_lsb});

    // ---- gain select on the magnitude (symmetric for +/- errors) ----------
    wire [CODE_W:0] m   = {1'b0, mag};
    wire [CODE_W:0] m_q = {3'b000, mag[CODE_W-1:2]};     // floor(m/4)
    reg  [CODE_W:0] sm;
    always @* begin
        case (gain_sel)
            2'd0:    sm = m;                              // x1.00
            2'd1:    sm = m - m_q;                        // x0.75
            2'd2:    sm = (m + 1'b1) >> 1;                // x0.50
            default: sm = m + m_q;                        // x1.25
        endcase
    end

    // ---- clip to the 5-bit IDAC range ----------------------------------------
    assign clip = (sm > 31);
    wire [4:0] m_out = in_dz ? 5'd0 : (clip ? 5'd31 : sm[4:0]);

    // ---- polarity --------------------------------------------------------------
    wire src = (~neg) ^ pol_inv;
    assign up_mag = src ? m_out : 5'd0;
    assign dn_mag = src ? 5'd0  : m_out;
endmodule

`default_nettype wire
```

**`rtl/idac_ctrl.v`**

```
// ============================================================================
// idac_ctrl.v -- IDAC controller for the TDC-assisted FLL
// Project DVD_PBL.  Rev 2, 11 Nov 2026.  Synthesizable Verilog-2001.
//
// Replaces, in one module with ONE register stage, the Fig. 2 blocks
// "DFF", "-FCW adder", "IDAC Controller" and "+/-1 FCW LSB DZ".
// The single register sits at the OUTPUT so the analog IDAC switches are
// driven straight from flip-flops (glitch-free).  Total latency from a valid
// TDC code to a new IDAC code is one clk edge, the same as Fig. 2.
//
// Clocking (choose one, see runbook section 4):
//   A) clk = F_DIV/4 (18.75 MHz nominal), upd tied 1'b1
//   B) clk = F_DIV   (75 MHz nominal),    upd = 1 on the update edge only
// The TDC code must be valid and stable for setup before the upd edge.
//
// Guarantees (checked by tb/tb_idac_ctrl.v):
//   G1 up and dn are never both non-zero.
//   G2 up/dn change only on an upd edge, except to go to zero.
//   G3 up/dn are zero while reset, while not active, when the code is invalid,
//      in the dead zone, and within 3 clk of fll_en_a falling (2 sync + 1).
//   G4 asynchronous reset clears up/dn/idac_en even with clk stopped.
//   G5 non-zero output only when idac_en = 1 and bias_rdy = 1.
//   G6 idac_en falls only after up/dn have been zero for one clk.
//   G7 config (fcw, gain_sel, dz_lsb, pol_inv) is frozen while fll_en is
//      high; changes take effect on the next enable.
//   G8 the first SKIP_N updates after (re)activation drive zero.
//   G9 force mode drives a raw sign/magnitude, has priority, and exits to zero.
// ============================================================================
`default_nettype none

module idac_ctrl #(
    parameter integer CODE_W      = 10,
    parameter integer BIAS_SETTLE = 32,  // updates to wait after idac_en rises (1..255)
    parameter integer SKIP_N      = 1,   // updates ignored after activation (0..15)
    parameter integer STUCK_N     = 8    // same-polarity updates that flag stuck (2..255)
) (
    // ---- clock, reset, update strobe ---------------------------------------
    input  wire              clk,
    input  wire              rst_n,      // asynchronous, active low (internally synchronised release)
    input  wire              upd,        // update strobe, clk domain; tie 1'b1 for clocking A
    // ---- TDC side ---------------------------------------------------------------
    input  wire [CODE_W-1:0] code,       // sampled when upd = 1
    input  wire              code_vld,   // 0 = code unusable this update (overflow, reset, calibration)
    // ---- configuration (quasi-static, captured while fll_en is low) ---------
    input  wire [CODE_W-1:0] fcw,
    input  wire [1:0]        gain_sel,   // 0:x1.00 1:x0.75 2:x0.50 3:x1.25
    input  wire [1:0]        dz_lsb,     // dead zone, default 1
    input  wire              pol_inv,    // default 0
    // ---- control from the handover FSM (any clock domain) --------------------
    input  wire              fll_en_a,   // run the FLL path
    input  wire              bias_on_a,  // keep IDAC bias powered while FLL is off (fast relock)
    // ---- test / characterisation (any clock domain) ----------------------------
    input  wire              force_en_a, // 1 = drive force_neg/force_mag directly
    input  wire              force_neg,  // 0 = source (up), 1 = sink (dn)
    input  wire [4:0]        force_mag,
    // ---- to the analog IDAC (idac_core in Cadence) ---------------------------
    output reg  [4:0]        up,         // source branch enables, bit k = weight 2^k
    output reg  [4:0]        dn,         // sink branch enables
    output reg               idac_en,    // analog bias enable
    // ---- status to the handover FSM / lock detector ---------------------------
    output reg               bias_rdy,   // bias settled
    output reg               active,     // FLL path driving the IDAC
    output reg               idle,       // up == 0 and dn == 0 (registered)
    output reg               st_upd,     // 1-clk pulse: st_* refreshed (follows each upd)
    output reg               st_vld,     // code_vld of the last update
    output reg signed [CODE_W:0] st_err, // code - fcw of the last VALID update
    output reg               st_dz,      // last valid update inside dead zone
    output reg               st_clip,    // last valid update clipped at 31
    output reg               st_stuck    // >= STUCK_N same-polarity non-zero updates in a row
);
    // Sized copies of the parameters (keeps comparisons width-clean).
    /* verilator lint_off WIDTHTRUNC */
    localparam [7:0] BIAS_LAST = BIAS_SETTLE - 1;
    localparam [3:0] SKIP_V    = SKIP_N;
    localparam [7:0] STUCK_M1  = STUCK_N - 1;
    /* verilator lint_on WIDTHTRUNC */

    // ------------------------------------------------------------------------
    // Reset synchroniser: assert asynchronously, release on clk.
    // (Lint SYNCASYNCNET on rst_sy is expected: this IS the synchroniser.)
    // ------------------------------------------------------------------------
    /* verilator lint_off SYNCASYNCNET */
    reg [1:0] rst_sy;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) rst_sy <= 2'b00;
        else        rst_sy <= {rst_sy[0], 1'b1};
    wire rstn = rst_sy[1];
    /* verilator lint_on SYNCASYNCNET */

    // ------------------------------------------------------------------------
    // 2-flop synchronisers for the asynchronous control inputs.
    // ------------------------------------------------------------------------
    reg [1:0] en_sy, bias_sy, frc_sy;
    always @(posedge clk or negedge rstn)
        if (!rstn) begin
            en_sy <= 2'b00; bias_sy <= 2'b00; frc_sy <= 2'b00;
        end else begin
            en_sy   <= {en_sy[0],   fll_en_a};
            bias_sy <= {bias_sy[0], bias_on_a};
            frc_sy  <= {frc_sy[0],  force_en_a};
        end
    wire fll_en_s = en_sy[1];
    wire bias_s   = bias_sy[1];
    wire frc_s    = frc_sy[1];

    // ------------------------------------------------------------------------
    // Force value capture: accept a new value only when two consecutive
    // samples agree (multi-bit bus from another domain).
    // ------------------------------------------------------------------------
    reg [5:0] frc_q1, frc_val;
    always @(posedge clk or negedge rstn)
        if (!rstn) begin
            frc_q1 <= 6'd0; frc_val <= 6'd0;
        end else begin
            frc_q1 <= {force_neg, force_mag};
            if (frc_q1 == {force_neg, force_mag}) frc_val <= frc_q1;
        end

    // ------------------------------------------------------------------------
    // Configuration shadow registers: follow the inputs while fll_en is low,
    // frozen while it is high.
    // ------------------------------------------------------------------------
    reg [CODE_W-1:0] fcw_r;
    reg [1:0]        gain_r, dz_r;
    reg              pol_r;
    always @(posedge clk or negedge rstn)
        if (!rstn) begin
            fcw_r <= {CODE_W{1'b0}}; gain_r <= 2'd0; dz_r <= 2'd1; pol_r <= 1'b0;
        end else if (!fll_en_s) begin
            fcw_r <= fcw; gain_r <= gain_sel; dz_r <= dz_lsb; pol_r <= pol_inv;
        end

    // ------------------------------------------------------------------------
    // Combinational error path.
    // ------------------------------------------------------------------------
    wire [4:0]          d_up, d_dn;
    wire                d_dz, d_clip;
    wire signed [CODE_W:0] d_err;
    idac_err_dec #(.CODE_W(CODE_W)) u_dec (
        .code(code), .fcw(fcw_r), .gain_sel(gain_r), .dz_lsb(dz_r), .pol_inv(pol_r),
        .up_mag(d_up), .dn_mag(d_dn), .in_dz(d_dz), .clip(d_clip), .err(d_err));

    // ------------------------------------------------------------------------
    // Bias enable and settle counter (counts updates while idac_en = 1).
    // ------------------------------------------------------------------------
    wire bias_req = fll_en_s | bias_s | frc_s;
    wire out_nz   = (|up) | (|dn);
    reg  [7:0] bias_cnt;
    always @(posedge clk or negedge rstn)
        if (!rstn) begin
            idac_en <= 1'b0; bias_cnt <= 8'd0; bias_rdy <= 1'b0;
        end else begin
            idac_en <= bias_req | out_nz;            // G6: stay on until outputs are zero
            if (!idac_en) begin
                bias_cnt <= 8'd0; bias_rdy <= 1'b0;
            end else if (upd && !bias_rdy) begin
                if (bias_cnt >= BIAS_LAST) bias_rdy <= 1'b1;
                bias_cnt <= bias_cnt + 8'd1;
            end
        end

    // ------------------------------------------------------------------------
    // Activation: run request, skip counter.
    // ------------------------------------------------------------------------
    wire frc_act = frc_s & bias_rdy;                 // force has priority
    wire run_req = fll_en_s & bias_rdy & ~frc_s;
    reg  [3:0] skip_cnt;
    always @(posedge clk or negedge rstn)
        if (!rstn)                                   skip_cnt <= 4'd0;
        else if (!run_req)                           skip_cnt <= 4'd0;
        else if (upd && (skip_cnt < SKIP_V))         skip_cnt <= skip_cnt + 4'd1;
    wire act_now = run_req & (skip_cnt >= SKIP_V);

    // ------------------------------------------------------------------------
    // Output register (the single pipeline stage) and stuck detector.
    // ------------------------------------------------------------------------
    wire [4:0] f_up = act_now & code_vld ? d_up : 5'd0;
    wire [4:0] f_dn = act_now & code_vld ? d_dn : 5'd0;

    reg  [4:0] up_n, dn_n;
    reg        fll_drv, fll_drv_n;
    always @* begin
        up_n = up; dn_n = dn; fll_drv_n = fll_drv;
        if (frc_act) begin
            up_n = frc_val[5] ? 5'd0 : frc_val[4:0];
            dn_n = frc_val[5] ? frc_val[4:0] : 5'd0;
            fll_drv_n = 1'b0;
        end else if (!act_now) begin
            up_n = 5'd0; dn_n = 5'd0; fll_drv_n = 1'b0;
        end else if (upd) begin
            up_n = f_up; dn_n = f_dn; fll_drv_n = 1'b1;
        end else if (!fll_drv) begin                 // active, between updates, nothing valid yet
            up_n = 5'd0; dn_n = 5'd0;
        end
    end

    reg [1:0] last_pol;                              // 01 = up, 10 = dn, 00 = none
    reg [7:0] stuck_cnt;
    wire [1:0] pol_n = {|f_dn, |f_up};
    always @(posedge clk or negedge rstn)
        if (!rstn) begin
            up <= 5'd0; dn <= 5'd0; fll_drv <= 1'b0; idle <= 1'b1; active <= 1'b0;
            last_pol <= 2'b00; stuck_cnt <= 8'd0; st_stuck <= 1'b0;
        end else begin
            up <= up_n; dn <= dn_n; fll_drv <= fll_drv_n;
            idle   <= ~((|up_n) | (|dn_n));
            active <= act_now;
            if (!act_now) begin
                last_pol <= 2'b00; stuck_cnt <= 8'd0; st_stuck <= 1'b0;
            end else if (upd) begin
                last_pol <= pol_n;
                if (pol_n != 2'b00 && pol_n == last_pol) begin
                    if (stuck_cnt != 8'hFF) stuck_cnt <= stuck_cnt + 8'd1;
                    if (stuck_cnt >= STUCK_M1) st_stuck <= 1'b1;
                end else begin
                    stuck_cnt <= (pol_n != 2'b00) ? 8'd1 : 8'd0;
                    st_stuck  <= 1'b0;
                end
            end
        end

    // ------------------------------------------------------------------------
    // Status, refreshed on every update whether or not the FLL path is
    // active (the TDC keeps running as a monitor in the Track state).
    // ------------------------------------------------------------------------
    always @(posedge clk or negedge rstn)
        if (!rstn) begin
            st_upd <= 1'b0; st_vld <= 1'b0; st_err <= {(CODE_W+1){1'b0}};
            st_dz <= 1'b0; st_clip <= 1'b0;
        end else begin
            st_upd <= upd;
            if (upd) begin
                st_vld <= code_vld;
                if (code_vld) begin
                    st_err <= d_err; st_dz <= d_dz; st_clip <= d_clip;
                end else begin
                    st_dz <= 1'b0;   st_clip <= 1'b0;
                end
            end
        end

    // ------------------------------------------------------------------------
    // Elaboration-time parameter checks (simulation only).
    // ------------------------------------------------------------------------
    // pragma translate_off
    initial begin
        if (BIAS_SETTLE < 1 || BIAS_SETTLE > 255) $display("ERROR idac_ctrl: BIAS_SETTLE out of range");
        if (SKIP_N < 0 || SKIP_N > 15)            $display("ERROR idac_ctrl: SKIP_N out of range");
        if (STUCK_N < 2 || STUCK_N > 255)         $display("ERROR idac_ctrl: STUCK_N out of range");
        if (CODE_W < 6)                           $display("ERROR idac_ctrl: CODE_W must be >= 6");
    end
    // pragma translate_on
endmodule

`default_nettype wire
```

# Appendix E. Cadence script templates (TEMPLATE)

**`syn/idac_ctrl.sdc`**

```
# idac_ctrl.sdc -- constraints for Genus (Phase 7).
# One clock. 6.667 ns (150 MHz) covers clocking mode B with the VCO as fast
# as 4.8 GHz (F_DIV = 150 MHz) and mode A with lots of margin.
create_clock -name clk -period 6.667 [get_ports clk]
set_clock_uncertainty 0.20 [get_clocks clk]
set_clock_transition  0.10 [get_clocks clk]

# TDC code, code_vld and upd come from the same clock domain (TDC readout).
# Mode A gives them 6.67 ns before the edge; constrain to half a period.
set_input_delay -clock clk 3.3 [get_ports {code* code_vld upd}]
# Quasi-static configuration, captured only while fll_en is low.
set_input_delay -clock clk 1.0 [get_ports {fcw* gain_sel* dz_lsb* pol_inv}]
# Asynchronous inputs, synchronised inside the RTL.
set_false_path -from [get_ports {rst_n fll_en_a bias_on_a force_en_a force_neg force_mag*}]
# Outputs go to the IDAC switch drivers (up/dn/idac_en) and to the FSM (status).
set_output_delay -clock clk 0.5 [all_outputs]
set_load 0.010 [all_outputs]       ;# replace with the idac_drv input cap from Phase 4
set_max_transition 0.20 [current_design]
set_max_fanout 16 [current_design]
```

**`syn/genus_idac_ctrl.tcl`**

```
# genus_idac_ctrl.tcl -- synthesis of the IDAC controller to gsclib045 (Phase 7)
# TEMPLATE: library paths and file names come from env/pdk_facts.md (Phase 0).
# Run: genus -batch -files syn/genus_idac_ctrl.tcl -log logs/genus
set LIBDIR  "<GSCLIB045_ROOT>/timing"          ;# e.g. .../gsclib045/timing
set LIB_SS  "slow_vdd1v0_basicCells.lib"       ;# worst corner used for mapping
set_db init_lib_search_path $LIBDIR
set_db library [list $LIB_SS]
set_db hdl_error_on_latch true                 ;# a latch is a hard error
read_hdl -v2001 {rtl/idac_err_dec.v rtl/idac_ctrl.v}
elaborate idac_ctrl
check_design -unresolved
read_sdc syn/idac_ctrl.sdc
syn_generic
syn_map
syn_opt
file mkdir syn/out
report_timing  > syn/out/timing.rpt
report_area    > syn/out/area.rpt
report_power   > syn/out/power.rpt
report_qor     > syn/out/qor.rpt
check_design -all > syn/out/check_design.rpt
write_hdl > syn/out/idac_ctrl_netlist.v
write_sdf -edges check_edge -timescale ns > syn/out/idac_ctrl.sdf
write_sdc > syn/out/idac_ctrl_out.sdc
puts "LATCHES: [llength [get_db insts -if {.is_latch}]]"
exit
```

**`ams/amscf_idac.scs`**

```
// amscf_idac.scs -- AMS control file: Verilog controller + Spectre IDAC (Phase 8/9)
// TEMPLATE for Xcelium AMS (xrun -ams). Check syntax with: spectre -h amsd
simulator lang=spectre
include "<PDK_MODEL_FILE>" section=<TT_SECTION>
include "../netlist/params.scs"
include "../netlist/idac_core.scs"
ahdl_include "../va/vco_period_va.va"
tran tran stop=<TSTOP> maxstep=10p errpreset=conservative
amsd {
  portmap subckt=idac_core autobus=yes
  config  cell=idac_core use=spice
  // digital <-> analog interface: 1.0 V logic, 20 ps edges, thresholds at VDD/2
  ie vsup=1.0 tr=20p tf=20p vthi=0.6 vtlo=0.4
}
save VOUT:p VCTRL XCORE:vdd
```

`scripts/regress_xcelium.sh`, `ams/tb_ams_dc.vams` and `ams/tb_ams_loop.vams` are delivered as files.

# Appendix F. Loop model output (`fll_model.py` v2)

**`model_out.txt`**

```
FCW=533  Tout=416.67 ps  FDIV=75.0 MHz  update period=53.33 ns
Kvco(f)=149.8 MHz/V  df per TDC LSB=4.50 MHz
wu=2.610e+07 rad/s fu=4.15 MHz tau=38.3 ns PM=50.1 deg
dV per LSB per update=41.8 mV  discrete gain K=1.392
full scale=1.86 mA  slew=24.3 V/us

--- example trace, +60 MHz initial error, ideal IDAC, no extra latency ---
t=   52.0 ns err=  -13 up= 0 dn=13 dV= +390.87 mV df=  +60.00 MHz
t=  105.0 ns err=   +1 up= 0 dn= 0 dV= -148.69 mV df=  -22.06 MHz
t=  158.8 ns err=   +5 up= 5 dn= 0 dV= -148.69 mV df=  -22.06 MHz
t=  212.3 ns err=   -1 up= 0 dn= 0 dV=  +61.04 mV df=   +9.18 MHz
t=  265.4 ns err=   -2 up= 0 dn= 2 dV=  +61.04 mV df=   +9.18 MHz
t=  318.7 ns err=   +0 up= 0 dn= 0 dV=  -22.52 mV df=   -3.37 MHz
t=  372.1 ns err=   +1 up= 0 dn= 0 dV=  -22.52 mV df=   -3.37 MHz

--- lock time [ns], start -75 -37 -20 +20 +37 +75 MHz, slot 3, VCTRL clamped to rails ---
gain=0.70:      216      268      107      106      159      211
gain=0.85:      215      108      107      106      106      211
gain=1.00:      322      214      107      213      213      425
gain=1.15:      268      321      214      160      319      265
gain=1.30:   nolock      161      160      160      266   nolock
(v1 reference, unclamped +/-130 MHz start, needs 0.87 V of VCTRL travel:      323 /      317 ns)

--- WORST lock time [ns] over the six starts: extra latency x IDAC gain x gain_sel ---
gain_sel  IDACgain   0.00ns   3.33ns   6.67ns  10.00ns  13.33ns  20.00ns
x1.00     0.85         215      215      376      482      482      642
x1.00     1.00         425      322      322      425      589      958
x1.00     1.15         321      428      639      639      905   nolock
x0.75     0.85         265      269      376      269      269      536
x0.75     1.00         215      322      376      481      481      642
x0.75     1.15         322      855      429      479      908     1759
x0.50     0.85         217      217      323      371      370      377
x0.50     1.00         163      163      270      270      317      323
x0.50     1.15         163      269      269      318      429      477

--- 10% source/sink mismatch, slot 3, no extra latency ---
df=  -75 MHz lock=     322 ns
df=  -37 MHz lock=     321 ns
df=  -20 MHz lock=     214 ns
df=  +20 MHz lock=     213 ns
df=  +37 MHz lock=     213 ns
df=  +75 MHz lock=     318 ns

--- longest run of same-polarity non-zero IDAC updates in a good lock ---
max consecutive same-polarity updates over all good cases = 4

--- wrong polarity check (pol_inv wrong): VCTRL clamped to the 1.0 V rails ---
lock=  nolock  final err=-17  final dV=+500 mV  same-polarity run=19

--- lock point beyond the rail (wrong coarse band): v_lock=+0.8 V, start at mid-rail ---
lock=  nolock  final err=+10  same-polarity run=18
exit 0
```

# Appendix G. Verification evidence from this revision

Tools: Icarus Verilog 12.0, Verilator 5 (PyPI build), Yosys 0.70 (YoWASP). Command: `bash scripts/regress_open.sh`. Not Cadence: Phases 6 and 7 repeat this in Xcelium and Genus.

**`sim/reg/summary.txt`**

```
== RTL, Icarus ==
  [A] checks=94992 errors=0 TB RESULT: PASS 
  [-DMODE_B] checks=95949 errors=0 TB RESULT: PASS 
  [-DSKIP0] checks=94982 errors=0 TB RESULT: PASS 
  [-DSKIP0 -DMODE_B] checks=95909 errors=0 TB RESULT: PASS 
== RTL + SVA, Verilator ==
  [A] checks=94991 errors=0 TB RESULT: PASS 
  [+define+MODE_B] checks=95948 errors=0 TB RESULT: PASS 
  [+define+SKIP0] checks=94981 errors=0 TB RESULT: PASS 
  [+define+SKIP0 +define+MODE_B] checks=95908 errors=0 TB RESULT: PASS 
== Lint, Verilator -Wall ==
  warnings: 0  errors: 0
== Synthesis, Yosys ==
  latches: 0 objects.
  11/11 output bits flop-driven
== Gate-level netlist, Icarus ==
  [idac_ctrl_yosys_gl.v A] checks=94992 errors=0 TB RESULT: PASS 
  [idac_ctrl_yosys_gl.v -DMODE_B] checks=95949 errors=0 TB RESULT: PASS 
  [idac_ctrl_yosys_gl_skip0.v -DSKIP0] checks=94982 errors=0 TB RESULT: PASS 
  [idac_ctrl_yosys_gl_skip0.v -DSKIP0 -DMODE_B] checks=95909 errors=0 TB RESULT: PASS 
== Closed loop, RTL + behavioural VCO/TDC/IDAC ==
  A DF=-75.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=320 STUCK=0 final_err=0 vctrl=0.510
  A DF=-37.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=213 STUCK=0 final_err=1 vctrl=0.460
  A DF=-20.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=107 STUCK=0 final_err=-1 vctrl=0.533
  A DF=20.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=214 STUCK=0 final_err=0 vctrl=0.508
  A DF=37.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=213 STUCK=0 final_err=-1 vctrl=0.536
  A DF=75.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=427 STUCK=0 final_err=-1 vctrl=0.533
  B DF=-75.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=320 STUCK=0 final_err=0 vctrl=0.510
  B DF=-37.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=213 STUCK=0 final_err=1 vctrl=0.460
  B DF=-20.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=107 STUCK=0 final_err=-1 vctrl=0.533
  B DF=20.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=214 STUCK=0 final_err=0 vctrl=0.508
  B DF=37.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=213 STUCK=0 final_err=-1 vctrl=0.536
  B DF=75.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=427 STUCK=0 final_err=-1 vctrl=0.533
  A DF=-75.0 GAIN=0.85 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=214 STUCK=0 final_err=1 vctrl=0.470
  A DF=75.0 GAIN=0.85 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=213 STUCK=0 final_err=0 vctrl=0.495
  A DF=-75.0 GAIN=1.15 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=267 STUCK=0 final_err=0 vctrl=0.489
  A DF=75.0 GAIN=1.15 GSEL=0 POL=0 VLOCK=0.50 LOCK_NS=267 STUCK=0 final_err=1 vctrl=0.464
  A DF=-75.0 GAIN=1.00 GSEL=2 POL=0 VLOCK=0.50 LOCK_NS=161 STUCK=0 final_err=0 vctrl=0.510
  A DF=75.0 GAIN=1.00 GSEL=2 POL=0 VLOCK=0.50 LOCK_NS=159 STUCK=0 final_err=0 vctrl=0.491
  A wrong polarity: DF=20.0 GAIN=1.00 GSEL=0 POL=1 VLOCK=0.50 LOCK_NS=none STUCK=1 final_err=-17 vctrl=1.000
  A lock beyond rail: DF=0.0 GAIN=1.00 GSEL=0 POL=0 VLOCK=1.30 LOCK_NS=none STUCK=1 final_err=10 vctrl=1.000
== Fault injection ==
builds: A / B / A,SKIP0 / B,SKIP0
G6 idac_en ordering removed            caught / caught / caught / caught
stale outputs after force exit         PASSED(missed) / PASSED(missed) / PASSED(missed) / caught
dead zone off by one                   caught / caught / caught / caught
polarity inverted                      caught / caught / caught / caught
skip ignored                           caught / caught / PASSED(missed) / PASSED(missed)
x0.75 rounding changed                 caught / caught / caught / caught
config not frozen                      caught / caught / caught / caught
stuck threshold off by one             caught / caught / caught / caught
force ignores bias_rdy                 caught / caught / caught / caught
turn-off waits for update edge         PASSED(missed) / caught / PASSED(missed) / caught
idle flag one clk late                 caught / caught / caught / caught
bias settle starts one update early    caught / PASSED(missed) / caught / PASSED(missed)
x0.50 rounding changed                 caught / caught / caught / caught
code_vld ignored (source side)         caught / caught / caught / caught
reset made synchronous                 caught / caught / caught / caught
clip boundary off by one               caught / caught / caught / caught
skip not re-armed after force          caught / caught / PASSED(missed) / PASSED(missed)
done
```

Fault-injection notes: a fault reported "missed" in a build cannot change behaviour in that build. Examples: "skip ignored" and "skip not re-armed" when `SKIP_N` is already 0; "turn-off waits for update edge" in clocking A, where every edge is an update; "stale outputs after force exit" when `SKIP_N` = 1 (the skip already forces zero) or in clocking A; "bias settle starts one update early" in clocking B, where the extra edge is not an update edge. Every fault is caught in at least one build where it can change behaviour.

# Appendix H. Kick-off prompt for Claude Code

Copy the delivered folder to `~/DVD_PBL/idac45/`, start Claude Code there on college Wi-Fi, and paste:

```
Read RUNBOOK.md in full before doing anything. You are executing Step 1: the
loop IDAC in gpdk045 (Cadence Virtuoso/Spectre) and its controller in Verilog
(Xcelium, Genus, AMS), on this machine.

Follow Section 8 (rules of engagement) exactly. The RTL in rtl/ is already
verified: do not change it unless a Cadence tool reports a real problem.
Start at Phase 0. Before running any Cadence command, ask me for: (1) the exact
commands I use to start Cadence, (2) decisions D1, D2, D3 and D4 in Section 10.

Work one phase at a time. At the end of each phase update STATUS.md, show me the
gate result with measured numbers, and wait for my "go" before the next phase.
Files marked TEMPLATE must be run and fixed; files marked VERIFIED must be used
unchanged. Never claim a spec is met without the number and the result file.
If a licence or tool error appears, stop and tell me.
```

# Sources

- Project summary: *TDC-Assisted FLL and SSPLL Handover Controller: Project Summary*, DVD PBL, 11 Nov 2026.
- Supplied "Fig. 2" and "Fig. 6": source of every [FIG] value.
- Probable origin of the figures: Y.-M. Hong and T.-H. Lin, VLSI-TSA/VLSI-DAT 2023, DOI 10.1109/VLSI-TSA/VLSI-DAT57221.2023.10134118 (abstract only: https://scholars.lib.ntu.edu.tw/handle/123456789/634454).
- Companion documents: `SRO_IDAC_Spec.md` (SRO bias IDAC), Rev 1 of this runbook.
