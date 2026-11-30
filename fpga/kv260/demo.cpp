#include "board.hpp"
#include "uart_images.hpp"
#include <cstdio>
#include <initializer_list>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
void check(bool condition, const char *message) {
    if (!condition) throw std::runtime_error(message);
}

class Host {
    Board &io;
    uint32_t idle = 12;  // Reset released, CS high, clock low.
    void pins(uint32_t value) {
        io.drive(value);
        io.delay(1);  // At least 8 engine clocks at 20 MHz.
    }

    uint8_t exchange(uint8_t value) {
        uint8_t received = 0;
        for (int bit = 7; bit >= 0; --bit) {
            const auto low = (idle & ~4u) | (((value >> bit) & 1u) << 1);
            pins(low);
            pins(low | 1);
            received = (received << 1) | (io.sample() & 1);
            pins(low);
        }
        return received;
    }

public:
    explicit Host(Board &board) : io(board) {}
    std::vector<uint8_t> command(uint8_t op, std::initializer_list<uint8_t> data = {},
                                 unsigned count = 0, uint8_t expected_status = 0) {
        pins(idle & ~4u);
        exchange(op);
        exchange(static_cast<uint8_t>(data.size()));
        for (auto byte : data) exchange(byte);
        auto status = exchange(0);
        auto length = exchange(0);
        std::vector<uint8_t> response;
        if (status == 0 && length == count)
            for (unsigned i = 0; i < count; ++i) response.push_back(exchange(0));
        pins(idle);
        if (status != expected_status || length != count)
            throw std::runtime_error("SPI command " + std::to_string(op) + " returned status "
                + std::to_string(status) + ", length " + std::to_string(length));
        return response;
    }

    template<size_t N> void load(const uint32_t (&words)[N]) {
        static_assert(N > 0 && N <= 64);
        command(9);
        command(2, {static_cast<uint8_t>(N)});
        for (auto word : words)
            command(3, {uint8_t(word >> 16), uint8_t(word >> 8), uint8_t(word)});
        command(4);
        command(5, {0});
        command(6);
    }

    uint32_t wait_for(uint32_t mask) {
        const auto start = io.microseconds();
        do {
            auto s = io.sample();
            check(!(s & 0x44), "Engine fault or UART framing error");
            if ((s & mask) == mask) return s;
            io.delay(2);
        } while (io.microseconds() - start < 100000);
        throw std::runtime_error("Timed out waiting for status mask " + std::to_string(mask));
    }

    enum class Result { ok, wait, fault, parity };
    uint32_t read_bits(unsigned count) {
        uint32_t value = 0;
        for (unsigned bit = 0; bit < count; ++bit) {
            wait_for(16);
            command(7, {1});
            wait_for(8);
            const auto sample = command(8, {}, 1)[0];
            check(sample <= 1, "Invalid SWD sample");
            value |= uint32_t(sample) << bit;
        }
        return value;
    }

    Result read_id(bool select, uint32_t &id) {
        if (select) {
            load(swj_read);
            for (unsigned bit = 0; bit < 16; ++bit) {
                wait_for(16);
                command(7, {uint8_t((0xe79e >> bit) & 1)});
            }
        } else load(swd_read);
        auto ack = read_bits(3);
        Result result;
        if (ack == 2) result = Result::wait;
        else if (ack == 4) result = Result::fault;
        else {
            id = read_bits(32);
            auto parity = read_bits(1);
            check(ack == 1, "Unexpected SWD ACK");
            uint32_t bits = id;
            while (bits) {
                parity ^= 1;
                bits &= bits - 1;
            }
            result = parity ? Result::parity : Result::ok;
        }
        command(7, {0});
        const auto start = io.microseconds();
        while (io.sample() & 2) {
            check(io.microseconds() - start < 100000, "SWD HALT timeout");
        }
        return result;
    }

    void swd_case(unsigned scenario, Result expected, unsigned expected_attempts,
                  const char *name) {
        idle = 12 | 32 | (scenario << 6);
        pins(idle & ~8u);
        pins(idle);
        uint32_t id = 0;
        unsigned attempts = 0;
        Result result;
        do {
            result = read_id(attempts == 0, id);
            ++attempts;
        } while (result == Result::wait && attempts < 3);
        const auto state = io.sample();
        check((state & 0x3000) == 0x2000, "SWJ selection or SWD wire check failed");
        check(((state >> 8) & 15) == attempts, "Peer transaction count mismatch");
        check(!(state & 14), "SWD engine failed to halt cleanly");
        check(result == expected && attempts == expected_attempts, "SWD outcome mismatch");
        if (result == Result::ok) check(id == 0x2ba01477, "DPIDR mismatch");
        std::printf("SWD %s passed in %u attempt(s)", name, attempts);
        if (result == Result::ok) std::printf(" DPIDR=%08X", unsigned(id));
        std::puts("");
        idle = 12;
    }

