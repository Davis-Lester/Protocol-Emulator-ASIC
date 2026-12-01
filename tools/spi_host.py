"""Host SPI command framing shared by the engine and USB mode."""


def command(exchange, op, data=b"", read=0):
    request = bytes((op, len(data))) + data
    frame = request + bytes(2 + read)
    samples = exchange(frame)
    if len(samples) != len(frame):
        raise OSError("Short SPI frame")
    status, length = samples[len(request):len(request) + 2]
    if status:
        raise OSError(f"Engine SPI command {op:#04x} returned status {status}")
    if length != read:
        raise OSError(f"Engine SPI command {op:#04x} returned length {length}, expected {read}")
    return samples[len(request) + 2:]
