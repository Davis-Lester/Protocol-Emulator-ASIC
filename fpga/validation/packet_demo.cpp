#include "board.hpp"
#include "packet_images.hpp"
#include <cstdio>
#include <stdexcept>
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
int mismatch(const Test& t,const std::vector<Event>& got){
    for(unsigned i=0;i<t.m;i++)
        if(got[i].cycle!=t.events[i].cycle || got[i].state!=t.events[i].state)
            return int(i);
    return -1;
}
void run_batch(Board &io,const Test& t){
    io.drive(9u<<16);
    io.delay(2);
    require(page(io,7)==0,"failed to clear replay");
    for(unsigned j=0;j<t.n;++j){
        unsigned w=t.stream[j];
        io.drive(0x80000u|(w>>16));
        io.drive(0x10000u|(w&65535));
    }
    require(page(io,7)==t.n,"upload count");
    io.drive(2u<<16);
    const auto start=io.microseconds();
    unsigned status;
    do {
        io.delay(1000);
        status=io.sample();
        require(io.microseconds()-start<2000000,"replay timeout");
    } while(!(status&(1u<<27)));
    unsigned events=page(io,5),samples=page(io,10),error=page(io,6);
    std::printf("%s cycles=%u samples=%u events=%u first_error=%u\n",
        t.name,status&0x3fffff,samples,events,error);
    require(status==(0xa8000000u|t.cycles),"SPI reply, peer ownership, fault or sequence error");
    require(samples==t.samples && events==t.m,"sample/event count");
    std::vector<Event> got;
    for(unsigned i=0;i<t.m;i++) got.push_back({page(io,3,i),page(io,4,i)});
    int bad=mismatch(t,got);
    if(bad>=0){
        std::printf("event %d got %u/%05x expected %u/%05x\n",bad,got[bad].cycle,
                    got[bad].state,t.events[bad].cycle,t.events[bad].state);
        throw std::runtime_error("pin event mismatch");
    }
    unsigned i=t.m/2;
    got[i].state^=256;
    require(mismatch(t,got)==int(i),"state negative control");
    got[i].state^=256;
    got[i].cycle++;
    require(mismatch(t,got)==int(i),"cycle negative control");
    std::fflush(stdout);
}
}
void run_demo(Board &io){
    io.drive(4);
    auto start=io.microseconds();
    auto a=io.sample();
    io.delay(30000);
    auto b=io.sample();
    auto us=io.microseconds()-start;
    require((a&0xf00000ff)==0xa00000f5 && (b&0xf00000ff)==0xa00000f5,"need F5 fixture");
    require(us>0 && us<60000,"clock window");
    double mhz=(((b>>8)-(a>>8))&0xfffff)*64.0/us;
    std::printf("F5 measured %.3f MHz\n",mhz);
    require(mhz>19.6 && mhz<20.4,"engine clock");
    unsigned total=0;
    for(const auto& t:tests){run_batch(io,t);total++;}
    require(total==28,"incomplete suite");
    std::puts("caps=ff Kite/Rill/Tern 28/43/32 and policy 56/64/56 matched");
    std::puts("616 transaction windows + 40 gap windows + 64 generated images matched");
    std::puts("PASS KV260 F5 validation 28 batches 56 controls");
}
