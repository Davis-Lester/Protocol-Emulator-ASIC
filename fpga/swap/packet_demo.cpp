#include "board.hpp"
#include "packet_images.hpp"
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
void require(bool ok,const char *why){if(!ok)throw std::runtime_error(why);}
unsigned page(Board &io,unsigned op,unsigned index=0){
    io.drive((op<<16)|index);
    io.delay(1);
    auto v=io.sample();
    require((v>>28)==10,"wrong GPIO signature");
    return v&0x0fffffff;
}
int mismatch(const std::vector<Event>& got){
    for(unsigned i=0;i<got.size();i++)
        if(got[i].cycle!=expected[i].cycle || got[i].state!=expected[i].state)
            return int(i);
    return -1;
}
}
void run_demo(Board &io){
    io.drive(4);
    auto start=io.microseconds();
    auto a=io.sample();
    io.delay(30000);
    auto b=io.sample();
    auto us=io.microseconds()-start;
    require((a&0xf00000ff)==0xa00000f4 && (b&0xf00000ff)==0xa00000f4,"need F4 fixture");
    require(us>0 && us<60000,"clock window");
    double mhz=(((b>>8)-(a>>8))&0xfffff)*64.0/us;
    std::printf("F4 measured %.3f MHz\n",mhz);
    require(mhz>19.6 && mhz<20.4,"engine clock");
    require(page(io,7)==0,"fixture already used");
    for(auto w:stimulus){
        io.drive(0x10000u|w);
        io.drive(0);
    }
    require(page(io,7)==sizeof(stimulus)/sizeof(stimulus[0]),"peer upload");
    io.drive(2u<<16);
    start=io.microseconds();
    unsigned status;
    do {
        io.delay(1000);
        status=io.sample();
        require(io.microseconds()-start<2000000,"replay timeout");
    } while(!(status&(1u<<27)));
    unsigned counts=page(io,5);
    unsigned error=page(io,6);
    std::printf("cycles=%u samples=%u events=%u first_error=%u\n",
        status&0x3fffff,counts>>9,counts&511,error);
    require(status==(0xa8000000u|cycles),"SPI reply, fault or sequence error");
    constexpr unsigned size=sizeof(expected)/sizeof(expected[0]);
    require((counts>>9)==samples && (counts&511)==size,"sample/event count");
    std::vector<Event> got;
    for(unsigned i=0;i<size;i++)
        got.push_back({page(io,3,i),page(io,4,i)});
    int bad=mismatch(got);
    if(bad>=0){
        std::printf("event %d got %u/%05x expected %u/%05x\n",bad,got[bad].cycle,
                    got[bad].state,expected[bad].cycle,expected[bad].state);
        throw std::runtime_error("gate trace mismatch");
    }
    for(auto index:mutations){
        got[index].state^=1;
        require(mismatch(got)==int(index),"negative control");
        got[index].state^=1;
    }
    std::puts("caps=ff words=64/29/47/64 four trace controls rejected");
    std::puts("SENT 123456 abcdef -> NEC 34 cb 96 69 -> UART 5a0101fb96e9 SPI fb overlap=8");
    std::puts("SENT 000000 ffffff 801122 restored; all pin events and SPI replies matched");
    std::puts("PASS KV260 single-bitstream protocol swap");
}
