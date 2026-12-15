# KV260 K26 only. MMCM_X0Y3 is the successfully routed job 2434 location.
set packet_mmcm [get_cells -quiet design_1_i/clocks/inst/mmcme4_adv_inst]
set packet_site [get_sites -quiet MMCM_X0Y3]
set packet_source [get_pins -quiet {design_1_i/ps/inst/buffer_pl_clk_0.PL_CLK_0_BUFG/O}]
if {[llength $packet_mmcm] != 1 || [llength $packet_site] != 1 || [llength $packet_source] != 1} {
    error "Packet K26 clock placement objects missing or ambiguous"
}
set packet_net [get_nets -of_objects $packet_source]
if {[llength $packet_net] != 1} {error "Expected one PS PL0 output net"}
set_property LOC MMCM_X0Y3 $packet_mmcm
# The PS buffer (region X0Y3) drives the MMCM in X1Y3. Preserve dedicated
# global resources across columns; never permit CLOCK_DEDICATED_ROUTE FALSE.
set_property CLOCK_DEDICATED_ROUTE ANY_CMT_COLUMN $packet_net
