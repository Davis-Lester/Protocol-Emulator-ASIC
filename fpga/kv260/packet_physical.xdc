# Declarative K26 physical constraints. Validation runs from Tcl hooks.
set_property LOC MMCM_X0Y3 [get_cells -quiet design_1_i/clocks/inst/mmcme4_adv_inst]
# Dedicated global resources connect the PS buffer to the adjacent MMCM column.
set_property CLOCK_DEDICATED_ROUTE ANY_CMT_COLUMN [get_nets -of_objects [get_pins -quiet {design_1_i/ps/inst/buffer_pl_clk_0.PL_CLK_0_BUFG/O}]]
