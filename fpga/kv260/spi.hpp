#pragma once

#include "board.hpp"
#include <initializer_list>
#include <stdexcept>
#include <string>
#include <vector>

class SpiHost {
protected:
    Board &io;
    uint32_t idle = 12;  // Reset released, CS high, clock low.
    void pins(uint32_t value) {
        io.drive(value);
        io.delay(1);  // At least eight engine clocks at the supported rates.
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
    explicit SpiHost(Board &board) : io(board) {}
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
};
