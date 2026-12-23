if { ![info exists ::grt_preamble] } {
    set ::grt_preamble 1

    source $::env(SCRIPTS_DIR)/openroad/common/set_routing_layers.tcl
    source $::env(SCRIPTS_DIR)/openroad/common/set_layer_adjustments.tcl

    set_macro_extension $::env(GRT_MACRO_EXTENSION)
}


estimate_parasitics -global_routing
report_worst_slack -max
repair_timing -setup -setup_margin 5.0 -skip_pin_swap -skip_gate_cloning -skip_size_down -skip_buffering -skip_buffer_removal -skip_buffer_to_inverters -skip_last_gasp -skip_vt_swap -skip_crit_vt_swap -max_iterations 80 -max_passes 20 -verbose
global_route -start_incremental
detailed_placement -incremental
global_route -end_incremental -verbose
check_placement -verbose
write_guide $::env(STEP_DIR)/after_grt.guide
write_def $::env(STEP_DIR)/final.def
write_verilog -include_pwr_gnd $::env(STEP_DIR)/final.pnl.v

estimate_parasitics -global_routing
check_placement -verbose
report_design_area
write_db /out/gain/final.odb
write_verilog /out/gain/final.nl.v
write_sdc /out/gain/final.sdc
puts "GAIN_COMPLETE"
exit
