if { ![info exists ::grt_preamble] } {
    set ::grt_preamble 1

    source $::env(SCRIPTS_DIR)/openroad/common/set_routing_layers.tcl
    source $::env(SCRIPTS_DIR)/openroad/common/set_layer_adjustments.tcl

    set_macro_extension $::env(GRT_MACRO_EXTENSION)
}


if {![grt::have_routes]} {error "missing routes"}
estimate_parasitics -global_routing
global_route -start_incremental
set b [ord::get_db_block]
set inst [$b findInst _23555_]
if {[[$inst getMaster] getName] ne "sg13cmos5l_nor4_1"} {error "NOR master mismatch"}
foreach {pin expected} {A net2296 B net2344 C _13613_ D _13590_ Y _13615_ VDD VPWR VSS VGND} {
 if {[[[$inst findITerm $pin] getNet] getName] ne $expected} {error "NOR connectivity mismatch"}
}
set master [[ord::get_db] findMaster sg13cmos5l_nor4_2]
foreach pin {A B C D Y VDD VSS} {
 set nets($pin) [[$inst findITerm $pin] getNet]
}
if {![$inst swapMaster $master]} {error swap}
foreach pin {A B C D Y VDD VSS} {
 set it [$inst findITerm $pin]
 if {[[$it getNet] getName] != [$nets($pin) getName]} {$it disconnect; $it connect $nets($pin)}
}
$inst setOrient R0
$inst setLocation 675360 548100
check_placement -verbose
global_route -end_incremental -critical_nets_percentage 10 -congestion_iterations 50 -verbose
write_guide $::env(STEP_DIR)/after_grt.guide
write_def $::env(STEP_DIR)/final.def
write_verilog -include_pwr_gnd $::env(STEP_DIR)/final.pnl.v

estimate_parasitics -global_routing
check_placement -verbose
report_design_area
write_db /out/local/final.odb
write_verilog /out/local/final.nl.v
write_sdc /out/local/final.sdc
puts "LOCAL_COMPLETE"
exit
