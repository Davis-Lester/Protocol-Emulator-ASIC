#include "spi.hpp"
#include "stress_images.hpp"
#include <cstdio>

namespace {
void check(bool ok, const char *message) { if (!ok) throw std::runtime_error(message); }
class Host : public SpiHost {
public:
    using SpiHost::SpiHost;
    void prepare(unsigned scenario, unsigned phase, bool reset) {
        idle = 12 | (scenario << 6) | (phase << 10);
        if (reset) pins(idle & ~8u);
        pins(idle); // Disable/reset peer only; ASIC remains out of reset on recovery.
        command(1);
        check(command(0x0f, {}, 1)[0] == 0, "STOP failed to release RX ownership");
        command(9);
        const auto caps = command(0x0c, {}, 2);
        check((caps[1] & 3) == 3, "Autonomous capability missing");
        command(0x0d, {0,10,0xff,0xff});
        command(2, {uint8_t(sizeof(stress_echo)/sizeof(*stress_echo))});
        for (auto word : stress_echo)
            command(3, {uint8_t(word >> 16),uint8_t(word >> 8),uint8_t(word)});
        command(4); command(0x11, {1}); command(0x0e, {0,174,0xf5}); command(6);
    }
    unsigned counter(unsigned page) {
        pins((idle & ~(3u << 14)) | (page << 14));
        return (io.sample() >> 8) & 0xffff;
    }
    void run_case(unsigned scenario, unsigned phase, bool reset = false, bool inject = false) {
        prepare(scenario, phase, reset);
        if (inject) idle |= 32;
        idle |= 16; pins(idle);
        // No SPI traffic while the independent FPGA peer sends and checks frames.
        const auto began = io.microseconds();
        while (!(io.sample() & 0x80) && io.microseconds() - began < 500000)
            io.delay(1000);
        const auto observation = io.sample();
        check(observation & 0x80, "Stress peer deadline expired");
        const unsigned sent = counter(1), replies = counter(2), mismatches = counter(3);
        pins(idle);
        const auto state = command(0, {}, 6);
        const auto fault = state[2];
        const unsigned target = scenario >= 8 ? 64 : scenario == 6 ? 1 : 2000;
        check(sent == target, "Wrong peer source count");
        if (scenario == 3) {
            check(fault == 0x82 && replies < sent, "Saturation did not produce overflow");
        } else if (scenario == 6) {
            check(fault == 0x81 && replies == 0, "Bad stop did not produce framing fault");
        } else {
            check(fault == 0 && (state[1] & 1), "Unexpected engine fault or halt");
            check(replies == target, "Missing stress replies");
            if (inject) check(mismatches > 0 && (observation & 0x40), "Checker missed injected errors");
            else check(mismatches == 0 && !(observation & 0x40), "Stress reply integrity failed");
        }
        std::printf("PASS stress scenario=%u phase=%u sent=%u replies=%u mismatches=%u fault=%02X reset=%u\n",
                    scenario,phase,sent,replies,mismatches,unsigned(fault),unsigned(reset));
        idle &= ~16u; pins(idle);
        command(1); command(9);
        check(command(0x0f, {}, 1)[0] == 0, "Cleanup did not flush receiver");
    }
    void run() {
        run_case(0,0,true);
        run_case(0,1); run_case(0,3); run_case(0,7);
        run_case(2,0);
        run_case(3,0); run_case(8,0);
        for (unsigned phase : {0u,3u,7u}) { run_case(4,phase); run_case(5,phase); }
        for (unsigned repeat = 0; repeat < 3; ++repeat) { run_case(6,repeat); run_case(8,repeat); }
        run_case(8,0,false,true); run_case(8,0);
    }
};
}
void run_demo(Board &board) {
    check((board.sample() >> 28) == 9, "Stress fixture signature missing");
    const auto began = board.microseconds();
    const auto first = board.sample(); board.delay(30000);
    const auto last = board.sample();
    const auto elapsed = board.microseconds() - began;
    check(elapsed > 0 && elapsed < 60000, "Clock measurement interval invalid");
    const auto ticks = ((last >> 16) - (first >> 16)) & 0xfff;
    const auto mhz = ticks * 1024.0 / elapsed;
    check(mhz >= 19.6 && mhz <= 20.4, "Engine clock outside test range");
    std::printf("Measured stress engine clock %.3f MHz\n",mhz);
    try { Host host(board); host.run(); }
    catch (...) { board.drive(4); throw; }
    board.drive(4);
    std::puts("PASS KV260 autonomous RX stress and recovery");
}
