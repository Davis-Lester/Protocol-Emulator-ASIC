`default_nettype none
module queued_transfer #(parameter ENABLE=0)(
 input wire clk,rst_n,running,abort,start,execute,
 input wire request,input wire [7:0] command,length,input wire [31:0] payload,
 input wire [23:0] word,input wire [7:0] tx_latch,rx_latch,pins,od_mask,uart_mask,
 input wire [7:0] uart_flags,input wire [1:0] raised,
 output reg [7:0] status,output wire [63:0] response,
 output reg configured,output wire [7:0] owned_mask,
 output wire [7:0] drive_mask,drive_out,
 output reg bad_word,output reg retire,read_latch,output reg [7:0] read_data,
 output reg [5:0] events,output wire [3:0] pending_count,completed_count,
 output wire busy,output wire [15:0] wait_count,output wire [2:0] last_reason
);
 localparam HEAD=8'h18,TIMING=8'h19,COMMIT=8'h1a,DISABLE=8'h1b,QSTATUS=8'h1c,PUT=8'h1d,POP=8'h1e;
 reg [31:0] header,timing;
 reg [1:0] stage;
 reg [2:0] sck,mosi,miso,cs;
 reg [1:0] mode;
 reg msb,owner;
 reg [15:0] half_period,timeout;
 wire [15:0] staged_h={timing[23:16],timing[31:24]};
 wire [15:0] staged_t={timing[7:0],timing[15:8]};
 wire [2:0] a=header[18:16],b=header[21:19],c=header[10:8],d=header[13:11];
 wire [7:0] staged_mask=(8'b1<<a)|(8'b1<<b)|(8'b1<<c)|(8'b1<<d);
 wire config_bad=header[31:24]!=1 || |header[23:22] || |header[15:14] || |header[7:4] ||
 a==b || a==c || a==d || b==c || b==d || c==d || staged_h<3 || payload[15:0]!=16'h0808 || |(staged_mask&(od_mask|uart_mask));
 reg [7:0] pq[0:7],rq[0:7],pqn[0:7],rqn[0:7];
 reg [2:0] ph,pt,rh,rt,phn,ptn,rhn,rtn;
 reg [3:0] pn,rn,pnn,rnn;
 reg [2:0] why,whyn;
 reg active,an,clock_level,cn,data_level,dn;
 reg [4:0] left,ln;
 reg [1:0] samples,sn,sticky,stn;
 reg [7:0] shift_t,shift_r,stx,srx;
 reg [15:0] timer,tn,limit,limitn,age,agen;
 assign owned_mask=configured ? ((8'b1<<sck)|(8'b1<<mosi)|(8'b1<<miso)|(8'b1<<cs)):8'd0;
 assign drive_mask=(configured && running) ? ((8'b1<<sck)|(8'b1<<mosi)|(8'b1<<cs)):8'd0;
 assign drive_out= (active ? ((clock_level ? 8'b1<<sck:8'd0)|(data_level ? 8'b1<<mosi:8'd0)) : ((mode[1] ? 8'b1<<sck:8'd0)|(8'b1<<cs)));
 assign pending_count=pn;assign completed_count=rn;assign busy=active;assign wait_count=age;assign last_reason=why;
 wire cmd_ok=ENABLE!=0 && request && status==0;
 wire [2:0] count=length[2:0];
 wire [2:0] take=payload[2:0];
 wire [2:0] r1=rh+3'd1,r2=rh+3'd2,r3=rh+3'd3;
 wire [31:0] pop_bytes={rq[rh],(take>=2 ? rq[r1]:8'd0),(take>=3 ? rq[r2]:8'd0),(take>=4 ? rq[r3]:8'd0)};
 assign response=command==QSTATUS && status==0 ? {8'd0,8'd4,6'd0,owner,configured,4'd0,pn,4'd0,rn,4'd0,why,active,16'd0} :
 command==POP && status==0 ? {8'd0,5'd0,take,pop_bytes,16'd0}:{status,56'd0};
 always @* begin
  status=0;
  if(ENABLE==0)status=1;
  else case(command)
   HEAD,TIMING,COMMIT:begin
    if(length!=(command==COMMIT ? 2:4))status=2;
    else if(running)status=3;
    else if(command==TIMING && stage!=1)status=3;
    else if(command==COMMIT && stage!=2)status=3;
    else if(command==COMMIT && config_bad)status=4;
   end
   DISABLE,QSTATUS:begin if(length!=0)status=2;else if(command==DISABLE && running)status=3;end
   PUT:begin if(length<1 || length>4)status=2;else if(!configured || owner || !running)status=3;else if({1'b0,count}>4'd8-pn)status=5;end
   POP:begin if(length!=1)status=2;else if(!configured || owner || !running)status=3;else if(payload[7:0]<1 || payload[7:0]>4)status=4;else if({1'b0,take}>rn)status=6;end
   default:status=1;
  endcase
 end
 always @(posedge clk or negedge rst_n) begin
  if(!rst_n)begin configured<=0;header<=0;timing<=0;stage<=0;sck<=0;mosi<=0;miso<=0;cs<=0;mode<=0;msb<=0;owner<=0;half_period<=0;timeout<=0;end
  else begin
   if(abort)stage<=0;
   if(cmd_ok)case(command)
    HEAD:begin header<=payload;stage<=1;end
    TIMING:begin timing<=payload;stage<=2;end
    COMMIT:begin configured<=1;sck<=a;mosi<=b;miso<=c;cs<=d;mode<=header[1:0];msb<=header[2];owner<=header[3];half_period<=staged_h;timeout<=staged_t;stage<=0;end
    DISABLE:begin configured<=0;owner<=0;stage<=0;end
    default:;
   endcase
  end
 end
 integer i,k;
 reg [31:0] aligned;
 reg leading,sample_phase,edge_due,done,ready,timeout_hit;
 reg [7:0] result;
 wire primary=(word&24'hf000ff)==24'he0007a;
 wire branch=(word&24'hf000ff)==24'he0008a;
 wire [3:0] op=word[19:16];wire [7:0] arg=word[15:8];
 always @* begin
  whyn=why;phn=ph;ptn=pt;rhn=rh;rtn=rt;pnn=pn;rnn=rn;an=active;cn=clock_level;dn=data_level;ln=left;sn=samples;stn=(running && !abort) ? sticky|raised:sticky;
  stx=shift_t;srx=shift_r;tn=timer;limitn=limit;agen=age;
  for(i=0;i<8;i=i+1)begin pqn[i]=pq[i];rqn[i]=rq[i];end
  aligned=payload<<(8*(4-count));
  leading=0;sample_phase=0;edge_due=0;done=0;result=shift_r;
  // Atomic host actions precede the worker, matching model boundary methods.
  if(cmd_ok && command==PUT)begin
   for(k=0;k<4;k=k+1)if(k<count)pqn[({29'd0,pt}+k)%8]=aligned[31-k*8-:8];
   ptn=pt+count;pnn=pn+{1'b0,count};
  end
  if(cmd_ok && command==POP)begin rhn=rh+take;rnn=rn-{1'b0,take};end
  if(running && configured && !abort)begin
   if(active)begin
    edge_due=left!=0 && timer==1;leading=!left[0];sample_phase=leading!=mode[0];
    sn={samples[0],edge_due && sample_phase};
    if(samples[1])begin result=msb ? {shift_r[6:0],pins[miso]}:{pins[miso],shift_r[7:1]};srx=result;end
    if(edge_due)begin
     cn=mode[1]^leading;ln=left-1'b1;tn=half_period;
     if(!sample_phase && left!=1)begin dn=msb ? shift_t[7]:shift_t[0];stx=msb ? {shift_t[6:0],1'b0}:{1'b0,shift_t[7:1]};end
    end else if(left!=0)tn=timer-1'b1;
    done=(edge_due && left==1 && !mode[0]) || (left==0 && samples[1]);
    if(done)begin rqn[rtn]=result;rtn=rtn+1'b1;rnn=rnn+1'b1;an=0;end
   end else if(pnn!=0 && rnn<8)begin
    an=1;cn=mode[1];ln=16;sn=0;srx=0;tn=half_period;stx=pqn[phn];phn=phn+1'b1;pnn=pnn-1'b1;
    if(!mode[0])begin dn=msb ? stx[7]:stx[0];stx=msb ? {stx[6:0],1'b0}:{1'b0,stx[7:1]};end else dn=0;
   end
  end
  events=running ? {uart_flags[1:0]!=0,(stn[1] || uart_flags[4] || uart_flags[3]),stn[0],(configured && pnn==0 && !an),(configured && pnn<8),(rnn!=0)}:6'd0;
  bad_word=primary ? (op>8 || ((op==0 || op==1 || op==3 || op==5) && arg!=0) || (op==4 && arg>3) || (op==6 && (arg==0 || arg>63)) || (op==7 && |(arg&8'he7)) || (op<6 && (!configured || !owner))) : (branch && word[19:14]==0);
  ready=1;
  if(primary)case(op)
   0,1,2:ready=pnn<8;
   3:ready=rnn!=0;
   5:ready=pnn==0 && !an;
   6:ready=|(events&arg[5:0]);
   default:;
  endcase
  timeout_hit=!ready && limit!=0 && age==limit-1'b1;
  retire=ready || timeout_hit;read_latch=primary && (op==3 || op==4) && ready;
  read_data=rqn[rhn];
  if(op==4)case(arg[1:0])0:read_data={4'd0,pnn};1:read_data={4'd0,rnn};2:read_data=8'd8-{4'd0,pnn};3:read_data={7'd0,an};endcase
  if(execute && primary)begin
   if(!ready)begin
    if(timeout_hit)begin stn[0]=1;agen=0;whyn=op==3 ? 3'd2:op==5 ? 3'd3:op==6 ? 3'd4:3'd1;end else if(age!=16'hffff)agen=age+1'b1;
   end else begin
    agen=0;
    case(op)
     0,1,2:begin pqn[ptn]=op==0 ? tx_latch:op==1 ? rx_latch:arg;ptn=ptn+1'b1;pnn=pnn+1'b1;end
     3:begin rhn=rhn+1'b1;rnn=rnn-1'b1;end
     7:begin stn=(stn&~arg[4:3])|raised;if(arg[3])whyn=0;end
     8:limitn={8'd0,arg};
     default:;
    endcase
   end
  end
  if(abort || start || (cmd_ok && (command==COMMIT || command==DISABLE)))begin
   whyn=0;phn=0;ptn=0;rhn=0;rtn=0;pnn=0;rnn=0;an=0;sn=0;agen=0;stn=0;ln=0;tn=0;stx=0;srx=0;cn=0;dn=0;
   if(start)limitn=timeout;
  end
 end
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin why<=0;ph<=0;pt<=0;rh<=0;rt<=0;pn<=0;rn<=0;active<=0;clock_level<=0;data_level<=0;left<=0;samples<=0;sticky<=0;shift_t<=0;shift_r<=0;timer<=0;limit<=0;age<=0;end
  else begin why<=whyn;ph<=phn;pt<=ptn;rh<=rhn;rt<=rtn;pn<=pnn;rn<=rnn;active<=an;clock_level<=cn;data_level<=dn;left<=ln;samples<=sn;sticky<=stn;shift_t<=stx;shift_r<=srx;timer<=tn;limit<=limitn;age<=agen;end
 end
 always @(posedge clk)for(integer j=0;j<8;j=j+1)begin pq[j]<=pqn[j];rq[j]<=rqn[j];end
endmodule
`default_nettype wire
