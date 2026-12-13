#include "board.hpp"
#include "spi.hpp"

#include <cstdio>
#include <stdexcept>
#include <vector>

namespace {
constexpr uint32_t reset_released = 1u << 3, rmii_mode = 1u << 4;
constexpr uint32_t start_peer = 1u << 5, corrupt_fcs = 1u << 6, wait_for_tx = 1u << 7;
constexpr uint32_t clock_page = 1u << 8, pause_rx = 1u << 9;
constexpr uint32_t signature = 0xe8000000;
constexpr uint32_t rx_pending = 1u << 1, rx_dv = 1u << 2, tx_pass = 1u << 3;
constexpr uint32_t tx_fail = 1u << 4, mode_active = 1u << 5, oe_error = 1u << 6;
constexpr uint32_t overlapped = 1u << 8;
constexpr uint8_t status_op = 0x60, write_op = 0x61, commit_op = 0x62;
constexpr uint8_t abort_op = 0x63, read_op = 0x64, seek_op = 0x65, release_op = 0x66;

void check(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

class EthernetDemo : public SpiHost {
    uint32_t observe() {
        const auto value = io.sample();
        check((value >> 24) == (signature >> 24), "RMII fixture signature missing");
        check(!(value & tx_fail), "RMII peer detected an incorrect TX dibit or duration");
        check(!(value & oe_error), "Incorrect RMII pin direction");
        return value;
    }

    void wait_for(uint32_t mask, bool high = true) {
        const auto start = io.microseconds();
        do {
            if ((observe() & mask) == (high ? mask : 0)) return;
            io.delay(1);
        } while (io.microseconds() - start < 100000);
        throw std::runtime_error("Timed out waiting for RMII GPIO status " + std::to_string(mask));
    }

    void reset(bool ethernet) {
        idle = reset_released | 4u | (ethernet ? rmii_mode : 0u);
        pins(idle & ~reset_released);
        check(!(observe() & (mode_active | rx_pending | rx_dv | tx_pass | overlapped)),
              "Reset left an active RMII transfer");
        pins(idle);
        wait_for(mode_active, ethernet);
    }

    void trigger_peer(uint32_t options = 0) {
        pins(idle | start_peer | options);
        pins(idle | options);
    }

    void finish_peer() {
        wait_for(rx_dv, false);
        io.delay(1); // Let the registered PHY inputs and drop status settle.
    }

    void check_rx() {
        const auto state = command(status_op, {}, 5);
        check((state[0] & 8) && state[3] == 60, "Expected a validated 60-byte RX frame");
        command(seek_op, {59});
        check(command(read_op, {}, 1).front() == (59 ^ 0x5a), "Incorrect RX seek result");
        command(seek_op, {0});
        for (unsigned index = 0; index < 60; ++index)
            check(command(read_op, {}, 1).front() == (index ^ 0x5a), "Incorrect RX byte");
        command(read_op, {}, 0, 3);
        command(release_op);
        check(!(command(status_op, {}, 5).front() & 8), "RX release did not free slot");
    }

public:
    explicit EthernetDemo(Board& board) : SpiHost(board) {}

    void run() {
        pins(clock_page | 4u);
        const auto start = io.microseconds();
        const auto before = io.sample();
        io.delay(10000);
        const auto elapsed = io.sample() - before;
        const auto duration = io.microseconds() - start;
        check(duration != 0, "Clock measurement failed");
        const double mhz = double(elapsed) / duration;
        std::printf("Measured RMII reference clock %.3f MHz\n", mhz);
        check(mhz >= 49.0 && mhz <= 51.0, "Expected a 50 MHz fixture clock");

        reset(true);
        command(commit_op, {}, 0, 3);
        command(write_op, {0xaa, 0xbb});
        check(command(status_op, {}, 5)[2] == 2, "TX staging count incorrect");
        command(abort_op);
        check(command(status_op, {}, 5)[2] == 0, "TX abort did not clear staging");

        for (unsigned index = 0; index < 124; index += 4)
            command(write_op, {uint8_t(32 + index), uint8_t(33 + index),
                               uint8_t(34 + index), uint8_t(35 + index)});
        command(write_op, {0xff}, 0, 5);
        idle |= wait_for_tx;
        trigger_peer();
        command(commit_op);
        wait_for(tx_pass | rx_pending | overlapped);
        idle &= ~wait_for_tx;
        pins(idle);
        check(command(status_op, {}, 5)[0] == 13, "TX completion or RX pending flags incorrect");

        trigger_peer();
        finish_peer();
        check(command(status_op, {}, 5)[1] == 1, "Occupied RX slot did not report a drop");
        check_rx();
        std::puts("PASS RMII full-duplex frame, RX ownership and SPI readback");

        trigger_peer(corrupt_fcs);
        finish_peer();
        const auto rejected = command(status_op, {}, 5);
        check(!(rejected[0] & 8) && rejected[1] == 7, "Corrupt FCS was not rejected");
        trigger_peer();
        wait_for(rx_pending);
        check_rx();
        std::puts("PASS RMII corrupt FCS rejection and recovery");

        // Hold the first PHY dibit so Linux scheduling cannot miss the reset window.
        trigger_peer(pause_rx);
        wait_for(rx_dv);
        reset(true);
        const auto cleared = command(status_op, {}, 5);
        check(cleared == std::vector<uint8_t>{1, 0, 0, 0, 0}, "Reset did not clear RMII state");
        trigger_peer();
        wait_for(rx_pending);
        check_rx();

        std::puts("PASS RMII reset during RX and recovery");

        reset(false);
        check(command(0, {}, 6).front() == 1, "Engine status version incorrect");
        command(status_op, {}, 0, 1);
        reset(true);
        check(command(status_op, {}, 5).front() == 1, "RMII mode did not reinitialize");
        pins(idle & ~reset_released);
        std::puts("PASS KV260 internal Ethernet RMII/SPI");
    }
};
}

void run_demo(Board& board) {
    EthernetDemo(board).run();
}
