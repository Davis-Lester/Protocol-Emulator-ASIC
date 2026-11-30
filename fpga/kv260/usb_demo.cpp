#include "board.hpp"
#include <cstdio>
#include <stdexcept>

namespace {
void replay(Board& board, bool inject_error) {
    constexpr unsigned passed = 1u << 16, failed = 1u << 17;
    board.drive(0);
    board.delay(5);
    if (board.sample() != 0xd6000000u)
        throw std::runtime_error("USB fixture signature or reset failed");
    board.drive(inject_error ? 3 : 1);
    const auto start = board.microseconds();
    while (board.microseconds() - start < 500000) {
        const auto status = board.sample();
        if ((status >> 24) != 0xd6)
            throw std::runtime_error("USB fixture signature changed");
        if (status & (passed | failed)) {
            const unsigned index = status & 0xffff;
            const unsigned expected = (status >> 18) & 7;
            const unsigned actual = (status >> 21) & 7;
            if (inject_error && (status & failed) && expected <= 1 && actual == (expected ^ 1u)) {
                std::printf("Monitor detected injected line error at ROM word %u\n", index);
                return;
            }
            if (!inject_error && (status & passed) && index > 0) {
                std::printf("Checked USB host trace through ROM word %u\n", index);
                return;
            }
            std::printf("USB monitor status %08X word %u expected %u actual %u\n",
                        unsigned(status), index, expected, actual);
            throw std::runtime_error("Unexpected USB monitor result");
        }
        board.delay(50);
    }
    throw std::runtime_error("USB fixture timed out");
}
}

void run_demo(Board& board) {
    board.drive(4);
    const auto start = board.microseconds();
    const auto before = board.sample();
    board.delay(10000);
    const auto elapsed = board.sample() - before;
    const auto duration = board.microseconds() - start;
    if (!duration) throw std::runtime_error("Clock measurement failed");
    const double mhz = double(elapsed) / duration;
    std::printf("Measured USB engine clock %.3f MHz\n", mhz);
    if (mhz < 23.5 || mhz > 24.5) throw std::runtime_error("Expected 24 MHz");
    replay(board, true);
    replay(board, false);
    board.drive(0);
    std::puts("PASS KV260 internal USB low-speed HID enumeration and reports");
}
