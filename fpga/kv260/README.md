# KV260 UART loopback

One frozen emulator sends a byte using its FIFO UART program. A separate 8N1 receiver captures it. The Arm application then loads the UART receive program over the same SPI interface, triggers the peer to replay its captured byte, and compares FIFO readback. The FPGA stays configured throughout. The four patterns are 96, 00, FF and 53 (hex). The internal peer exercises logic on the board without external wiring.

On the ECE development server, extract the source archive, source `/apps/reconfig/enable`, and run `bash fpga/kv260/build.sh` from its root. Use UF's Vivado 2025.2.1 with KV260 board support and the AArch64 Linux compiler. If the compiler has another name, set CXX to its path. Each build creates a fresh directory under runs with the log, timing and utilization reports, and the two scheduler inputs. The script prints the transfer command on success.

On the headnode run `kv-submit -s ./protocol_demo -b ./protocol_demo.bin` from the directory holding those files. The application expects the course system to allow mapping the AXI GPIO at physical address 0xA0000000 through /dev/mem. If the administrator provides a UIO mapping for that peripheral, pass its device path after `--` instead. The processing system must supply a 100 MHz PL clock. The clock wizard derives 20 MHz, which the application measures before sending SPI commands.

Success requires all four peer captures and engine readbacks to agree, both FIFOs to empty, and the program to print `PASS KV260 UART loopback`. The Verilator test uses the same C++ transaction code at the AXI GPIO channel boundary. Local simulation excludes the vendor IP, Linux memory mapping, and board clock setup.

[UF board project](https://eel5721-reconfigurable-computing.github.io/documentation/software/vivado/vivado-kv260-project.html) · [UF scheduler](https://eel5721-reconfigurable-computing.github.io/documentation/kv260-cluster-headnode/kv260-cluster-headnode.html)
