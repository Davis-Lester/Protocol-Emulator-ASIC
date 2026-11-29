#define _FILE_OFFSET_BITS 64
#include "board.hpp"
#include <atomic>
#include <chrono>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <stdexcept>
#include <string>
#include <system_error>
#include <sys/mman.h>
#include <thread>
#include <unistd.h>

namespace {
using Clock = std::chrono::steady_clock;
class LinuxBoard : public Board {
    volatile uint32_t *gpio;
public:
    explicit LinuxBoard(const char *device) {
        bool physical = std::strcmp(device, "/dev/mem") == 0;
        int fd = open(device, O_RDWR | O_SYNC);
        if (fd < 0) throw std::system_error(errno, std::generic_category(), device);
        void *p = mmap(nullptr, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd,
                       physical ? 0xa0000000LL : 0);
        int err = errno;
        close(fd);
        if (p == MAP_FAILED) throw std::system_error(err, std::generic_category(), "mmap AXI GPIO");
        gpio = static_cast<volatile uint32_t *>(p);
        std::printf("Mapped %s. GPIO DATA=%08X TRI=%08X DATA2=%08X TRI2=%08X\n",
                    device, unsigned(gpio[0]), unsigned(gpio[1]),
                    unsigned(gpio[2]), unsigned(gpio[3]));
        std::fflush(stdout);
    }
    ~LinuxBoard() override { munmap(const_cast<uint32_t *>(gpio), 4096); }
    void drive(uint32_t value) override {
        gpio[0] = value;
        std::atomic_thread_fence(std::memory_order_seq_cst);
        (void)gpio[2];  // Complete MMIO before timing the next SPI edge.
    }
    uint32_t sample() override { return gpio[2]; }
    uint64_t microseconds() override {
        return std::chrono::duration_cast<std::chrono::microseconds>(
                   Clock::now().time_since_epoch()).count();
    }
    void delay(unsigned us) override {
        auto duration = std::chrono::microseconds(us);
        if (us >= 1000) std::this_thread::sleep_for(duration);
        else {
            const auto end = Clock::now() + duration;
            while (Clock::now() < end) {}
        }
    }
};
}

int main(int argc, char **argv) {
    if (argc > 2 || (argc == 2 && std::strncmp(argv[1], "/dev/uio", 8) != 0)) {
        std::fprintf(stderr, "Usage: protocol_demo [/dev/uioN]\n");
        return 2;
    }
    try {
        LinuxBoard board(argc == 2 ? argv[1] : "/dev/mem");
        run_demo(board);
    } catch (const std::exception &e) {
        std::fprintf(stderr, "FAIL: %s\n", e.what());
        return 1;
    }
}
