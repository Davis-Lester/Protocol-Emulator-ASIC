# Scope/guard tests only. Timing replay and pin tests provide design evidence.
set root [file normalize [file join [file dirname [info script]] ..]]
proc get_clocks {name} {global mode; if {$mode eq "clock"} {return {}}; return clk}
proc get_property {object property} {
    if {$object ne "clk" || $property ne "period"} {error "Unexpected clock property"}
    return 20.0
}
proc get_ports {names} {
    global mode
    if {[lindex $names 0] eq {uio_in[3]}} {return $names}
    if {$mode eq "port"} {return [lrange $names 0 1]}
    return $names
}
proc get_nets {names} {
    global mode
    if {$names ne {usb_mode rmii_mode}} {error "Unexpected mode net scope"}
    if {$mode eq "mode_net"} {return usb_mode}
    return $names
}
proc set_input_delay {args} {global seen; lappend seen [linsert $args 0 input]}
proc set_output_delay {args} {global seen; lappend seen [linsert $args 0 output]}
proc set_max_delay {args} {global seen; lappend seen [linsert $args 0 maximum]}
proc set_false_path {args} {global seen; lappend seen [linsert $args 0 exception]}
foreach mode {clean clock port mode_net} {
    set seen {}
    set failed [catch {source [file join $root src rmii_io.sdc]} message]
    if {$failed != ($mode ne "clean")} {error "Bad constraint guard result $mode: $message"}
    if {$mode eq "clean"} {
        set expected [list \
            [list input -clock clk -max 14.5 {uio_in[3] uio_in[4] uio_in[5] uio_in[6]}] \
            [list input -clock clk -min 1.5 {uio_in[3] uio_in[4] uio_in[5] uio_in[6]}] \
            [list output -clock clk -max 4.5 {uio_out[0] uio_out[1] uio_out[2]}] \
            [list output -clock clk -min -2.5 {uio_out[0] uio_out[1] uio_out[2]}] \
            [list maximum 40.0 -through {usb_mode rmii_mode} -to {uio_out[0] uio_out[1] uio_out[2]}] \
            [list exception -hold -through {usb_mode rmii_mode} -to {uio_out[0] uio_out[1] uio_out[2]}]]
        if {$seen ne $expected} {error "Constraint scope/budget changed: $seen"}
    }
    puts "PASS static mode constraint scope $mode"
}
