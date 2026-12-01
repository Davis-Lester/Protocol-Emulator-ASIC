# Use the same RMII I/O budget during placement and routed sign-off.
source $::env(FALLBACK_SDC)
source [file join [file dirname [info script]] rmii_io.sdc]
