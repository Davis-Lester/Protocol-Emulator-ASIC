# Tcl command doubles: validate object guards and exact constraints, not routing.
set mode clean
proc get_cells {args} {global mode; if {$mode eq "cell"} {return {}}; return mmcm}
proc get_sites {args} {global mode; if {$mode eq "site"} {return {}}; return MMCM_X0Y3}
proc get_pins {args} {return ps_output}
proc get_nets {args} {global mode; if {$mode eq "net"} {return {net1 net2}}; return ps_net}
proc set_property {property value object} {global writes; lappend writes [list $property $value $object]}
foreach mode {clean cell site net} {
    set writes {}
    set failed [catch {source [file join [file dirname [info script]] packet_physical.xdc]} message]
    if {$failed != ($mode ne "clean")} {error "Bad physical guard result $mode: $message"}
    if {$mode eq "clean" && $writes ne {{LOC MMCM_X0Y3 mmcm} {CLOCK_DEDICATED_ROUTE ANY_CMT_COLUMN ps_net}}} {
        error "Unexpected constraints: $writes"
    }
    puts "PASS physical constraint test $mode"
}
