#include "spi.hpp"
#include "autonomous_images.hpp"
#include <cstdio>

namespace {
void check(bool value, const char *message) {
    if (!value) throw std::runtime_error(message);
}
class Host : public SpiHost {
public:
    using SpiHost::SpiHost;

    template<size_t N>
    void prepare(const uint32_t (&image)[N], unsigned scenario) {
        idle = 12 | (scenario << 6);
        pins(idle & ~8u);
        pins(idle);
        const auto caps = command(0x0c, {}, 2);
        check(caps[0] == 1 && (caps[1] & 3) == 3, "Autonomous capability missing");
        command(0x0d, {0,10,0xff,0xff});
        command(9);
        command(2, {uint8_t(N)});
        for (auto word : image)
            command(3, {uint8_t(word >> 16),uint8_t(word >> 8),uint8_t(word)});
        command(4);
        command(0x11, {1});
        command(0x0e, {0,174,0xf5});
        command(0x10, {}, 0, 3);
        command(6);
    }

    void launch() {
        idle |= 16;
        pins(idle);
    }

    void finish(uint8_t fault, unsigned replies, const char *name) {
        // No SPI transfers while the peer sends requests and checks responses.
        io.delay(10000);
        const auto observation = io.sample();
        check((observation & 0xc0) == 0x80, "Peer failed or did not finish");
        check(((observation >> 8) & 255) == replies, "Wrong independently checked reply count");
        const auto status = command(0, {}, 6);
        check(status[0] == 2 && status[2] == fault, "Unexpected engine fault");
        check(bool(status[1] & 1) == (fault == 0), "Unexpected engine running state");
        check(status[4] == 0 && status[5] == 0, "Unexpected legacy FIFO traffic");
        command(0x10, {}, 0, 3);
        command(1);
        check(command(0x0f, {}, 1)[0] == 0, "STOP did not flush and return ownership");
        std::printf("PASS autonomous %s, replies=%u fault=%02X\n", name, replies, unsigned(fault));
    }

    void run() {
        prepare(echo_reply, 0); launch(); finish(0, 3, "dynamic echo");
        prepare(fixed_reply, 1); launch(); finish(0, 3, "reloaded fixed reply");
        prepare(echo_reply, 2); launch(); finish(0x81, 0, "bad stop");
        prepare(timeout_reply, 3); launch(); finish(5, 0, "bounded timeout");
        prepare(overflow_reply, 4); launch(); finish(0x82, 0, "overflow");
        prepare(echo_reply, 0);
        launch();
        io.delay(20); // Reset interrupts the first request.
        pins(idle & ~8u);
        prepare(echo_reply, 0); launch(); finish(0, 3, "reset recovery");
        prepare(echo_reply, 0);
        idle |= 32; // Inject a sampled reply-bit error into the independent monitor.
        launch();
        io.delay(10000);
        check((io.sample() & 0xc0) == 0xc0, "Independent monitor missed the injected reply error");
        command(1);
        std::puts("PASS independent peer detected injected reply error");
    }
};
}
void run_demo(Board &board) {
    check((board.sample() >> 28) == 0xa, "Autonomous fixture signature missing");
    const auto began = board.microseconds();
    const auto first = board.sample();
    board.delay(30000);
    const auto last = board.sample();
    const auto elapsed = board.microseconds() - began;
    check(elapsed > 0 && elapsed < 60000, "Clock measurement interval invalid");
    const auto ticks = ((last >> 16) - (first >> 16)) & 0xfff;
    const auto mhz = ticks * 1024.0 / elapsed;
    check(mhz >= 19.6 && mhz <= 20.4, "Engine clock outside the 20 MHz test range");
    std::printf("Measured autonomous engine clock %.3f MHz\n", mhz);
    try {
        Host host(board);
        host.run();
    } catch (...) {
        board.drive(4);
        throw;
    }
    board.drive(4);
    std::puts("PASS KV260 autonomous timed RX command/reply");
}
