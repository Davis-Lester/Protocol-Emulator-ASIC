#define _FILE_OFFSET_BITS 64
#include "board.hpp"
#include <atomic>
#include <chrono>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <fcntl.h>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <system_error>
#include <sys/mman.h>
#include <thread>
#include <unistd.h>

namespace {
using Clock = std::chrono::steady_clock;

std::string read_text(const std::filesystem::path &path) {
    std::ifstream input(path);
    std::string value;
    if (!std::getline(input, value)) throw std::runtime_error("Cannot read " + path.string());
    const auto last = value.find_last_not_of(" \r\n\t");
    return last == std::string::npos ? "" : value.substr(0, last + 1);
}

void write_sysfs(const std::string &path, const std::string &value) {
    int fd = open(path.c_str(), O_WRONLY | O_CLOEXEC);
    if (fd < 0) throw std::system_error(errno, std::generic_category(), path);
    ssize_t count;
    do { count = write(fd, value.data(), value.size()); } while (count < 0 && errno == EINTR);
    const int error = errno;
    close(fd);
    if (count < 0) throw std::system_error(error, std::generic_category(), path);
    if (size_t(count) != value.size()) throw std::runtime_error("Short write to " + path);
}

void program_fpga() {
    const char *name = std::getenv("KV260_FIRMWARE_NAME");
    if (!name || !*name) throw std::runtime_error("Missing scheduler KV260_FIRMWARE_NAME");
    const std::filesystem::path relative(name);
    if (relative.is_absolute() || std::strpbrk(name, "\r\n"))
        throw std::runtime_error("Invalid scheduler firmware name");
    for (const auto &part : relative)
        if (part == "." || part == "..") throw std::runtime_error("Invalid firmware path component");
    std::puts("Programming scheduler-staged FPGA firmware");
    std::fflush(stdout);
    write_sysfs("/sys/class/fpga_manager/fpga0/flags", "0");
    write_sysfs("/sys/class/fpga_manager/fpga0/firmware", name);
    const auto state = read_text("/sys/class/fpga_manager/fpga0/state");
    if (state != "operating") throw std::runtime_error("FPGA manager state: " + state);
    std::puts("FPGA manager operating");
}

std::string find_uio() {
    std::string device;
    for (const auto &entry : std::filesystem::directory_iterator("/sys/class/uio")) {
        if (read_text(entry.path() / "name") != "kv260-mmio") continue;
        if (!device.empty()) throw std::runtime_error("Multiple kv260-mmio devices");
        const auto map = entry.path() / "maps/map0";
        if (std::stoull(read_text(map / "addr"), nullptr, 0) != 0xa0000000ULL ||
            std::stoull(read_text(map / "size"), nullptr, 0) < 4096 ||
            std::stoull(read_text(map / "offset"), nullptr, 0) != 0)
            throw std::runtime_error("Unexpected kv260-mmio map");
        device = "/dev/" + entry.path().filename().string();
    }
    if (device.empty()) throw std::runtime_error("No kv260-mmio UIO device");
    return device;
}

class LinuxBoard : public Board {
    volatile uint32_t *gpio;
public:
    explicit LinuxBoard(const char *device) {
        int fd = open(device, O_RDWR | O_SYNC);
        if (fd < 0) throw std::system_error(errno, std::generic_category(), device);
        void *p = mmap(nullptr, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd,
                       0);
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
        program_fpga();
        const auto device = find_uio();
        if (argc == 2 && device != argv[1])
            throw std::runtime_error("Requested UIO device does not match kv260-mmio");
        LinuxBoard board(device.c_str());
        run_demo(board);
    } catch (const std::exception &e) {
        std::fprintf(stderr, "FAIL: %s\n", e.what());
        return 1;
    }
}
