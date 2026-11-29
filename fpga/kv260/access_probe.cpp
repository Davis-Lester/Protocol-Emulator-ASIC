#include <cerrno>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#ifdef __linux__
#include <unistd.h>
#include <fcntl.h>
#include <sys/mman.h>
#endif

namespace fs = std::filesystem;

void show(const fs::path &path) {
    std::ifstream input(path);
    std::string line;
    if (std::getline(input, line)) std::cout << path << " = " << line << '\n';
}

void probe_open(const std::string &path) {
    // Test opening only. No register reads, writes or mappings are performed.
    auto file = std::fopen(path.c_str(), "r+");
    const int error = errno;
    std::cout << "open " << path << ": " << (file ? "OK" : std::strerror(error)) << '\n';
    if (file) std::fclose(file);
}

void list_class(const fs::path &path) {
    std::error_code error;
    fs::directory_iterator entries(path, error);
    if (error) {
        std::cout << path << ": " << error.message() << '\n';
        return;
    }
    unsigned count = 0;
    for (const auto &entry : entries) {
        ++count;
        std::cout << "Device " << entry.path().filename() << '\n';
        for (const auto &field : {"name", "label", "base", "ngpio", "dev"})
            show(entry.path() / field);
        probe_open("/dev/" + entry.path().filename().string());
        fs::directory_iterator maps(entry.path() / "maps", error);
        if (!error) {
            for (const auto &map : maps)
                for (const auto &field : {"name", "addr", "size", "offset"})
                    show(map.path() / field);
        }
        error.clear();
    }
    std::cout << path << " device count = " << count << '\n';
}

int main() {
    std::cout << "KV260 peripheral access diagnostic\n";
#ifdef __linux__
    std::cout << "UID=" << getuid() << " EUID=" << geteuid() << " GID=" << getgid() << '\n';
#endif
    std::ifstream status("/proc/self/status");
    std::string line;
    while (std::getline(status, line))
        if (line.rfind("Groups:", 0) == 0 || line.rfind("CapEff:", 0) == 0)
            std::cout << line << '\n';
    probe_open("/dev/mem");
    list_class("/sys/class/uio");
    list_class("/sys/class/gpio");
#ifdef __linux__
    // Restrict reads to the four GPIO registers in our known peripheral window.
    const std::string device = "/dev/uio4";
    std::error_code ec;
    std::cout << "Driver: " << fs::read_symlink("/sys/class/uio/uio4/device/driver", ec)
              << " (" << ec.message() << ")\n";
    int fd = open(device.c_str(), O_RDWR | O_SYNC);
    if (fd >= 0) {
        void *p = mmap(nullptr, 4096, PROT_READ, MAP_SHARED, fd, 0);
        close(fd);
        if (p == MAP_FAILED) std::cout << "mmap: " << std::strerror(errno) << '\n';
        else {
            auto regs = static_cast<volatile const unsigned *>(p);
            for (int i = 0; i < 5; ++i) {
                std::printf("Sample %d: %08X %08X %08X %08X\n", i,
                            regs[0], regs[1], regs[2], regs[3]);
                usleep(10000);
            }
            std::ifstream maps("/proc/self/maps");
            while (std::getline(maps, line))
                if (line.find("uio") != std::string::npos) std::cout << line << '\n';
            munmap(p, 4096);
        }
    }
#endif
    std::cout << "Diagnostic complete. Expected peripheral base 0xA0000000.\n";
}
