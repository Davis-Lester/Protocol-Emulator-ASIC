# Explicit comparison budgets, not a synchronous-PHY or external-board claim.
set engine_clock [get_clocks clk]
set engine_inputs [get_ports {ui_in[0] ui_in[1] ui_in[2] uio_in[0] uio_in[1] uio_in[2] uio_in[3] uio_in[4] uio_in[5] uio_in[6] uio_in[7] ena}]
# all_outputs includes VPWR/VGND in powered netlists; constrain signal ports.
set engine_outputs [get_ports {uo_out* uio_out* uio_oe*}]
if {[llength $engine_clock]!=1 || [get_property $engine_clock period]!=20 || [llength $engine_inputs]!=12 || [llength $engine_outputs]!=24} {error "Incomplete engine I/O timing contract"}
set_input_delay -clock $engine_clock -max 2.0 $engine_inputs
set_input_delay -clock $engine_clock -min 0.0 $engine_inputs
set_output_delay -clock $engine_clock -max 2.0 $engine_outputs
set_output_delay -clock $engine_clock -min 0.0 $engine_outputs
unset engine_clock
unset engine_inputs
unset engine_outputs
