# Run against the open routed packet design. Do not suppress methodology rules.
proc check_packet_clocks {out} {
    report_clock_utilization -file [file join $out clock_utilization.rpt]
    report_clocks -file [file join $out clocks.rpt]
    report_clock_interaction -file [file join $out clock_interaction.rpt]
    report_methodology -file [file join $out methodology.rpt]
    set fd [open [file join $out methodology.rpt] r]
    set methodology [read $fd]
    close $fd
    if {[regexp {(TIMING-(2|4)|LUTAR-1|CLKC-56)#[0-9]+} $methodology]} {
        error "Packet reset/clock methodology failed: TIMING-2/4, LUTAR-1 or CLKC-56 remain"
    }
    set input_clocks [get_clocks -of_objects [get_pins design_1_i/clocks/inst/clk_in1]]
    set output_clocks [get_clocks -of_objects [get_pins design_1_i/clocks/inst/clk_out1]]
    if {[llength $input_clocks] != 1 || [llength $output_clocks] != 1} {
        error "Expected one PS input clock and one packet generated clock"
    }
    set parent [lindex $input_clocks 0]
    set child [lindex $output_clocks 0]
    if {[get_property IS_GENERATED $parent] || ![get_property IS_GENERATED $child] ||
        [get_property MASTER_CLOCK $child] ne $parent} {
        error "Packet MMCM clock must derive from the upstream primary PS clock"
    }
    foreach pin [get_property SOURCE_PINS $parent] {
        if {[string match *clocks/inst/* $pin]} {
            error "Primary clock still originates inside the Clocking Wizard"
        }
    }
    set period [get_property PERIOD $child]
    if {![string is double -strict $period] || $period < 49.0 || $period > 51.0} {
        error "Packet generated clock is outside the nominal 20 MHz range"
    }
    puts "PASS packet clock ancestry: $parent -> $child, period $period ns"
}
