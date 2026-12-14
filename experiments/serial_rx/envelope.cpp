#include "Venvelope_top.h"
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

constexpr int bit_quarters=174*4;
constexpr int frame_quarters=10*bit_quarters;

struct Case {
    std::string name;
    int period, gap, phase, frames;
    bool bad_stop=false, glitch=false, random_gap=false;
    bool all_bytes=true;
};
struct Segment { int64_t end; bool level; };
struct Result {
    int replies=0, mismatches=0, max_fifo=0, overlaps=0, fault=0, flags=0;
    int64_t max_latency=0;
    int64_t reply_span=0;
    bool passed=false, recovered=false;
};

class Bench {
    Venvelope_top dut;
    void cycle() {
        dut.clk=0; dut.eval(); dut.clk=1; dut.eval(); dut.clk=0; dut.eval();
    }
    void command(unsigned op, unsigned size=0, unsigned payload=0) {
        dut.command=op; dut.length=size; dut.payload=payload; dut.request=1;
        dut.eval();
        if ((dut.response >> 56) != 0) throw std::runtime_error("setup command rejected");
        cycle(); dut.request=0; dut.eval();
    }
public:
    void setup(const std::vector<unsigned>& program, bool reset) {
        dut.clk=0; dut.request=0; dut.pin_in=4;
        if(reset) {
            dut.rst_n=0; dut.eval(); cycle();
            dut.rst_n=1;
        }
        cycle(); cycle(); cycle();
        command(13,4,(10<<16)|64);
        command(2,1,program.size());
        for (auto word:program) command(3,3,word);
        command(4);
        command(0x11,1,1);
        command(0x0e,3,(174<<8)|0xf5);
        for(int i=0;i<10;++i) cycle();
        command(6);
    }

    Result run(const Case& test, const std::vector<unsigned>& program, bool reset=true) {
        auto image=program;
        if(test.all_bytes) image[3]=0x500006; // Software-only unconditional branch to MOV_RX_TX.
        setup(image,reset);
        std::vector<Segment> wire;
        std::vector<int64_t> starts;
        std::vector<unsigned> expected;
        int64_t end=0;
        auto add=[&](int duration,bool level) { end+=duration; wire.push_back({end,level}); };
        add(40+test.phase,true);
        if(test.glitch) { add(100,false); add(1000,true); }
        uint32_t random=0x12345678;
        for(int i=0;i<test.frames;++i) {
            random=1664525*random+1013904223;
            const unsigned value=i%16==0 ? 0xa5 : i%16==1 ? 0 : i%16==2 ? 255 :
                                 i%16==3 ? 0x55 : i%16==4 ? 0xaa : (random >> 24);
            starts.push_back(end);
            expected.push_back(test.all_bytes ? value : value==0xa5 ? 0xa5 : 0xee);
            add(test.period,false);
            for(int bit=0;bit<8;++bit) add(test.period,(value>>bit)&1);
            add(test.period,!test.bad_stop);
            add(test.gap+(test.random_gap ? int(random%2001) : 0),true);
        }
        add(frame_quarters*5,true);
        Result result;
        size_t segment=0, sample_index=0;
        int slot=-1;
        int64_t sample_at=0;
        int64_t first_reply=-1;
        unsigned received=0;
        for(int64_t q=0;q<end;++q) {
            while(q>=wire[segment].end) ++segment;
            dut.pin_in=wire[segment].level ? 4 : 0;
            dut.clk=(q%4)>=2;
            dut.eval();
            result.max_fifo=std::max(result.max_fifo,int(dut.receive_flags&3));
            const bool tx=(dut.pin_oe&2) ? (dut.pin_out&2)!=0 : true;
            if(slot<0 && !tx) {
                slot=0; received=0; sample_at=q+bit_quarters/2;
                if(sample_index<starts.size()) {
                    result.max_latency=std::max(result.max_latency,q-starts[sample_index]);
                    // Count requests starting during the preceding reply.
                    if(sample_index+1<starts.size() && starts[sample_index+1]<q+frame_quarters)
                        ++result.overlaps;
                }
            }
            if(slot>=0 && q==sample_at) {
                if(!(dut.pin_oe&2)) ++result.mismatches;
                if(slot==0 && tx) ++result.mismatches;
                if(slot>0 && slot<9) received |= unsigned(tx)<<(slot-1);
                if(slot==9) {
                    if(!tx || sample_index>=expected.size() || received!=expected[sample_index])
                        ++result.mismatches;
                    ++sample_index; ++result.replies; slot=-1;
                    if(first_reply<0) first_reply=q;
                    result.reply_span=q-first_reply;
                } else { ++slot; sample_at+=bit_quarters; }
            }
            if(dut.pin_oe&0xfd) ++result.mismatches;
        }
        result.fault=dut.fault_code;
        result.flags=dut.receive_flags;
        result.passed=result.replies==test.frames && result.mismatches==0 &&
                      result.fault==0 && (result.flags&0x1b)==0;
        command(1);
        command(9);
        result.recovered=dut.receive_flags==0 && dut.fault_code==0 && dut.pin_oe==0;
        return result;
    }
};

