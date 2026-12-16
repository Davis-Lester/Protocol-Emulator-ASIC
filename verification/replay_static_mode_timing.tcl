# Portable STA replay, with generated artifacts outside the source tree.
# Set REPLAY_DIR, REPLAY_DESIGN (fourth or final), REPLAY_MODE (baseline or
# candidate), then run openroad -exit verification/replay_static_mode_timing.tcl.
# REPLAY_DIR contains DESIGN.v, DESIGN.spef, candidate.sdc and lib/ views.
set repo [file normalize [file join [file dirname [info script]] ..]]
foreach key {REPLAY_DIR REPLAY_DESIGN REPLAY_MODE} {
    if {![info exists ::env($key)]} {error "Missing environment variable $key"}
}
set design $::env(REPLAY_DESIGN)
set mode $::env(REPLAY_MODE)
if {$design ni {fourth final} || $mode ni {baseline candidate}} {
    error "Invalid replay design or mode"
}
cd $::env(REPLAY_DIR)
read_lef lib/sg13cmos5l_tech.lef
read_lef lib/sg13cmos5l_stdcell.lef
define_corners fast slow typ
read_liberty -corner fast lib/sg13cmos5l_stdcell_fast_1p32V_m40C.lib
read_liberty -corner slow lib/sg13cmos5l_stdcell_slow_1p08V_125C.lib
read_liberty -corner typ lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib
read_verilog ${design}.v
link_design tt_um_davis_lester_protocol_emulator
read_sdc candidate.sdc
set_propagated_clock [all_clocks]
if {$mode eq "candidate"} {source [file join $repo src rmii_io.sdc]}
foreach corner {fast slow typ} {
    read_spef -corner $corner ${design}.spef
    puts "CORNER $corner"
    report_checks -corner $corner -path_delay min -group_path_count 1 -digits 6
    report_checks -corner $corner -path_delay max -group_path_count 1 -digits 6
}
if {$mode eq "candidate"} {
    puts MODE_SETTLING_BOUND
    report_checks -corner slow -through [get_nets usb_mode] -to [get_ports {uio_out[2]}] -path_delay max -group_path_count 1 -digits 6
    puts MODE_HOLD_EXCEPTION
    report_checks -corner slow -through [get_nets usb_mode] -to [get_ports {uio_out[2]}] -path_delay min -group_path_count 1 -digits 6
}
puts REPLAY_COMPLETE
exit
