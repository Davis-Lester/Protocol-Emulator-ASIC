#include "spi.hpp"
#include "packed_images.hpp"

#include <cstdio>
#include <stdexcept>

namespace {
void check(bool condition, const char *message) {
    if (!condition) throw std::runtime_error(message);
}

class Host : public SpiHost {
public:
    using SpiHost::SpiHost;

    void reset() {
        idle = 4;
        pins(idle);
        idle = 12;
        pins(idle);
        auto caps = command(0x0c, {}, 2);
        check(caps[0] == 1 && (caps[1] & 1),
              "Reset must expose v2 capability with v1 active");
        command(0x0d, {0, 10, 0xff, 0xff});
        caps = command(0x0c, {}, 2);
        check(caps[0] == 2 && (caps[1] & 1), "ISA v2 not selected");
    }

    void select_peer(bool swd, unsigned scenario) {
        idle = 12 | (swd ? 32u : 0u) | (scenario << 6);
        pins(idle);
        idle |= 16;
        pins(idle);
    }

    template <size_t N> void execute(const uint32_t (&words)[N], uint8_t expected_fault,
                                    uint8_t expected_rx) {
        static_assert(N > 0 && N <= 64);
        command(9);
        command(2, {uint8_t(N)});
        for (auto word : words)
            command(3, {uint8_t(word >> 16), uint8_t(word >> 8), uint8_t(word)});
        command(4);
        command(6);
        const auto start = io.microseconds();
        do {
            auto status = command(0, {}, 6);
            if (status[1] & 1) continue;
            check(status[0] == 2 && status[2] == expected_fault &&
                  bool(status[1] & 2) == bool(expected_fault) && status[5] == expected_rx,
                  "Unexpected v2 completion, fault or RX count");
            check(!(io.sample() & 0x80), "Terminal instruction left a pin driven");
            return;
        } while (io.microseconds() - start < 100000);
        throw std::runtime_error("Packed program timed out");
    }

    void serial_case(unsigned scenario, uint8_t fault, uint8_t expected_reply) {
        select_peer(false, scenario);
        execute(serial_reply, fault, 0);
        auto observation = io.sample();
        check((observation & 0x60) == 0x20, "Serial peer did not check a complete transaction");
        check(uint8_t(observation >> 8) == expected_reply, "Incorrect wire reply byte");
        std::printf("PASS new serial command/reply case %u\n", scenario);
    }

    void swd_case(unsigned scenario, uint8_t fault, uint8_t expected_rx) {
        select_peer(true, scenario);
        execute(packed_swd, fault, expected_rx);
        auto observation = io.sample();
        check((observation & 0x60) == 0x20 && uint8_t(observation >> 8) == 1,
              "SWD peer did not check exactly one complete transaction");
        if (!fault) check(command(0x0b, {4}, 4) == std::vector<uint8_t>{0x77, 0x14, 0xa0, 0x2b},
                          "Incorrect DPIDR bytes");
        std::printf("PASS packed SWD case %u, fault %02X\n", scenario, unsigned(fault));
    }
};
}

void run_demo(Board &board) {
    check(board.sample() >> 28 == 0xc, "Packed fixture signature missing");
    const auto start = board.microseconds();
    const auto first = board.sample();
    board.delay(30000);
    const auto last = board.sample();
    const auto elapsed = board.microseconds() - start;
    check(elapsed > 0 && elapsed <= 60000, "Invalid clock measurement interval");
    const auto ticks = ((last >> 16) - (first >> 16)) & 0xfff;
    const double mhz = ticks * 1024.0 / elapsed;
    std::printf("Measured engine clock %.3f MHz\n", mhz);
    check(mhz >= 19.6 && mhz <= 20.4, "Engine must run at 20 MHz");
    Host host(board);
    try {
        host.reset();
        host.swd_case(0, 0, 4);
        host.swd_case(2, 0x22, 0);
        host.swd_case(3, 0x24, 0);
        host.swd_case(4, 0x25, 4);
        host.serial_case(0, 0, 0x96);
        host.serial_case(1, 0, 0x69);
        host.serial_case(2, 0x31, 0);
        host.swd_case(0, 0, 4);
    } catch (...) {
        board.drive(4);
        throw;
    }
    board.drive(4);
    std::puts("PASS one KV260 bitstream: packed SWD, new serial program, packed SWD");
}
