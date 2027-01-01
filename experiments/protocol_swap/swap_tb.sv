`timescale 1ns/1ps
module swap_tb;
  reg clk=0, ena=1, rst_n=0, locked=0;
  reg [7:0] ui_in=4;
  reg rx=1;
  wire [7:0] uo_out,uio_oe,uio_out;
  wire [7:0] uio_in={2'b11,uio_out[4],2'b11,rx,2'b11};
  tt_um_davis_lester_protocol_emulator dut(.*);
  reg [23:0] expected_words[0:203];
  integer base=0, idx, length;
  integer cycles=0, phase=0, row=0, requests=0, stops=0, start_at=-1;
  integer fd,trace,n,tag,h,bits,req_bits,j,i,prior;
  reg [79:0] frame,expected,got;
  reg [15:0] last=0;
  wire [15:0] pins={uio_oe,uio_out & uio_oe};
  always @(negedge rst_n or negedge ena) if(locked) $fatal(1,"reset or deselect");
  always @(posedge clk) begin
    cycles=cycles+1;
    if(cycles>4200000) $fatal(1,"watchdog");
    if(locked && dut.request) begin
      requests=requests+1;
      if(!dut.engine.accept) $fatal(1,"rejected command row %d",row);
      if(start_at>=0 && dut.command!=1) $fatal(1,"host during operation");
      if(dut.engine.starting) begin
        phase=phase+1;
        length = phase==2 ? 29 : phase==3 ? 47 : 64;
        if(dut.engine.valid!==1 || dut.engine.word_count!==length[6:0])
          $fatal(1,"uncommitted image");
        for(idx=0;idx<length;idx=idx+1)
          if(dut.engine.memory[idx]!==expected_words[base+idx]) $fatal(1,"word %d",idx);
        base=base+length;
        start_at=cycles;
        $fdisplay(trace,"START %0d %0d %0d",phase,cycles,row);
      end
      if(dut.command==1 && start_at>=0) begin
        $fdisplay(trace,"STOP %0d %0d %0d",phase,cycles,row);
        start_at=-1;
        stops=stops+1;
      end
    end
    if(dut.engine.q_retire && dut.engine.q_read)
      $fdisplay(trace,"POP %0d %0d %0d",phase,cycles,dut.engine.q_data);
  end
  task automatic tick(input integer count);
    repeat(count) begin
      #10; clk=1; #10; clk=0; #0;
      if(locked) begin
        if({rst_n,ena,dut.active,dut.fault}!==4'b1110 || (^{pins,uo_out[4:1]} === 1'bx))
          $fatal(1,"fault/reset/X cycle %d phase %d row %d",cycles,phase,row);
        if(start_at<0 && {uio_oe,dut.running}!==0) $fatal(1,"swap leak");
        if(start_at>=0 && phase!=3 && uio_oe[7:1]!==0) $fatal(1,"wrong pins");
        if(start_at>=0 && phase==3 && uio_oe!==8'h5a) $fatal(1,"UART SPI ownership");
        if(pins!==last) $fdisplay(trace,"PIN %0d %0d %0d %0d",phase,cycles,uio_oe,uio_out & uio_oe);
        last=pins;
      end
    end
  endtask
  initial begin
    fd=$fopen("frames.vec","r");trace=$fopen("trace.txt","w");
    if(!fd || !trace) $fatal(1,"files");
    $readmemh("images.hex",expected_words);
    tick(6);rst_n=1;tick(8);locked=1;
    while(!$feof(fd)) begin : read_frame
      n=$fscanf(fd,"%d %d %d %d %h %h\n",tag,h,bits,req_bits,frame,expected);
      if(n==-1) disable read_frame;
      if(n!=6) $fatal(1,"format");
      row=row+1;
      if(tag!=0 && ui_in!==4) $fatal(1,"host active in workload");
      case(tag)
        0: begin
          prior=requests; got=0;
          for(j=bits-1;j>=0;j=j-1) begin
            ui_in={6'b0,frame[j],1'b0};tick(h);
            ui_in[0]=1;got[j]=uo_out[0];tick(h);
          end
          ui_in=0;tick(h);ui_in=4;tick(h);
          if(got!==expected || requests!=prior+1)
            $fatal(1,"row %d got %h expected %h",row,got,expected);
          if(start_at>=0) $fdisplay(trace,"ACK %0d %0d",phase,cycles);
        end
        1: begin
          if(start_at<0 || cycles-start_at>bits) $fatal(1,"deadline");
          tick(bits-(cycles-start_at));
          if(dut.running!==(phase!=2)) $fatal(1,"unexpected halt state");
        end
        2: begin
          $fdisplay(trace,"INPUT %0d %0d %0d",phase,cycles,frame);
          for(i=5;i>=0;i=i-1) begin
            rx=0;tick(435);
            for(j=0;j<8;j=j+1) begin rx=frame[i*8+j];tick(435);end
            rx=1;tick(435);
          end
          tick(bits);
        end
        3: begin
          if(dut.engine.atx_drain!==1 || {dut.engine.atx_busy,dut.engine.atx_count,
             dut.engine.q_busy,dut.engine.q_pending,dut.engine.q_completed,
             dut.engine.rx_count,dut.engine.tx_count,dut.engine.timed_rx_flags[1:0]}!==0)
            $fatal(1,"not drained");
        end
        4: begin
          if({dut.running,uio_oe,dut.engine.timed_rx_flags[5:2]}!==0) $fatal(1,"STOP");
          tick(64);
        end
        default: $fatal(1,"tag");
      endcase
    end
    if(phase!=4 || stops!=4 || base!=204 || start_at>=0) $fatal(1,"incomplete");
    $fclose(trace);
    $display("PASS swap %0d cycles %0d commands",cycles,requests);
    $finish;
  end
endmodule
