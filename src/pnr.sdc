source $::env(FALLBACK_SDC)
set_max_fanout 4 [current_design]
source [file join [file dirname [info script]] engine_io.sdc]
