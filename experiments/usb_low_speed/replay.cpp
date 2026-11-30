#include "Vusb_ls_device.h"

#include <cstdint>
#include <fstream>
#include <iostream>

enum class Operation : unsigned {
    Reset, Tick, CommitIn, TakeSetup, TakeOut
};

static void cycle(Vusb_ls_device& rtl) {
    rtl.clk = 1;
    rtl.eval();
    rtl.clk = 0;
    rtl.eval();
}

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: replay vectors.txt\n";
        return 2;
    }
    std::ifstream input(argv[1]);
    if (!input) {
        std::cerr << "cannot open vectors\n";
        return 2;
    }

    VerilatedContext context;
    context.threads(1);
    Vusb_ls_device rtl{&context};
    rtl.in_commit = rtl.setup_take = rtl.out_take = 0;
    rtl.control_stall = rtl.control_status_ready = 0;
    rtl.ep1_configure = rtl.ep1_enable = rtl.ep1_halt_update = rtl.ep1_halt = 0;
    unsigned op, line, expected, endpoint, length, address;
    unsigned rows = 0, cases = 0, replies = 0;
    std::uint64_t payload;
    while (input >> op >> line >> expected >> endpoint >> length >> address >> payload) {
        ++rows;
        rtl.clk = 0;
        rtl.rst_n = op != static_cast<unsigned>(Operation::Reset);
        rtl.line_in = line;
        rtl.address = address;
        rtl.in_endpoint = endpoint;
        rtl.in_length = length;
        rtl.in_payload = payload;
        rtl.eval();

        const auto operation = static_cast<Operation>(op);
        bool ok = true;
        if (operation == Operation::Reset) {
            ++cases;
        } else if (operation == Operation::CommitIn) {
            ok = rtl.in_ready == expected;
            rtl.in_commit = 1;
        } else if (operation == Operation::TakeSetup) {
            ok = rtl.setup_valid == expected && (!expected || rtl.setup_payload == payload);
            rtl.setup_take = 1;
        } else if (operation == Operation::TakeOut) {
            const auto mask = length == 8 ? UINT64_MAX
                : (std::uint64_t{1} << (8 * length)) - 1;
            ok = rtl.out_valid == expected
                && (!expected || (rtl.out_length == length && (rtl.out_payload & mask) == payload));
            rtl.out_take = 1;
        } else if (operation != Operation::Tick) {
            std::cerr << "unknown vector operation at row " << rows << '\n';
            return 2;
        }

        const bool was_driving = rtl.drive;
        cycle(rtl);
        if (operation == Operation::Tick) {
            ok = (rtl.drive ? rtl.line_out : 4U) == expected;
            if (rtl.drive && !was_driving)
                ++replies;
        } else {
            ok = ok && !rtl.drive;
        }
        rtl.in_commit = rtl.setup_take = rtl.out_take = 0;
        if (!ok) {
            std::cerr << "mismatch at vector row " << rows << ", case " << cases
                      << ", operation " << op << ", expected " << expected
                      << ", drive " << unsigned(rtl.drive)
                      << ", TX line " << unsigned(rtl.line_out) << '\n';
            return 1;
        }
    }
    if (!input.eof() || cases == 0 || replies == 0) {
        std::cerr << "incomplete vector replay\n";
        return 2;
    }
    rtl.final();
    std::cout << "PASS USB RTL replay: " << cases << " cases, "
              << replies << " replies, " << rows << " vectors\n";
}
