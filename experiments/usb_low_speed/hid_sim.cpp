#include "Vusb_ls_device.h"

#include <cstdint>

struct HidInputs {
    std::uint64_t in_payload;
    std::uint8_t line, address, in_endpoint, in_length, in_commit;
    std::uint8_t setup_take, out_take, control_stall, control_status_ready;
    std::uint8_t ep1_configure, ep1_enable, ep1_halt_update, ep1_halt;
};

struct HidOutputs {
    std::uint64_t setup_payload, out_payload;
    std::uint8_t drive, line, bus_reset, setup_valid, out_valid, out_length;
    std::uint8_t in_available, in_acked, in_accepted;
};

class HidSimulation {
    VerilatedContext context;
    Vusb_ls_device rtl;

    static VerilatedContext* single_thread(VerilatedContext& context) {
        context.threads(1);
        return &context;
    }

public:
    HidSimulation() : rtl(single_thread(context)) {
        HidOutputs ignored{};
        rtl.rst_n = 0;
        step(HidInputs{}, ignored);
        rtl.rst_n = 1;
    }

    ~HidSimulation() {
        rtl.final();
    }

    void step(const HidInputs& input, HidOutputs& output) {
        rtl.clk = 0;
        rtl.line_in = input.line;
        rtl.address = input.address;
        rtl.in_payload = input.in_payload;
        rtl.in_endpoint = input.in_endpoint;
        rtl.in_length = input.in_length;
        rtl.in_commit = input.in_commit;
        rtl.setup_take = input.setup_take;
        rtl.out_take = input.out_take;
        rtl.control_stall = input.control_stall;
        rtl.control_status_ready = input.control_status_ready;
        rtl.ep1_configure = input.ep1_configure;
        rtl.ep1_enable = input.ep1_enable;
        rtl.ep1_halt_update = input.ep1_halt_update;
        rtl.ep1_halt = input.ep1_halt;
        rtl.eval();

        output.in_accepted = rtl.in_commit && rtl.in_ready && rtl.rst_n && !rtl.bus_reset;
        rtl.clk = 1;
        rtl.eval();
        output.setup_payload = rtl.setup_payload;
        output.out_payload = rtl.out_payload;
        output.drive = rtl.drive;
        output.line = rtl.line_out;
        output.bus_reset = rtl.bus_reset;
        output.setup_valid = rtl.setup_valid;
        output.out_valid = rtl.out_valid;
        output.out_length = rtl.out_length;
        output.in_available = rtl.in_available;
        output.in_acked = rtl.in_acked;
    }
};

#ifdef _WIN32
#define HID_SIM_EXPORT __declspec(dllexport)
#else
#define HID_SIM_EXPORT
#endif

extern "C" {
HID_SIM_EXPORT HidSimulation* hid_create() {
    return new HidSimulation;
}

HID_SIM_EXPORT void hid_step(HidSimulation* simulation, const HidInputs* input, HidOutputs* output) {
    simulation->step(*input, *output);
}

HID_SIM_EXPORT void hid_destroy(HidSimulation* simulation) {
    delete simulation;
}
}
