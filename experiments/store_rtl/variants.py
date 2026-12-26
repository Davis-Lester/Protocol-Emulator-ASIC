"""Study-only matched controls. Serial borrows the last three bytes held by protocol_spi."""



def variant(core, mode):
    if mode in ('off','serial'):
        return core
    def change(old, new):
        nonlocal core
        assert core.count(old) == 1, old
        core = core.replace(old, new)

    if mode == 'buffer':
        change('ENABLE_HOST_STORAGE != 0 && store_owner == STREAM_RUN', "1'b0")
        change('store_count == 0 || store_count > 16', 'store_count == 0 || store_count > 16 || (command==STORE_PLAY && payload[7])')
    elif mode == 'parallel':
        start = core.index('    // Optional core input contract')
        core = core[:start] + core[core.index('    wire store_fault =', start):]
        change('''else if (serial_write)
                store_filled <= store_filled + 5'd1;''',
               '''else if (block_write)
                store_filled <= store_filled + 5'd4 > store_size ? store_size : store_filled + 5'd4;''')
        change('''if (serial_write && store_filled[3:0] == INDEX)
                byte_storage[byte_bank] <= lane;''',
               '''if (block_write && command[1:0] == INDEX[3:2] && {1'b0,INDEX} < store_size)
                byte_storage[byte_bank] <= payload[31-8*(byte_bank%4) -: 8];''')
    else:
        raise ValueError(mode)
    return core
