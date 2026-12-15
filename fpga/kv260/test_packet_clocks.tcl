# Tcl control-flow tests using explicit Vivado command doubles; not EDA validation.
source [file join [file dirname [info script]] check_packet_clocks.tcl]
set out [lindex $argv 0]
file mkdir $out
set mode clean
proc report_clocks {args} {}
proc report_clock_utilization {args} {}
proc report_clock_interaction {args} {}
proc report_methodology {args} {
    global mode
    set f [open [lindex $args 1] w]
    if {$mode eq "reset"} {puts $f "LUTAR-1#1 Warning"}
    if {$mode eq "placement"} {puts $f "CLKC-56#1 Advisory"}
    puts $f [expr {$mode eq "warning" ? "TIMING-4#1 Critical Warning" : "No clock definition violations"}]
    close $f
}
proc get_pins {name} {return $name}
proc get_clocks {args} {
    global mode
    if {$mode eq "missing"} {return {}}
    return [expr {[string match *clk_in1 [lindex $args 1]] ? "clk_pl_0" : "packet_clk"}]
}
proc get_property {property object} {
    global mode
    switch $property {
        IS_GENERATED {return [expr {$object eq "packet_clk"}]}
        MASTER_CLOCK {return [expr {$mode eq "ancestry" ? "other_clock" : "clk_pl_0"}]}
        SOURCE_PINS {return [expr {$mode eq "internal" ? "design_1_i/clocks/inst/clk_in1" : "design_1_i/ps/inst/PS8_i/PLCLK0"}]}
        PERIOD {return [expr {$mode eq "period" ? 10.0 : 49.990}]}
    }
    error "Unexpected property $property"
}
foreach mode {clean warning reset placement missing ancestry internal period} {
    set failed [catch {check_packet_clocks $out} message]
    if {$failed != ($mode ne "clean")} {error "Incorrect acceptance for $mode: $message"}
    puts "PASS clock guard test $mode"
}
