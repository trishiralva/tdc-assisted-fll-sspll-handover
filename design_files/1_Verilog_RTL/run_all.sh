#!/bin/bash
# Runs every Verilog testbench in Cadence Incisive. Usage: bash run_all.sh
cd "$(dirname "$0")"; mkdir -p sim_logs
for tb in tb_idac tb_blocks tb_system_TT tb_system_SS tb_system_FF; do
  irun -timescale 1ns/1ps testbench/$tb.v design/*.v -nclibdirname sim_logs/lib_$tb -l sim_logs/$tb.log > /dev/null 2>&1 &
done
wait
grep -hE "RESULT|FAIL|[*]E," sim_logs/*.log
