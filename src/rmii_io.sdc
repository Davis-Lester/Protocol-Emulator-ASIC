# 50 MHz common reference, with 0.5 ns reserved per direction for the
# board/package data-versus-clock flight time and relative clock skew.
# DP83848I RX outputs arrive 2-14 ns after X1 rising.
# The PHY needs 4 ns TX setup and 2 ns TX hold at X1 rising.
set rmii_clk [get_clocks clk]
set rmii_rx [get_ports {uio_in[3] uio_in[4] uio_in[5] uio_in[6]}]
set rmii_tx [get_ports {uio_out[0] uio_out[1] uio_out[2]}]
if {[llength $rmii_clk] != 1 || [llength $rmii_rx] != 4 || [llength $rmii_tx] != 3} {
    error "Incomplete RMII timing port mapping"
}
set_input_delay -clock $rmii_clk -max 14.5 $rmii_rx
set_input_delay -clock $rmii_clk -min 1.5 $rmii_rx
set_output_delay -clock $rmii_clk -max 4.5 $rmii_tx
set_output_delay -clock $rmii_clk -min -2.5 $rmii_tx
# Mode straps are sampled only while rst_n is low. Outputs are disabled
# during reset and for the two-clock reset-release pipeline. Mode controls
# remain fixed during operation; they do not launch cycle-by-cycle RMII data.
# Bound mode settling to the two-clock release interval and exclude only
# its inactive-reset hold checks. RMII data remains timed every clock.
# Data paths through the selected mux inputs retain setup and hold checks.
set rmii_static_modes [get_nets {usb_mode rmii_mode}]
if {[llength $rmii_static_modes] != 2} {
    error "Missing static mode-control nets for RMII timing"
}
set_max_delay [expr {2.0 * [get_property $rmii_clk period]}] -through $rmii_static_modes -to $rmii_tx
set_false_path -hold -through $rmii_static_modes -to $rmii_tx
unset rmii_static_modes
unset rmii_clk rmii_rx rmii_tx
