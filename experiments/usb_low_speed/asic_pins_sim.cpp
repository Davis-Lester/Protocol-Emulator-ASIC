#include "Vtt_um_davis_lester_protocol_emulator.h"
#include <cstdint>

struct PinSimulation {
    VerilatedContext context;
    Vtt_um_davis_lester_protocol_emulator top{&context};
};

extern "C" {
PinSimulation* pins_create() {
    return new PinSimulation;
}

void pins_destroy(PinSimulation* sim) {
    sim->top.final();
    delete sim;
}

uint32_t pins_eval(PinSimulation* sim, uint64_t time, uint8_t clock, uint8_t reset_n,
                   uint8_t enable, uint8_t ui, uint8_t uio) {
    auto& top = sim->top;
    sim->context.time(time);
    top.clk = clock;
    top.rst_n = reset_n;
    top.ena = enable;
    top.ui_in = ui;
    top.uio_in = uio;
    top.eval();
    return (uint32_t(top.uo_out) << 16) | (uint32_t(top.uio_oe) << 8) | top.uio_out;
}
}