int main(int argc,char**argv) {
    try {
        if(argc!=3) throw std::runtime_error("usage: envelope image.hex results.csv");
        std::ifstream input(argv[1]);
        std::vector<unsigned> program;
        unsigned word;
        while(input>>std::hex>>word) program.push_back(word);
        if(program.size()!=16) throw std::runtime_error("invalid reply program");
        std::ofstream csv(argv[2]);
        csv<<"case,period_quarters,gap_quarters,phase_quarters,frames,replies,mismatches,max_fifo,overlaps,fault,flags,max_start_to_reply_quarters,reply_span_quarters,passed,cleanup\n";
        std::vector<Case> cases;
        for(int phase:{0,1,2,3,349})
            cases.push_back({"sustained",696,100,phase,2000});
        for(int period:{654,668,675,682,689,696,703,710,717,724,738})
            for(int phase:{0,1,2,3})
                cases.push_back({"offset",period,800,phase,256});
        for(int gap:{0,4,12,20,28,40,60,100})
            cases.push_back({"saturation",696,gap,1,2000});
        cases.push_back({"bursty",682,0,3,2000,false,false,true});
        cases.push_back({"false_start",696,100,3,256,false,true});
        cases.push_back({"bad_stop",696,800,1,1,true});
        cases.push_back({"overload",600,0,1,2000});
        cases.push_back({"conditional",696,100,1,2000,false,false,false,false});
        Bench bench;
        for(const auto& test:cases) {
            const auto r=bench.run(test,program);
            csv<<test.name<<','<<test.period<<','<<test.gap<<','<<test.phase<<','<<test.frames<<','
               <<r.replies<<','<<r.mismatches<<','<<r.max_fifo<<','<<r.overlaps<<','<<r.fault<<','
               <<r.flags<<','<<r.max_latency<<','<<r.reply_span<<','<<r.passed<<','<<r.recovered<<'\n';
            csv.flush();
            std::printf("%s period=%d gap=%d phase=%d replies=%d/%d fault=%02X fifo=%d %s\n",
                test.name.c_str(),test.period,test.gap,test.phase,r.replies,test.frames,
                r.fault,r.max_fifo,r.passed?"PASS":"LIMIT");
            if(!r.recovered) throw std::runtime_error("STOP/CLEAR cleanup failed");
            if((test.name=="sustained" || test.name=="false_start" || test.name=="conditional") && !r.passed)
                throw std::runtime_error("Required nominal traffic failed");
            if(test.bad_stop && r.fault!=0x81) throw std::runtime_error("Bad stop did not produce framing fault");
            // Require a clean request/reply run after every failed workload.
            if(!r.passed) {
                const Case recovery{"recovery",696,800,1,16};
                const auto recovered=bench.run(recovery,program,false);
                if(!recovered.passed) throw std::runtime_error("clean traffic failed after recovery");
            }
        }
        std::puts("PASS envelope sweep completed with recovery checks");
    } catch(const std::exception& e) {
        std::fprintf(stderr,"FAIL: %s\n",e.what());
        return 1;
    }
}
