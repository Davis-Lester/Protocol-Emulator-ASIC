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
unset rmii_clk rmii_rx rmii_tx
