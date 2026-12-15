#include "board.hpp"
#ifdef KV260_PACKET
#include "Vkv260_packet.h"
using Fixture = Vkv260_packet;
constexpr unsigned fixture_mhz = 20;
#elif defined(KV260_STRESS)
#include "Vkv260_stress.h"
using Fixture = Vkv260_stress;
constexpr unsigned fixture_mhz = 20;
#elif defined(KV260_AUTONOMOUS)
#include "Vkv260_autonomous.h"
using Fixture = Vkv260_autonomous;
constexpr unsigned fixture_mhz = 20;
#elif defined(KV260_USB)
#include "Vkv260_usb.h"
using Fixture = Vkv260_usb;
constexpr unsigned fixture_mhz = 24;
#elif defined(KV260_RMII)
#include "Vkv260_rmii.h"
using Fixture = Vkv260_rmii;
constexpr unsigned fixture_mhz = 50;
#elif defined(KV260_PACKED)
#include "Vkv260_packed.h"
using Fixture = Vkv260_packed;
constexpr unsigned fixture_mhz = 20;
#else
#include "Vkv260_uart.h"
using Fixture = Vkv260_uart;
constexpr unsigned fixture_mhz = 20;
#endif
#include <cstdio>
#include <exception>

class SimBoard : public Board {
    Fixture dut;
    uint64_t cycles = 0;
    void tick() {
        dut.clk = 0; dut.eval();
        dut.clk = 1; dut.eval();
        ++cycles;
    }
public:
    SimBoard() {
        dut.control = 4;
        dut.resetn = 0;
        tick(); tick();
        dut.resetn = 1;
        tick();
    }
    void drive(uint32_t value) override { dut.control = value; tick(); }
    uint32_t sample() override { tick(); return dut.observation; }
    uint64_t microseconds() override { return cycles / fixture_mhz; }
    void delay(unsigned us) override {
        for (unsigned i = 0; i < us * fixture_mhz; ++i) tick();
    }
};

int main() {
    try {
        SimBoard board;
        run_demo(board);
    } catch (const std::exception &e) {
        std::fprintf(stderr, "FAIL: %s\n", e.what());
        return 1;
    }
}
