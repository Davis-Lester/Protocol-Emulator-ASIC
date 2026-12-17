# Ordinary Tcl, executed after implementation link and again after routing.
set packet_mmcm [get_cells -quiet design_1_i/clocks/inst/mmcme4_adv_inst]
set packet_site [get_sites -quiet MMCM_X0Y3]
set packet_source [get_pins -quiet {design_1_i/ps/inst/buffer_pl_clk_0.PL_CLK_0_BUFG/O}]
if {[llength $packet_mmcm] != 1 || [llength $packet_site] != 1 || [llength $packet_source] != 1} {
    error "Packet K26 clock placement objects missing or ambiguous"
}
set packet_net [get_nets -of_objects $packet_source]
if {[llength $packet_net] != 1} {error "Expected one PS PL0 output net"}
if {[get_property LOC $packet_mmcm] ne "MMCM_X0Y3"} {
    error "Packet MMCM location constraint missing or incorrect"
}
if {[get_property CLOCK_DEDICATED_ROUTE $packet_net] ne "ANY_CMT_COLUMN"} {
    error "Packet PS clock dedicated-route constraint missing or incorrect"
}
puts "PASS packet physical constraints: MMCM_X0Y3, ANY_CMT_COLUMN"
