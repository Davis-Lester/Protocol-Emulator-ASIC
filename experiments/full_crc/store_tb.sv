`timescale 1ns/1ps
module store_tb #(parameter ENABLE=1, SERIAL=1);
  reg clk=0, ena=1, rst_n=0;
  reg [7:0] ui_in=4, uio_in=255;
  wire [7:0] uo_out,uio_out,uio_oe;
  tt_um_davis_lester_protocol_emulator dut(.*);
  integer cycles=0, requests=0, start_at=-1, fd, n, tag, h, bits, req_bits, j, row=0;
  integer taken, first, before_req, checks=0;
  reg [79:0] frame, expected, got;
  reg prev=1;
  reg oldfault=0,oldoe=0;
  integer verdict=-1,deadline=-1;
  always @(negedge clk) begin
    if (dut.active) begin
      if (verdict>0 && uio_oe!==0) $fatal(1,"drove pin for corrupt list row %d",row);
      if (dut.fault && !oldfault) begin
        $display("REJECT %0d %0d %0d",cycles-start_at,dut.engine.fault_code,dut.engine.pc);
        if (verdict<=0 || cycles-start_at!=deadline ||
            dut.engine.fault_code!==verdict[7:0] || dut.engine.store_owner!==0 ||
            dut.engine.pc!==(verdict==2 ? 7'd64:7'd13) || dut.running!==0)
          $fatal(1,"wrong fault, time or ownership at row %d",row);
      end
      if (uio_oe[0] && !oldoe) begin
        $display("DRIVE %0d",cycles-start_at-1);
        if(verdict!=0 || cycles-start_at-1!=deadline) $fatal(1,"early or late drive");
      end
    end
    oldfault<=dut.fault;oldoe<=uio_oe[0];
  end
  wire line = uio_oe[0] ? uio_out[0] : 1'b1;
  reg [31:0] snapshot;
  integer last_write=-100, last_cmd=0, block_offset=0, valid_lanes=0, written=0;
  always @(posedge clk) begin
    cycles=cycles+1;
    if (cycles>12000000) $fatal(1,"watchdog");
    if (dut.request) begin
      requests=requests+1;
      taken=cycles;
      if (dut.engine_response[63:56]===0 && (dut.command==6 || dut.command=='h26)) begin
        start_at=cycles;
        $display("START %0d %0d",row,cycles);
      end
      if (dut.command>='h20 && dut.command<='h27)
        $display("CMD %0d %0d %h %h",row,cycles,dut.command,dut.engine_response[63:56]);
      if (ENABLE && dut.command[7:2]==8 && dut.engine_response[63:56]===0) begin
        snapshot=dut.payload;
        block_offset=dut.command[1:0]*4;
        valid_lanes=dut.engine.store_size-block_offset;
        if(valid_lanes>4) valid_lanes=4;
        last_write=cycles;
        written=0;
      end
      last_cmd=dut.command;
    end
  end
  always @(negedge clk) begin
    if (rst_n && ena && dut.active) begin
      if ((^{line,uio_oe,uo_out[4:1]} === 1'bx) || uio_oe[7:1]!==0)
        $fatal(1,"unknown or extra output at row %d",row);
      if(line!==prev) $display("EDGE %0d %b",cycles-start_at-1,line);
      if (cycles-last_write<4 && written<valid_lanes) begin
        if (SERIAL && cycles>last_write && dut.payload[31:8]!==snapshot[23:0])
          $fatal(1,"borrowed data changed");
        while (written<valid_lanes && (!SERIAL || written<=cycles-last_write)) begin
          if (dut.engine.byte_storage[block_offset+written] !== snapshot[31-8*written -: 8])
            $fatal(1,"write data mismatch %d %d",row,written);
          written=written+1;
          checks=checks+1;
        end
        if (dut.engine.store_filled!==block_offset+written)
          $fatal(1,"admission row %d",row);
        if (written==valid_lanes) $display("DONE %0d %0d",row,cycles);
      end
    end else last_write=-100;
    prev=line;
  end
  task automatic tick(input integer count);
    repeat(count) begin #10; clk=1; #10; clk=0; end
    #0;
  endtask
  task automatic reset_chip;
    rst_n=0; ena=1; ui_in=4; tick(6); rst_n=1; tick(8);
  endtask
  initial begin
    fd=$fopen("frames.vec","r");
    if(!fd) $fatal(1,"missing frames");
    reset_chip();
    while(!$feof(fd)) begin : read_frame
      n=$fscanf(fd,"%d %d %d %d %h %h\n",tag,h,bits,req_bits,frame,expected);
      if(n==-1) disable read_frame;
      if(n!=6) $fatal(1,"vector");
      row=row+1;
      case(tag)
        0: begin
          before_req=requests; first=cycles; got=0;
          for(j=bits-1;j>=0;j=j-1) begin
            ui_in={5'b0,1'b0,frame[j],1'b0}; tick(h);
            ui_in[0]=1; got[j]=uo_out[0]; tick(h);
          end
          ui_in=0; tick(h); ui_in=4; tick(h);
          if (requests-before_req !== (bits>=req_bits ? 1 : 0))
            $fatal(1,"request count row %d",row);
          if (bits>=req_bits && taken-first != (2*req_bits-1)*h+3)
            $fatal(1,"request timing row %d offset %d",row,taken-first);
          if (got!==expected) $fatal(1,"reply row %d got %h expected %h",row,got,expected);
        end
        1: begin
          if(start_at<0 || cycles-start_at>bits) $fatal(1,"missed deadline");
          tick(bits-(cycles-start_at));
        end
        2: begin
          ena=0; #1;
          if({uo_out,uio_oe,uio_out}!==0) $fatal(1,"async deselect");
          ena=1; tick(12);
          if({uo_out,uio_oe,uio_out}!==0) $fatal(1,"rearmed without reset");
          reset_chip();
        end
        3: reset_chip();
        4: begin
          if (dut.engine.fault_code !== expected[7:0] || dut.running!==0 || uio_oe!==0)
            $fatal(1,"lifecycle row %d fault=%h",row,dut.engine.fault_code);
        end
        5: begin
          if (dut.running!==1 || dut.fault!==0 || uio_oe!==1) $fatal(1,"unexpected halt %d",row);
          $display("END %0d",cycles-start_at);
        end
        6,7: begin
          // Complete 20 04 01 23 45 67, then abort without a response clock.
          frame=48'h200401234567;
          before_req=requests;
          for(j=47;j>=0;j=j-1) begin
            ui_in={5'b0,1'b0,frame[j],1'b0}; tick(8);
            ui_in[0]=1; tick(j==0 ? 3+bits : 8);
          end
          if(requests!=before_req+1 || dut.engine.store_filled!==(SERIAL ? 1+bits : 4))
            $fatal(1,"abort phase");
          if(tag==6) rst_n=0; else ena=0;
          #1;
          if({dut.engine.store_owner,dut.engine.store_filled,dut.running,uio_oe}!==0)
            $fatal(1,"asynchronous validity release");
          tick(5);
          reset_chip();
        end
        8: begin
          if(uio_oe!==0 || dut.fault!==0 || dut.running!==0) $fatal(1,"dirty launch");
          verdict=expected[7:0]; deadline=bits;
        end

        9,10: begin
          // Stop clocking the reply once PLAY is admitted. No SPI STOP
          // request can arrive soon enough at the supported host rate.
          before_req=requests;
          for(j=23;j>=0;j=j-1) begin
            ui_in={5'b0,1'b0,frame[j],1'b0}; tick(8);
            ui_in[0]=1;tick(j==0 ? 3 : 8);
          end
          if(requests!=before_req+1 || start_at!=cycles) $fatal(1,"no PLAY");
          tick(bits);
          if(dut.running!==1 || dut.fault!==0 || uio_oe!==0)
            $fatal(1,"not in admission at %d",bits);
          if(tag==9) rst_n=0; else ena=0;
          #1;
          if({uo_out,uio_oe,uio_out,dut.engine.store_owner,dut.running}!==0)
            $fatal(1,"abort failed");
          if(tag==10) begin
            ena=1;tick(10);
            if({uo_out,uio_oe,uio_out}!==0) $fatal(1,"rearmed without reset");
          end
          $display("ABORT %0d %0d",tag,bits);
          reset_chip();
        end
        default:$fatal(1,"unknown vector");
      endcase
    end
    $display("PASS %0d rows %0d requests %0d byte checks %0d cycles",row,requests,checks,cycles);
    $finish;
  end
endmodule
