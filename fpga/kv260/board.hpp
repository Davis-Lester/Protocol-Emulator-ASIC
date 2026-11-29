#pragma once
#include <cstdint>

struct Board {
    virtual void drive(uint32_t control) = 0;
    virtual uint32_t sample() = 0;
    virtual uint64_t microseconds() = 0;
    virtual void delay(unsigned us) = 0;
    virtual ~Board() = default;
};

void run_demo(Board &board);
