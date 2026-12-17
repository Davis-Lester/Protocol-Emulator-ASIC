#include "spi.hpp"
#include "packet_images.hpp"
#include <cstdio>
namespace {
void check(bool ok,const char *message) { if (!ok) throw std::runtime_error(message); }
class Host : public SpiHost {
public:
    using SpiHost::SpiHost;
    void load(bool alternate=false) {
        command(1); command(9);
        check(command(0x0f,{},1)[0]==0,"STOP/CLEAR did not release receiver");
        const auto caps=command(0x0c,{},2);
        check((caps[0]==1 || caps[0]==2) && (caps[1]&15)==15,"Packet ISA capability missing");
        command(0x0d,{0,10,0xff,0xff});
        check(command(0x0c,{},2)[0]==2,"Packed ISA selection failed");
        command(0x12,{0x0b,0xb8}); // 3000 engine clocks; shorter than recovery gaps.
        command(2,{59});
        const auto program=alternate ? packet_program_1 : packet_program_0;
        for (unsigned i=0;i<59;++i) {
            auto word=program[i];
            command(3,{uint8_t(word>>16),uint8_t(word>>8),uint8_t(word)});
        }
        command(4);
    }
    unsigned page(unsigned p) {
        pins((idle&~(15u<<16))|(p<<16));
        return (io.sample()>>8)&0xfffff;
    }
    void run_case(unsigned scenario,unsigned phase=0,bool inject=false) {
        idle=12|(scenario<<6)|(phase<<10);
        pins(idle); command(1); command(9);
        command(0x11,{1}); command(0x0e,{0,174,0xf5}); command(6);
        if (inject) idle|=32;
        idle|=16; pins(idle);
        auto began=io.microseconds();
        while (!(io.sample()&0x80) && io.microseconds()-began<1000000) io.delay(1000);
        auto observation=io.sample();
        check(observation&0x80,"Packet fixture deadline expired");
        auto sent=page(1),replies=page(2),mismatches=page(3);
        auto minimum=page(4),maximum=page(5);
        auto elapsed=uint64_t(page(6))|(uint64_t(page(7))<<20);
        pins(idle);
        const auto state=command(0,{},6);
        check(state[2]==0 && (state[1]&1),"Engine fault or halt");
        check(sent==packet_cases[scenario].sent,"Wrong source byte count");
        check(replies==packet_cases[scenario].replies,"Wrong reply byte count");
        if (inject) check(mismatches==replies && (observation&0x40),"Checker missed injection");
        else check(mismatches==0 && !(observation&0x40),"Unexpected reply, bad framing or pin ownership");
        // Clean scenarios expose a stable digital response budget independent of Arm polling.
        if ((scenario==0 || scenario==5 || scenario==6 || scenario==9) && replies) {
            check(minimum>=1500 && maximum<=1800,"Reply-start latency outside budget");
            check(elapsed>0,"Missing fixture throughput measurement");
        }
        std::printf("PASS packet scenario=%u name=%s phase=%u sent=%u replies=%u mismatches=%u fault=%02X latency_cycles=%u..%u elapsed_cycles=%llu\n",
                    scenario,packet_cases[scenario].name,phase,sent,replies,mismatches,unsigned(state[2]),minimum,maximum,
                    static_cast<unsigned long long>(elapsed));
        idle&=~16u; pins(idle); command(1); command(9);
        check(command(0x0f,{},1)[0]==0,"Cleanup did not flush receiver");
    }
    void run() {
        pins(4); pins(12); // Only ASIC reset of this entire experiment.
        load();
        run_case(0); run_case(0,7);
        for (unsigned i=1;i<=8;++i) run_case(i,0,i==8);
        run_case(10); // Command 2 is rejected by original program.
        load(true);  // Same bitstream; change command and integrity constant over SPI.
        run_case(9); run_case(11);
        load(); run_case(0); // Restore exact 59-word candidate, still without ASIC reset.
    }
};
}
void run_demo(Board &board) {
    check((board.sample()>>28)==10,"Packet fixture signature missing");
    auto began=board.microseconds(); auto first=board.sample(); board.delay(30000);
    auto last=board.sample(); auto elapsed=board.microseconds()-began;
    check(elapsed>0 && elapsed<60000,"Clock measurement interval invalid");
    auto ticks=((last>>16)-(first>>16))&0xfff;
    double mhz=ticks*1024.0/elapsed;
    check(mhz>=19.6 && mhz<=20.4,"Packet engine clock outside test range");
    std::printf("Measured packet engine clock %.3f MHz; 59-word programs, timeout=3000, bit_ticks=174\n",mhz);
    try { Host host(board); host.run(); } catch (...) { board.drive(4); throw; }
    board.drive(4);
    std::puts("PASS KV260 programmable CRC16 variable packet replies and recovery");
}
