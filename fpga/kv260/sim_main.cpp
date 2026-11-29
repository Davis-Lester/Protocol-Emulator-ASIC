#include "board.hpp"
#include "Vkv260_uart.h"
#include <cstdio>
#include <exception>

class SimBoard : public Board {
    Vkv260_uart dut;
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
    uint64_t microseconds() override { return cycles / 20; }
    void delay(unsigned us) override {
        for (unsigned i = 0; i < us * 20; ++i) tick();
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
