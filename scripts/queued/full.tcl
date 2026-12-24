

source /recipe/grt10.tcl
estimate_parasitics -global_routing
check_placement -verbose
report_design_area
write_def /out/full/final.def
write_verilog -include_pwr_gnd /out/full/final.pnl.v
write_db /out/full/final.odb
write_verilog /out/full/final.nl.v
write_sdc /out/full/final.sdc
puts "FULL_COMPLETE"
exit
