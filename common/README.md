# Shared files

| Folder | Content |
|---|---|
| `scripts/g90.py` | Process corners, netlist helpers and the Spectre runner used by every analog script |
| `scripts/virtuoso_schematic_generation/` | SKILL scripts that build the 15 analog schematics in Virtuoso (`build_neat.il` is the self-contained one) and take screenshots |
| `scripts/layout/` | Script-generated analog layout (`layout.py`, `draw.il`) |
| `scripts/figures.py`, `package.py`, `make_pdf.py` | Result plots and report packaging |
| `scripts/rtl.sh`, `waves.sh`, `vm_va_fix.sh` | Verilog simulation, waveform capture, and a work-around for the VM's broken Verilog-A compiler |
| `openroad_flow/` | OpenROAD install and flow scripts, the DEF-to-GDS merge, and gate-level simulation scripts |
| `gate_level_simulation/` | Logs of the gate-level and RTL runs |
| `results/schematic_check.txt` | Netlist-versus-schematic check of the 15 generated cells |
