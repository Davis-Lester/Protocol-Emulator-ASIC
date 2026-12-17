# Command doubles verify constraints and hook guards; routing needs Vivado.
set mode clean
proc get_cells {args} {
    global mode
    if {$mode eq "cell"} {return {}}
    if {$mode eq "ambiguous"} {return {mmcm1 mmcm2}}
    return mmcm
}
proc get_sites {args} {global mode; if {$mode eq "site"} {return {}}; return MMCM_X0Y3}
proc get_pins {args} {global mode; if {$mode eq "source"} {return {}}; return ps_output}
proc get_nets {args} {global mode; if {$mode eq "net"} {return {net1 net2}}; return ps_net}
proc set_property {property value object} {
    global writes properties
    lappend writes [list $property $value $object]
    set properties($property,$object) $value
}
proc get_property {property object} {
    global mode properties
    if {$mode eq "loc" && $property eq "LOC"} {return MMCM_X0Y2}
    if {$mode eq "route" && $property eq "CLOCK_DEDICATED_ROUTE"} {return FALSE}
    return $properties($property,$object)
}
set dir [file dirname [info script]]
foreach mode {clean cell ambiguous site source net loc route} {
    set writes {}
    array unset properties
    # Check that the XDC contains only supported declarative commands.
    source [file join $dir packet_physical.xdc]
    set failed [catch {source [file join $dir check_packet_physical.tcl]} message]
    if {$failed != ($mode ne "clean")} {error "Bad physical guard result $mode: $message"}
    if {$mode eq "clean" && $writes ne {{LOC MMCM_X0Y3 mmcm} {CLOCK_DEDICATED_ROUTE ANY_CMT_COLUMN ps_net}}} {
        error "Unexpected constraints: $writes"
    }
    puts "PASS physical constraint test $mode"
}
