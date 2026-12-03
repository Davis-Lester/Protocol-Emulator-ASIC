#include "spi.hpp"
#include "uart_images.hpp"
#include <algorithm>
#include <cstdio>

namespace {
constexpr uint8_t stop = 0x01, start = 0x06, write_tx = 0x07, clear = 0x09;
constexpr uint8_t burst_tx = 0x0a, configure_rx = 0x0e, status_rx = 0x0f, read_rx = 0x10;
constexpr uint8_t count_mask = 3, enabled = 4, framing_error = 8, overrun = 16;
constexpr unsigned bit_ticks = 6400, frame_us = 2240;

void check(bool condition, const char *message) {
    if (!condition) throw std::runtime_error(message);
}

class ProfileDemo : public SpiHost {
    template<size_t N>
    void load(const uint32_t (&words)[N]) {
        static_assert(N > 0 && N <= 64);
        command(clear);
        command(2, {static_cast<uint8_t>(N)});
        for (auto word : words)
            command(3, {uint8_t(word >> 16), uint8_t(word >> 8), uint8_t(word)});
        command(4);
        command(5, {0});
    }

    void arm(unsigned ticks, unsigned width, unsigned pin, bool idle_high) {
        const auto control = uint8_t((idle_high ? 0x80 : 0) | ((width - 1) << 4) | (pin << 1) | 1);
        command(configure_rx, {uint8_t(ticks >> 8), uint8_t(ticks), control});
        check(status() == enabled, "Timed RX was not armed with an empty FIFO");
    }

    uint8_t status() {
        const auto flags = command(status_rx, {}, 1)[0];
        check((flags & (enabled | framing_error)) == enabled, "Timed RX disabled or framing error");
        return flags;
    }

    uint8_t data_ready() {
        const auto began = io.microseconds();
        do {
            const auto flags = status();
            if (flags & count_mask) return flags;
        } while (io.microseconds() - began < 100000);
        throw std::runtime_error("Timed out waiting for timed RX data");
    }

    void read_expected(uint8_t expected) {
        const auto actual = command(read_rx, {}, 1)[0];
        if (actual != expected)
            throw std::runtime_error("Timed RX data mismatch, expected " + std::to_string(expected)
                                     + ", got " + std::to_string(actual));
    }

    void stop_and_check() {
        command(stop);
        check(command(status_rx, {}, 1)[0] == 0, "STOP did not clear timed RX");
    }

    static uint8_t pattern(unsigned index) {
        return uint8_t((index * 19 + index / 32 + 6) & 0x1f);
    }

    static uint8_t wire_data(unsigned index) {
        return uint8_t(~pattern(index));
    }

    void start_inverted_burst() {
        command(clear);
        arm(bit_ticks, 5, 1, false);
        command(burst_tx, {wire_data(0), wire_data(1), wire_data(2), wire_data(3)});
        command(start);
    }

public:
    explicit ProfileDemo(Board &board) : SpiHost(board) {
        pins(idle & ~8u);
        pins(idle);
    }

    void uart(bool check_peer) {
        idle |= 1u << 6;  // Route TX to P2 through the fixture mux.
        pins(idle);
        load(uart_fifo_tx);
        arm(174, 8, 2, true);
        command(burst_tx, {0x96, 0x53});
        command(start);
        io.delay(250);
        check(status() == (enabled | 2), "8N1 receive FIFO did not contain two good bytes");
        read_expected(0x96);
        read_expected(0x53);
        if (check_peer) {
            const auto peer = io.sample();
            check((peer & 0xff60) == 0x5320, "8N1 fixture monitor did not capture the final byte");
        }
        stop_and_check();
        std::puts(check_peer ? "PASS 8N1 P2 with UART fixture monitor" : "PASS restored 8N1 P2");
    }

    void inverted_stream() {
        idle &= ~(1u << 6);  // Leave P2 at replay idle. The data is on P1.
        pins(idle);
        load(uart_inverted_5n1_tx);
        start_inverted_burst();
        constexpr unsigned frames = 64;
        uint64_t first = 0, last = 0, longest_gap = 0;
        for (unsigned index = 0; index < frames; ++index) {
            check(!(data_ready() & overrun), "Overrun during inverted stream");
            read_expected(pattern(index));
            const auto received = io.microseconds();
            if (index == 0) first = received;
            else longest_gap = std::max(longest_gap, received - last);
            last = received;
            if (index + 4 < frames) command(write_tx, {wire_data(index + 4)});
        }
        check(status() == enabled, "Unexpected data or overrun after inverted stream");
        stop_and_check();
        check(last > first, "No measurable receive interval");
        std::printf("PASS inverted 5N1 P1: %u frames, %.2f frames/s, longest read gap %llu us\n",
                    frames, (frames - 1) * 1000000.0 / (last - first),
                    static_cast<unsigned long long>(longest_gap));
    }

    void pause_sweep() {
        uint64_t longest_pass = 0, shortest_overrun = UINT64_MAX;
        bool overran = false, passed = false;
        for (unsigned pause : {0u, frame_us, 3 * frame_us / 2, 2 * frame_us,
                               5 * frame_us / 2, 3 * frame_us, 7 * frame_us / 2}) {
            for (unsigned trial = 0; trial < 3; ++trial) {
                start_inverted_burst();
                check(data_ready() == (enabled | 1), "Pause probe did not start at the first frame");
                read_expected(pattern(0));
                const auto begin = io.microseconds();
                io.delay(pause);
                const auto actual = io.microseconds() - begin;
                unsigned received = 1;
                bool overflow = false;
                const auto resumed = io.microseconds();
                while (received < 4) {
                    const auto flags = status();
                    overflow |= (flags & overrun) != 0;
                    if (flags & count_mask) read_expected(pattern(received++));
                    else if (overflow) break;
                    check(io.microseconds() - resumed < 100000, "Pause probe did not finish");
                }
                check(received == (overflow ? 3u : 4u), "Unexpected frame count after pause");
                check(status() == (enabled | (overflow ? overrun : 0)), "Unexpected final pause status");
                stop_and_check();
                std::printf("Pause requested %u us, actual %llu us, %u/4 frames, %s\n",
                            pause, static_cast<unsigned long long>(actual), received,
                            overflow ? "overrun" : "pass");
                if (overflow) {
                    overran = true;
                    shortest_overrun = std::min(shortest_overrun, actual);
                } else {
                    passed = true;
                    longest_pass = std::max(longest_pass, actual);
                }
            }
        }
        check(passed && overran, "Pause sweep did not observe both pass and overrun");
        std::printf("PASS FIFO pause sweep: longest observed pass %llu us, shortest observed overrun %llu us\n",
                    static_cast<unsigned long long>(longest_pass),
                    static_cast<unsigned long long>(shortest_overrun));
    }
};
}

void run_demo(Board &board) {
    check((board.sample() >> 28) == 0xb, "KV260 UART fixture signature missing");
    try {
        ProfileDemo demo(board);
        demo.uart(true);
        demo.inverted_stream();
        demo.pause_sweep();
        demo.uart(false);
    } catch (...) {
        board.drive(4);
        throw;
    }
    board.drive(4);
    std::puts("PASS KV260 timed RX profile switch on one bitstream");
}
