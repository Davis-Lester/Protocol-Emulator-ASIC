`timescale 1ns/1ps
module invented_tb;
  reg clk=0, rst_n=0, ena=1;
  reg [7:0] ui_in=4, uio_in=0, peer_oe=0;
  wire [7:0] uio_out,uio_oe,uo_out;
  tt_um_davis_lester_protocol_emulator dut(.*);
  wire [16:0] observed={uo_out[1],uio_oe,uio_out & uio_oe};
  reg [16:0] prev_value=0;
  integer cycle=0, launches=0, cmdcount=0, origin=-1, due=-1, cut=-1, stops=0, loads=0;
  integer phasefd,fd,logfd,n,tag,h,bits,req,j,row=0;
  reg [79:0] frame,expected,got;
  task automatic tick(input integer count);
    repeat(count) begin
      #10;clk=1;#10;clk=0;#0;
      cycle=cycle+1;
      if(cycle>12000000) $fatal(1,"cycle limit");
      if(cycle>8) begin
        if(!ena || !rst_n || (peer_oe & uio_oe)!==0) $fatal(1,"ownership");

        if((^{observed,uo_out} === 1'bx) || uo_out[2]!==0 || uo_out[7:5]!==0)
          $fatal(1,"fault/X at cycle %0d row %0d status %h",cycle,row,uo_out);
        if(due==cycle && !uo_out[1]) $fatal(1,"missing launch");
        if(uo_out[1] && !prev_value[16]) begin
          if(cycle!=due) $fatal(1,"launch phase expected %d got %d",due,cycle);
          launches=launches+1;origin=cycle;
          $fdisplay(phasefd,"LAUNCH %0d %0d",launches,cycle);
        end
        if(!uo_out[1] && uio_oe!==0) $fatal(1,"output leak");
        if(prev_value[16] && !uo_out[1]) $fdisplay(phasefd,"EXIT %0d %0d",launches,cycle);
        if(observed!==prev_value) $fdisplay(logfd,"%0d %0d %0d",launches,cycle-origin,observed);
        prev_value=observed;
      end
    end
  endtask
  initial begin
    phasefd=$fopen("phases.txt","w");fd=$fopen("cases.vec","r");logfd=$fopen("trace.txt","w");
    if(!phasefd || !fd || !logfd) $fatal(1,"files");
    tick(6);rst_n=1;tick(8);
    while(!$feof(fd)) begin : read_frame
      n=$fscanf(fd,"%d %d %d %d %h %h\n",tag,h,bits,req,frame,expected);
      if(n==-1) disable read_frame;
      row=row+1;
      if(n!=6) $fatal(1,"bad row");
      case(tag)
        0: begin
          cmdcount=cmdcount+1;
          if((frame>>(bits-8))==2) loads=loads+1;
          if(uo_out[1] && (frame>>(bits-8))!=1) $fatal(1,"running host traffic");
          if((frame>>(bits-8))==6 || (frame>>(bits-8))==38)
            due=cycle+req*2*h-h+3;
          got=0;
          for(j=bits-1;j>=0;j=j-1) begin
            ui_in={6'b0,frame[j],1'b0};tick(h);
            ui_in[0]=1;got[j]=uo_out[0];tick(h);
          end
          ui_in=0;tick(h);ui_in=4;tick(h);
          if(got!==expected) $fatal(1,"SPI row %0d frame %h got %h expected %h",row,frame,got,expected);
        end
        1: begin
          if(origin<0 || cycle-origin>bits) $fatal(1,"deadline");
          tick(bits-(cycle-origin));
          if(uo_out[1]!==req[0]) $fatal(1,"unexpected running state row %0d",row);
        end
        5: begin
          uio_in=frame[7:0];peer_oe=req[7:0];
          if((peer_oe & uio_oe)!==0) $fatal(1,"peer contention");
          tick(bits);
        end
        default:$fatal(1,"tag");
      endcase
    end
    tick(16);
    if(observed!==0) $fatal(1,"final state");
    if(loads!=3 || launches!=18) $fatal(1,"image count");
    $fclose(phasefd);$fclose(logfd);
    $display("PASS invented %0d launches %0d commands %0d cycles",launches,cmdcount,cycle);
    $finish;
  end
endmodule