    void fifo_burst() {
        pins(4);
        pins(idle);
        command(0x0a, {}, 0, 2);
        command(0x0a, {1, 2, 3, 4, 5}, 0, 2);
        command(0x0b, {0}, 0, 4);
        command(0x0b, {5}, 0, 4);
        command(0x0b, {1}, 0, 6);

        // Drop CS before the final data byte. STATUS must see an empty FIFO.
        pins(idle & ~4u);
        exchange(0x0a);
        exchange(4);
        exchange(0xde);
        exchange(0xad);
        exchange(0xbe);
        pins(idle);
        check(command(0, {}, 6)[4] == 0, "Partial TX burst committed");

        load(fifo_echo);
        command(0x0a, {0x96, 0x12, 0xff, 0x53});
        // Board host SPI is slower than this fixture's echo program.
        check(command(0, {}, 6)[5] == 4, "Incomplete four-byte echo");
        check(command(0x0b, {3}, 3) == std::vector<uint8_t>({0x96, 0x12, 0xff}),
              "Wrong RX burst order");

        // RX head now points to slot 3. This transaction wraps the FIFO.
        command(0x0a, {0x00, 0xa6, 0x4d});
        check(command(0, {}, 6)[5] == 4, "Incomplete wrapped echo");
        check(command(0x0b, {4}, 4) == std::vector<uint8_t>({0x53, 0x00, 0xa6, 0x4d}),
              "Wrong RX burst after wrap");

        command(0x0a, {0x32, 0xc7});
        pins(idle & ~4u);
        exchange(0x0b);
        exchange(1);
        exchange(1);
        check(exchange(0) == 0 && exchange(0) == 1, "Read burst rejected");
        pins(idle);  // Drop the unread response byte.
        check(command(8, {}, 1)[0] == 0xc7, "Interrupted read consumed wrong bytes");
        command(0x0b, {1}, 0, 6);
        command(1);
        check(command(0, {}, 6)[1] == 8, "Burst echo failed to stop cleanly");

        command(7, {0x77});
        command(0x0a, {1, 2, 3, 4}, 0, 5);
        check(command(0, {}, 6)[4] == 1, "Rejected TX burst altered FIFO");
        std::puts("PASS KV260 FIFO bursts");
    }

    void loopback(uint8_t byte) {
        pins(4);  // Assert engine and peer reset with CS high.
        pins(idle);
        auto status = command(0, {}, 6);
        check(status[0] == 1 && status[1] == 8 && status[4] == 0 && status[5] == 0,
              "Unexpected engine reset status");
        load(uart_fifo_tx);
        command(7, {byte});
        auto capture = wait_for(0x20);
        check(uint8_t(capture >> 8) == byte, "Peer captured the wrong UART byte");
        command(1);
        load(uart_rx);
        wait_for(2);
        io.delay(2);  // Allow RX to observe synchronized idle before the start bit.
        pins(idle | 16);
        pins(idle);
        wait_for(8);
        auto reply = command(8, {}, 1);
        check(reply[0] == byte, "Engine RX FIFO returned the wrong echo");
        command(1);
        status = command(0, {}, 6);
        check(status[1] == 8 && status[4] == 0 && status[5] == 0,
              "Engine did not stop with both FIFOs empty");
        std::printf("TX=%02X peer=%02X RX=%02X\n", unsigned(byte),
                    unsigned(uint8_t(capture >> 8)), unsigned(reply[0]));
    }
};

void check_clock(Board &board) {
    for (int attempt = 0; attempt < 3; ++attempt) {
        const auto start = board.microseconds();
        const auto first = board.sample();
        board.delay(30000);
        const auto last = board.sample();
        const auto elapsed = board.microseconds() - start;
        if (!elapsed || elapsed > 60000) continue;  // Avoid ambiguous counter wrap.
        const auto ticks = ((last >> 16) - (first >> 16)) & 0xfff;
        const double mhz = ticks * 1024.0 / elapsed;
        std::printf("Measured engine clock %.3f MHz\n", mhz);
        check(mhz >= 19.6 && mhz <= 20.4, "Check the deployed PL clock configuration");
        return;
    }
    throw std::runtime_error("Could not time the PL clock counter");
}
}

void run_demo(Board &board) {
    check((board.sample() >> 28) == 0xb, "KV260 fixture signature missing");
    check_clock(board);
    Host host(board);
    try {
        host.fifo_burst();
        for (uint8_t byte : {0x96, 0x00, 0xff, 0x53}) host.loopback(byte);
        std::puts("PASS KV260 UART loopback");
        host.swd_case(0, Host::Result::ok, 1, "OK");
        host.swd_case(1, Host::Result::ok, 2, "WAIT then OK");
        host.swd_case(2, Host::Result::wait, 3, "WAIT exhausted");
        host.swd_case(3, Host::Result::fault, 1, "FAULT");
        host.swd_case(4, Host::Result::parity, 1, "bad parity");
        host.loopback(0xa6);
    } catch (...) {
        board.drive(4);
        throw;
    }
    board.drive(4);
    std::puts("PASS KV260 UART/SWD/UART");
}
