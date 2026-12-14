`timescale 1ns/1ps
module packet_compat_tb;
    reg clk=0,rst_n=0,request=0;
    reg [7:0] command=0,length=0,pin_in=0;
    reg [31:0] payload=0;
    wire [63:0] response,old_response;
    wire [7:0] pin_out,pin_oe,old_out,old_oe;
    wire running,fault,rx_valid,tx_ready,old_running,old_fault,old_rx_valid,old_tx_ready;
    protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),
        .ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(0)) dut(.*);
    baseline_protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1)) previous(
        .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),
        .payload(payload),.pin_in(pin_in),.response(old_response),.pin_out(old_out),.pin_oe(old_oe),
        .running(old_running),.fault(old_fault),.rx_valid(old_rx_valid),.tx_ready(old_tx_ready));
    integer fd,parsed,count=0;
    reg reset;
    initial begin
        fd=$fopen("controls.txt","r");
        if(fd==0)$fatal(1,"compat controls missing");
        while(!$feof(fd))begin
            parsed=$fscanf(fd,"%h %h %h %h %h %h\n",reset,pin_in,request,command,length,payload);
            if(parsed==-1)break;
            if(parsed!=6)$fatal(1,"compat invalid row %0d",count);
            rst_n=!reset;#1;
            if(response!==old_response)$fatal(1,"compat response row %0d",count);
            clk=1;#1;
            if({pin_out,pin_oe,running,fault,rx_valid,tx_ready,dut.pc,dut.rx_shift,dut.tx_shift,
                dut.timed_rx_flags,dut.fault_code,dut.delay_left,dut.rx_parity,dut.loop_count,
                dut.word_count,dut.write_index,dut.tx_count,dut.rx_count,dut.serial_active,
                dut.serial_selected,dut.serial_half_period,dut.serial_timeout}
                !== {old_out,old_oe,old_running,old_fault,old_rx_valid,old_tx_ready,previous.pc,
                previous.rx_shift,previous.tx_shift,previous.timed_rx_flags,previous.fault_code,
                previous.delay_left,previous.rx_parity,previous.loop_count,previous.word_count,
                previous.write_index,previous.tx_count,previous.rx_count,previous.serial_active,
                previous.serial_selected,previous.serial_half_period,previous.serial_timeout})
                $fatal(1,"compat state row %0d pc %0d/%0d fault %h/%h",count,dut.pc,previous.pc,dut.fault_code,previous.fault_code);
            clk=0;#1;count++;
        end
        $display("PASS disabled packet extension baseline replay %0d cycles",count);
        $finish;
    end
endmodule
