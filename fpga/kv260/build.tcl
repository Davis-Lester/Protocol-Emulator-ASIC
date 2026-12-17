# vivado -mode batch -source build.tcl -tclargs <fresh-output-directory>
proc build {out root profile} {
    set part [lindex [lsort -dictionary [get_board_parts -quiet *:kv260_som:*:*]] end]
    if {$part eq ""} {
        error "Install the AMD KV260 Vision AI Starter Kit board files (kv260_som)."
    }
    set device [get_property PART_NAME [get_board_parts $part]]
    create_project uart [file join $out vivado] -part $device
    set_property board_part $part [current_project]
    puts "Selected board $part and device $device"
    set_property target_language Verilog [current_project]
    if {$profile eq "usb"} {
        set fixture kv260_usb
        set mhz 24
        set width 3
        set initial 0x00000000
        add_files -norecurse [file join $out usb_peer_rom.v]
    } elseif {$profile eq "rmii"} {
        set fixture kv260_rmii
        set mhz 50
        set width 10
        set initial 0x00000004
        add_files -norecurse [file join $root fpga kv260 kv260_rmii_peer.v]
    } else {
        set fixture kv260_uart
        if {$profile eq "packed"} { set fixture kv260_packed }
        if {$profile eq "autonomous"} { set fixture kv260_autonomous }
        set mhz 20
        set width 9
        if {$profile eq "stress"} { set fixture kv260_stress; set width 16 }
        if {$profile eq "packet"} {
            set fixture kv260_packet; set width 20
            set_property include_dirs [list $out] [current_fileset]
            set packet_header [file join $out packet_vectors.vh]
            add_files -norecurse $packet_header
            set_property file_type {Verilog Header} [get_files $packet_header]
        }
        set initial 0x00000004
        add_files -norecurse [file join $root fpga kv260 kv260_swd_peer.v]
    }
    if {$profile ne "usb"} {
        foreach name {protocol_core timed_rx protocol_spi protocol_emulator usb_report_spi rmii_mac rmii_packet_spi} {
            add_files -norecurse [file join $root src $name.v]
        }
    }
    foreach name {usb_hid_device usb_ls_rx usb_ls_tx usb_ls_device} {
        add_files -norecurse [file join $root src $name.v]
    }
    add_files -norecurse [file join $root fpga kv260 $fixture.v]
    update_compile_order -fileset sources_1
    create_bd_design design_1
    create_bd_cell -type ip -vlnv [get_property VLNV [lindex [get_ipdefs xilinx.com:ip:zynq_ultra_ps_e:*] end]] ps
    apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e \
        -config {apply_board_preset "1"} [get_bd_cells ps]
    set_property -dict [list CONFIG.PSU__USE__M_AXI_GP0 1 CONFIG.PSU__USE__M_AXI_GP1 0 \
        CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ 100] [get_bd_cells ps]

    create_bd_cell -type ip -vlnv [get_property VLNV [lindex [get_ipdefs xilinx.com:ip:clk_wiz:*] end]] clocks
    # Let IP Integrator propagate the actual PS clock frequency.
    connect_bd_net [get_bd_pins ps/pl_clk0] [get_bd_pins clocks/clk_in1]
    set_property -dict [list CONFIG.CLKOUT1_REQUESTED_OUT_FREQ $mhz \
        CONFIG.USE_RESET false CONFIG.USE_LOCKED true] [get_bd_cells clocks]
    if {$profile eq "packet"} {
        # PS PL0 is already buffered and constrained. Do not create a second
        # primary clock at the wizard input; derive MMCM clocks from PL0.
        set_property CONFIG.PRIM_SOURCE No_buffer [get_bd_cells clocks]
        if {[get_property CONFIG.PRIM_SOURCE [get_bd_cells clocks]] ne "No_buffer"} {
            error "Clocking Wizard rejected PS-driven No_buffer configuration"
        }
    }
    create_bd_cell -type ip -vlnv [get_property VLNV [lindex [get_ipdefs xilinx.com:ip:proc_sys_reset:*] end]] resets
    set_property -dict [list CONFIG.C_AUX_RESET_HIGH 1] [get_bd_cells resets]
    create_bd_cell -type ip -vlnv [get_property VLNV [lindex [get_ipdefs xilinx.com:ip:xlconstant:*] end]] zero
    set_property CONFIG.CONST_VAL 0 [get_bd_cells zero]

    create_bd_cell -type ip -vlnv [get_property VLNV [lindex [get_ipdefs xilinx.com:ip:smartconnect:*] end]] axi_interconnect_0
    set_property -dict [list CONFIG.NUM_SI 1 CONFIG.NUM_MI 1] [get_bd_cells axi_interconnect_0]
    create_bd_cell -type ip -vlnv [get_property VLNV [lindex [get_ipdefs xilinx.com:ip:axi_gpio:*] end]] gpio
    set_property -dict [list CONFIG.C_IS_DUAL 1 CONFIG.C_GPIO_WIDTH $width CONFIG.C_ALL_OUTPUTS 1 \
        CONFIG.C_DOUT_DEFAULT $initial CONFIG.C_GPIO2_WIDTH 32 CONFIG.C_ALL_INPUTS_2 1] [get_bd_cells gpio]
    create_bd_cell -type module -reference $fixture fixture

    connect_bd_intf_net [get_bd_intf_pins ps/M_AXI_HPM0_FPD] [get_bd_intf_pins axi_interconnect_0/S00_AXI]
    connect_bd_intf_net [get_bd_intf_pins axi_interconnect_0/M00_AXI] [get_bd_intf_pins gpio/S_AXI]
    connect_bd_net [get_bd_pins clocks/clk_out1] [get_bd_pins ps/maxihpm0_fpd_aclk] \
        [get_bd_pins axi_interconnect_0/aclk] [get_bd_pins gpio/s_axi_aclk] \
        [get_bd_pins resets/slowest_sync_clk] [get_bd_pins fixture/clk]
    connect_bd_net [get_bd_pins ps/pl_resetn0] [get_bd_pins resets/ext_reset_in]
    connect_bd_net [get_bd_pins zero/dout] [get_bd_pins resets/aux_reset_in] [get_bd_pins resets/mb_debug_sys_rst]
    connect_bd_net [get_bd_pins clocks/locked] [get_bd_pins resets/dcm_locked]
    connect_bd_net [get_bd_pins resets/peripheral_aresetn] [get_bd_pins gpio/s_axi_aresetn] \
        [get_bd_pins axi_interconnect_0/aresetn] [get_bd_pins fixture/resetn]
    connect_bd_net [get_bd_pins gpio/gpio_io_o] [get_bd_pins fixture/control]
    connect_bd_net [get_bd_pins gpio/gpio2_io_i] [get_bd_pins fixture/observation]
    assign_bd_address -offset 0xA0000000 -range 64K -target_address_space [get_bd_addr_spaces ps/Data] \
        [get_bd_addr_segs gpio/S_AXI/Reg]
    validate_bd_design
    save_bd_design
    set bd [get_files */design_1.bd]
    generate_target all $bd
    make_wrapper -files $bd -top -import
    set_property top design_1_wrapper [current_fileset]
    update_compile_order -fileset sources_1
    if {$profile eq "packet"} {
        set packet_physical [file join $root fpga kv260 packet_physical.xdc]
        add_files -fileset constrs_1 -norecurse $packet_physical
        # Leaf primitives in OOC IP are available after implementation link.
        set_property USED_IN_SYNTHESIS false [get_files $packet_physical]
        set_property PROCESSING_ORDER LATE [get_files $packet_physical]
    }
    set impl [get_runs impl_1]
    if {$profile eq "packet"} {
        set_property STEPS.OPT_DESIGN.TCL.PRE [file join $root fpga kv260 check_packet_physical.tcl] $impl
    }
    set_property STEPS.WRITE_BITSTREAM.ARGS.BIN_FILE true $impl
    launch_runs impl_1 -to_step write_bitstream -jobs 2
    wait_on_run impl_1
    if {[get_property PROGRESS $impl] ne "100%"} {error [get_property STATUS $impl]}
    open_run impl_1
    if {$profile eq "packet"} {
        source [file join $root fpga kv260 check_packet_physical.tcl]
        source [file join $root fpga kv260 check_packet_clocks.tcl]
        check_packet_clocks $out
    }
    report_utilization -file [file join $out utilization.rpt]
    report_timing_summary -report_unconstrained -file [file join $out timing.rpt]
    foreach delay {max min} {
        set path [get_timing_paths -delay_type $delay -max_paths 1]
        if {![llength $path]} {error "No routed $delay timing path"}
        set slack [get_property SLACK $path]
        puts "Routed $delay slack: $slack ns"
        if {![string is double -strict $slack] || $slack < 0} {error "Failed $delay timing"}
    }
    file copy [file join [get_property DIRECTORY $impl] design_1_wrapper.bin] [file join $out protocol_demo.bin]
}
if {[catch {build [file normalize [lindex $argv 0]] [file normalize [file join [file dirname [info script]] ../..]] [lindex $argv 1]} msg]} {
    puts stderr $::errorInfo
    exit 1
}
exit 0
