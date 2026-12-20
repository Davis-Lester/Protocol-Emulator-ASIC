# Contract guards only; this is not STA or CDC verification.
set root [file normalize [file join [file dirname [info script]] ..]]
proc get_clocks {n} {global mode; if {$mode eq "clock"} {return {}};return clk}
proc get_property {a b} {global mode; if {$mode eq "period"} {return 10};return 20}
proc get_ports {names} {global mode; if {[lindex $names 0] eq "uo_out*"} {return [engine_outputs]}; if {$mode eq "input"} {return [lrange $names 0 end-1]};return $names}
proc engine_outputs {} {global mode;set n 24;if {$mode eq "output"} {set n 23};set r {};for {set i 0} {$i<$n} {incr i} {lappend r o$i};return $r}
proc all_outputs {} {error "Supply inouts must be excluded from engine outputs"}
proc get_nets {args} {error "Engine profile must not require mode nets"}
proc set_max_delay {args} {error "Unexpected mode-settling exception"}
proc set_false_path {args} {error "Unexpected engine false path"}
proc set_input_delay {args} {global seen;lappend seen [lrange $args 0 3]}
proc set_output_delay {args} {global seen;lappend seen [lrange $args 0 3]}
foreach mode {clean clock period input output} {
 set seen {}
 set failed [catch {source [file join $root src engine_io.sdc]} message]
 if {$failed != ($mode ne "clean")} {error "Bad engine constraint guard result $mode: $message"}
 if {$mode eq "clean" && $seen ne {{-clock clk -max 2.0} {-clock clk -min 0.0} {-clock clk -max 2.0} {-clock clk -min 0.0}}} {error "Wrong engine timing budgets: $seen"}
 puts "PASS engine constraints $mode"
}
