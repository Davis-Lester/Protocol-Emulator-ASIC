#include "spi.hpp"
#include "packet_images.hpp"
#include <cstdio>
namespace {
void check(bool ok,const char* s){if(!ok) throw std::runtime_error(s);}
using Trace=std::vector<unsigned>;
void frame(Trace& out,unsigned &t,unsigned v){
 unsigned r=5;
 auto pulse=[&](unsigned width){out.push_back(t);out.push_back(t+750);t+=width;};
 pulse(8400);pulse(1800);
 for(int j=5;j>=-1;--j){
  unsigned n=j<0?0:(v>>(4*j))&15;
  if(j>=0)pulse((12+n)*150);
  for(int i=3;i>=0;--i)r=((r<<1)|((n>>i)&1))^((r&8)?0x1d:0);
 }
 pulse((12+r)*150);pulse(3600);
}
class Host:public SpiHost {
public:
 using SpiHost::SpiHost;
 unsigned page(unsigned n){pins(idle|n);return (io.sample()>>8)&0xfffff;}

 using Bytes=std::vector<uint8_t>;
 void launch(const uint8_t *p){
  command(36,{8});
  command(32,{p[0],p[1],p[2],p[3]});
  command(33,{p[4],p[5],p[6],p[7]});
  command(37);
  check(command(39,{},3)==Bytes{2,8,8},"commit");
 }
 void arm(){
  idle=28;pins(idle);
  check(page(1<<18)==0,"stale capture");
  command(38,{0x88});
 }
 void disarm(){idle=12;pins(idle);}
 void reject(const uint8_t *p,uint8_t fault,uint8_t pc,unsigned clocks){
  launch(p);arm();
  auto state=command(0,{},6);
  unsigned tail=page(1<<18),ticks=page(1<<17);
  std::printf("REJECT fault=%02x pc=%u ticks=%u edges=%u driven=%u\n",
    state[2],state[3],ticks,tail&127,tail>>7);
  check(state==Bytes{2,10,fault,pc,0,0},"fault path");
  check(!tail && ticks==clocks && !(io.sample()&0xc0),"corrupt output or timing");
  check(command(39,{},3)==Bytes{0,0,0},"fault retention");
  command(38,{0x88},0,3);
  command(9);
  check(!page(1<<18) && !(io.sample()&0xc6),"clear");
  disarm();
 }
 void valid(bool replay){
  if(!replay)launch(good);
  arm();io.delay(9000);
  auto state=command(0,{},6);
  check((state[1]&1)&&!state[2]&&!state[4],"running");
  check(page(1<<18)==(128+80) && !(io.sample()&128),"OE timing or incomplete capture");
  Trace got,want;
  unsigned t=2955;
  for(unsigned i=0;i<4;i++)frame(want,t,i%2?0xabcdef:0x123456);
  for(unsigned i=0;i<80;i++)got.push_back(page((1<<19)|(i<<10)));
  for(unsigned i=0;i<80;i++)if(got[i]!=want[i])
   throw std::runtime_error("edge "+std::to_string(i)+" got "+std::to_string(got[i])+" expected "+std::to_string(want[i]));
  command(1);
  check(!(io.sample()&0xc6),"STOP");
  disarm();
  check(command(39,{},3)==Bytes{2,8,8},"STOP retention");
  std::printf("VALID replay=%d edges=80 first=%u frames=4 CRC4 OK\n",replay,got[0]);
 }
 void run(){
  pins(4);pins(12);
  auto caps=command(12,{},2);
  std::printf("caps=%02x words=64\n",caps[1]);
  check(caps==Bytes{1,255},"storage capability");
  command(1);command(9);command(13,{0,10,0,64});
  check(command(12,{},2)==Bytes{2,255},"serial mode");
  static_assert(sizeof(words)/sizeof(words[0])==64);
  command(2,{64});
  for(auto w:words)command(3,{uint8_t(w>>16),uint8_t(w>>8),uint8_t(w)});
  command(4);
  reject(high_bad,0x93,13,109);
  reject(low_bad,2,64,108);
  valid(false);valid(true);
  command(9);command(38,{0x88},0,3);
 }
};
}
void run_demo(Board &board){
 auto start=board.microseconds();auto a=board.sample();board.delay(30000);
 auto b=board.sample();auto us=board.microseconds()-start;
 check((a>>28)==10 && ((a>>8)&255)==0xf3,"fixture signature");
 check(us && us<60000,"clock measurement");
 double mhz=(((b>>16)-(a>>16))&4095)*1024.0/us;
 std::printf("Measured engine %.3f MHz\n",mhz);
 check(mhz>19.6 && mhz<20.4,"clock");
 try{Host h(board);h.run();}catch(...){board.drive(4);throw;}
 board.drive(4);std::puts("PASS KV260 full CRC16 SENT");
}
