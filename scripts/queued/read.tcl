set ::env(_TCL_ENV_IN) /out/route-env.tcl
set ::env(SCRIPTS_DIR) /nix/store/c71pi327p8z322294z4kv2bj3pcrdaj2-python3-3.14.10-env/lib/python3.14/site-packages/librelane/scripts
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb
if {[llength [all_clocks]]!=1 || [get_property [get_clocks clk] period]!=20} {error "clock contract"}
set_propagated_clock [all_clocks]
source $::env(SCRIPTS_DIR)/openroad/common/set_rc.tcl
check_placement -verbose
