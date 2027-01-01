`timescale 1ns/1ps
// Simulation only. Tag 0 drives the physical loader. Interrupts use the same port.
module limits_tb;
  reg clk=0, ena=1, rst_n=0, rx=1, watch=0;
  reg [7:0] ui_in=4;
  wire [7:0] uio_out,uio_oe,uo_out;
  integer cycle=0, origin, cutoff, kind, fd, logfd, rc, row=0, tag,h,n,k,i;
  reg [79:0] data,expected;
  wire [7:0] pins=uio_out & uio_oe;
  wire miso=((cycle-origin+1)/7)&1;
  wire [7:0] uio_in={2'b11,miso,2'b11,rx,2'b11};
  tt_um_davis_lester_protocol_emulator dut(.*);
  always #10 clk=~clk;
  task automatic clocks(input integer count);
    repeat(count) @(negedge clk);
  endtask
  task automatic host(input integer count, input integer half_ticks,
                      input [79:0] frame, input [79:0] want);
    integer j;
    reg [79:0] got;
    begin
      got=0;
      for(j=count-1;j>=0;j=j-1) begin
        ui_in={6'b0,frame[j],1'b0};clocks(half_ticks);
        ui_in[0]=1;got[j]=uo_out[0];clocks(half_ticks);
      end
      ui_in=0;clocks(half_ticks);ui_in=4;clocks(half_ticks);
      if(got!==want) $fatal(1,"host row %d got %h want %h",row,got,want);
    end
  endtask
  reg [15:0] previous;
  always @(posedge clk) begin
    cycle<=cycle+1;
    if(cycle>10000000) $fatal(1,"watchdog");
    if(watch && dut.request) begin
      if(kind!=1 || dut.command!==1 || cycle-origin+1!=cutoff) $fatal(1,"unexpected host");
      $fdisplay(logfd,"H %0d",cycle-origin+1);
    end
    #1;
    if(watch) begin
      if((^{pins,uio_oe,uo_out} === 1'bx) || uo_out[2]) $fatal(1,"fault or X");
      if((!kind || cycle-origin<cutoff) && (!uo_out[1] || uio_oe!==8'h5a))
        $fatal(1,"drive lost");
      if(kind && cycle-origin>=cutoff && (uo_out[1] || uio_oe!==0 || pins!==0))
        $fatal(1,"abort leak");
      if(previous!=={uio_oe,pins}) $fdisplay(logfd,"P %0d %0d %0d",cycle-origin,uio_oe,pins);
      previous={uio_oe,pins};
    end
  end
  initial begin
    fd=$fopen("bench.vec","r");logfd=$fopen("events.txt","w");
    if(!fd || !logfd) $fatal(1,"files");
    clocks(6);rst_n=1;clocks(8);
    while(!$feof(fd)) begin : read_frame
      rc=$fscanf(fd,"%d %d %d %d %h %h\n",tag,h,n,k,data,expected);
      if(rc==-1) disable read_frame;
      if(rc!=6) $fatal(1,"format");
      row=row+1;
      case(tag)
        0: host(n,h,data,expected);
        1: begin
          origin=cycle;kind=k;cutoff=data;
          if({uio_oe,pins}!==16'h5a42 || dut.engine.word_count!==64) $fatal(1,"start");
          $fdisplay(logfd,"B %0d",n);
          previous={uio_oe,pins}; watch=1;
          if(kind==1) fork
            begin clocks(cutoff-251);host(32,8,32'h01000000,0);end
          join_none
          if(kind>=2) fork
            begin
              clocks(cutoff-1); #3;
              if(kind==2) rst_n=0; else ena=0;
              #1;
              if(uio_oe!==0 || uo_out!==0) $fatal(1,"async release");
            end
          join_none
        end
        2: for(i=0;i<10;i=i+1) begin
          rx=i==0 ? 0 : i==9 ? !k : data[i-1];
          clocks(16);
        end
        3: begin
          rx=1;clocks(n);watch=0;
          $fdisplay(logfd,"E %0d %0d",cycle-origin,dut.engine.loop_count);
          if(dut.engine.q_pending || dut.engine.q_completed || dut.engine.q_busy ||
             dut.engine.atx_busy || dut.engine.atx_count || dut.engine.byte_return_valid)
             $fatal(1,"not drained %d",row);
          if(kind>=2) begin
            ena=1;rst_n=0;clocks(6);rst_n=1;clocks(8);
          end
        end
        default: $fatal(1,"tag");
      endcase
    end
    $fclose(logfd);
    $display("PASS limits %0d rows %0d cycles",row,cycle);
    $finish;
  end
endmodule
