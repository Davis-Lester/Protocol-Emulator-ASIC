#include "Vrmii_mac.h"

#include <cstdint>
#include <fstream>
#include <iostream>

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "Usage: rmii_replay <vectors.txt>\n";
        return 2;
    }
    std::ifstream vectors(argv[1]);
    if (!vectors) {
        std::cerr << "Could not open vectors\n";
        return 2;
    }
    Vrmii_mac dut;
    std::uint32_t in, expected;
    unsigned cycle = 0;
    while (vectors >> std::hex >> in >> expected) {
        dut.clk = 0;
        dut.rst_n = in & 1;
        dut.rx_dv = (in >> 1) & 1;
        dut.rxd = (in >> 2) & 3;
        dut.rx_er = (in >> 4) & 1;
        dut.tx_write = (in >> 5) & 1;
        dut.tx_data = (in >> 6) & 255;
        dut.tx_commit = (in >> 14) & 1;
        dut.tx_abort = (in >> 15) & 1;
        dut.rx_release = (in >> 16) & 1;
        dut.rx_index = (in >> 17) & 127;
        dut.eval();
        dut.clk = 1;
        dut.eval();
        const std::uint32_t actual = dut.tx_en | (dut.txd << 1) | (dut.tx_ready << 3)
            | (dut.tx_busy << 4) | (dut.tx_done << 5) | (dut.tx_commit_error << 6)
            | (dut.rx_pending << 7) | (dut.rx_length << 8) | (dut.rx_data << 15)
            | (dut.rx_drop << 23);
        if (actual != expected) {
            std::cerr << "Mismatch at cycle " << cycle << " input 0x" << std::hex << in
                      << " expected 0x" << expected << " got 0x" << actual << '\n';
            return 1;
        }
        ++cycle;
    }
    dut.final();
    if (!vectors.eof() || cycle == 0) {
        std::cerr << "Invalid or empty vector file\n";
        return 2;
    }
    std::cout << "PASS RMII RTL against reference for " << cycle << " clocks\n";
}
