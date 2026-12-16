#!/usr/bin/env python3
"""Build and exercise the linked GRANULAR machine and FLEX renderer under Unicorn."""
from __future__ import annotations

import argparse
import math
import os
import pathlib
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from remix import registry  # noqa: E402

from unicorn import Uc, UC_ARCH_M68K, UC_HOOK_CODE, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (
    UC_CPU_M68K_CFV4E,
    UC_M68K_REG_A0,
    UC_M68K_REG_A1,
    UC_M68K_REG_A7,
    UC_M68K_REG_D0,
    UC_M68K_REG_D1,
    UC_M68K_REG_D3,
    UC_M68K_REG_PC,
    UC_M68K_REG_SR,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "out/platform/runtime"
OS_BIN = ROOT / "out/raw/section_3_MAIN_OS.bin"

FLEX_PAGE = 0x400D31AE
TOGGLE_FMT, TOGGLE_WDG = 0x4003C14C, 0x40046F10
STOCK_RENDER = 0x40004008
POOL_READ = 0x4009499C
VOICE_BASE, VOICE_STRIDE = 0x800049D8, 0xA8
CURSOR_AT, FP_PTR_AT, RS_PTR_AT = 0x80001C80, 0x800062A8, 0x800062A4
SETUP_OFFSET = 0x18
NIBBLE_BASE, PART_IDX_AT = 0x46104D0C, 0x100B14CF
BANK_PTR_AT, BANK = 0x46C82456, 0x42000000
PART_OFFSET, PART_MACHINE_OFF, PART_SIG_OFF = 0x8ED80, 0x22, 0x3C
SLOT_OFFSET, PART_SIZE = 0x8F04B, 6322
SETTINGS_BASE, SETTINGS_STRIDE = 0x100B14F0, 0x448
POOL_STATE, POOL_STATE_STRIDE = 0x46C922C4, 44
POOL_PAGE_TABLE_PTR, POOL_ROW_TABLE_PTR = 0x80006914, 0x80006918
REC_BANK_BITS, REC_STATE_BASE = 0x80004F18, 0x80004F1C
REC_STATE_STRIDE, REC_BANK_STRIDE = 84, 672
POOL_DATA_BASE = 0x42100000
HEADER, FP_REC, RS_REC = 0x80010000, 0x80011000, 0x80012000
POOL_ROWS_MEM, POOL_PAGES_MEM = 0x80013000, 0x80014000
STOP, STACK = 0x10000, 0x20000
GRAIN_STATE_SIZE = 9 * 4
TRACK_STATE_SIZE, TRACK_COUNT = 13 * 4 + 4 * GRAIN_STATE_SIZE, 8
POOL_PAGE_FRAMES = 8
PAGE_TABLE = 0x26000
GRAIN_REVERSE_BIT = 0x80000000
SCAN_STOPPED = 0xFFFFFFFF
HANN_TABLE = tuple(round(128 * (1 - math.cos(2 * math.pi * i / 1024))) for i in range(1024))
instruction_count = [0]
max_render_instructions = [0]


def fail(message: str) -> None:
    print(f"  [FAIL] verify_granular: {message}", file=sys.stderr)
    raise SystemExit(1)


def check(label: str, ok: bool, detail: str = "") -> None:
    if not ok:
        fail(f"{label}" + (f" ({detail})" if detail else ""))
    print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))


def hann_weight(phase: int) -> int:
    return HANN_TABLE[(phase >> 14) & 1023]


def normalize_sum(total: int, density: int) -> int:
    if density <= 2:
        return total >> 8
    if density == 4:
        return total >> 9
    return ((total >> 7) * 21845) >> 16


def map_range(uc: Uc, address: int, size: int) -> None:
    base = address & ~0xFFF
    end = (address + size + 0xFFF) & ~0xFFF
    regions = list(uc.mem_regions())
    current = base
    while current < end:
        if not any(begin <= current <= finish for begin, finish, _ in regions):
            uc.mem_map(current, 0x1000)
        current += 0x1000


def load_runtime():
    if not (RUNTIME / "runtime.bin").is_file() or not (RUNTIME / "runtime.elf").is_file():
        fail("missing out/platform/runtime; build with make bus REMIX=granular")
    if not OS_BIN.is_file():
        fail("missing out/raw/section_3_MAIN_OS.bin; run make os && make recon")

    raw_symbols = subprocess.check_output(
        ["m68k-elf-nm", str(RUNTIME / "runtime.elf")], text=True
    )
    symbols = {
        fields[2]: int(fields[0], 16)
        for fields in (line.split() for line in raw_symbols.splitlines())
        if len(fields) == 3
    }
    for symbol in ("gr_render", "gr_resolve_page", "gr_mc_page", "gr_mc_defaults",
                   "gr_mc_row", "gr_page", "gr_state", "gr_page_descriptor",
                   "gr_page_ready", "ARENA_BASE"):
        if symbol not in symbols:
            fail(f"{symbol} missing from runtime.elf")

    headers = subprocess.check_output(
        ["m68k-elf-objdump", "-h", str(RUNTIME / "runtime.elf")], text=True
    )
    base = int(
        next(
            line.split()[3]
            for line in headers.splitlines()
            if len(line.split()) > 3 and line.split()[1] == ".text"
        ),
        16,
    )
    data = (RUNTIME / "runtime.bin").read_bytes()
    for symbol, size in (
        ("gr_state", TRACK_STATE_SIZE * TRACK_COUNT),
        ("gr_page_descriptor", 0x192),
        ("gr_page_ready", 4),
    ):
        offset = symbols[symbol] - base
        check(f"{symbol} is initialized by the serialized loader payload",
              0 <= offset and offset + size <= len(data)
              and data[offset:offset + size] == bytes(size))
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    map_range(uc, base, len(data) + 0x10000)
    uc.mem_write(base, data)

    os_bytes = OS_BIN.read_bytes()
    map_range(uc, 0x40000400, len(os_bytes))
    uc.mem_write(0x40000400, os_bytes)
    uc.mem_write(STOCK_RENDER, b"\x4e\x75")

    for address, size in (
        (0x10000, 0x20000),
        (0x100B0000, 0x40000),
        (BANK, 0xA0000),
        (POOL_DATA_BASE, 0x30000),
        (symbols["ARENA_BASE"], 0x10000),
        (0x46104000, 0x2000),
        (0x46C82000, 0x3000),
        (0x46C92000, 0x3000),
        (0x80000000, 0x20000),
    ):
        map_range(uc, address, size)

    uc.reg_write(UC_M68K_REG_SR, 0x2000)
    uc.mem_write(BANK_PTR_AT, struct.pack(">I", BANK))
    uc.mem_write(PART_IDX_AT, b"\x00")
    return uc, symbols


def call(uc: Uc, symbols: dict[str, int], name: str, *args: int) -> int:
    uc.reg_write(UC_M68K_REG_A7, STACK)
    uc.mem_write(STACK, struct.pack(">" + "I" * (len(args) + 1), STOP, *args))
    try:
        uc.emu_start(symbols[name], STOP, count=500_000)
    except Exception as error:
        fail(f"{name} fault at pc={uc.reg_read(UC_M68K_REG_PC):#x}: {error}")
    if uc.reg_read(UC_M68K_REG_PC) != STOP:
        fail(f"{name} did not return (pc={uc.reg_read(UC_M68K_REG_PC):#x})")
    if uc.reg_read(UC_M68K_REG_A7) != STACK + 4:
        fail(f"{name} returned with an unbalanced stack")
    return uc.reg_read(UC_M68K_REG_D0)


def call_page_hook(uc: Uc, symbols: dict[str, int]) -> int:
    uc.reg_write(UC_M68K_REG_A7, STACK)
    uc.mem_write(STACK, struct.pack(">I", STOP))
    uc.mem_write(PAGE_TABLE, bytes(4) + struct.pack(">I", FLEX_PAGE))
    uc.mem_write(0x40031ED6, b"\x4e\x75")
    uc.reg_write(UC_M68K_REG_A0, PAGE_TABLE)
    uc.reg_write(UC_M68K_REG_A1, BANK)
    uc.reg_write(UC_M68K_REG_D0, 1)
    uc.reg_write(UC_M68K_REG_D1, 0)
    uc.reg_write(UC_M68K_REG_D3, 0)
    try:
        uc.emu_start(symbols["gr_page"], STOP, count=100_000)
    except Exception as error:
        fail(f"gr_page fault at pc={uc.reg_read(UC_M68K_REG_PC):#x}: {error}")
    if uc.reg_read(UC_M68K_REG_PC) != STOP or uc.reg_read(UC_M68K_REG_A7) != STACK + 4:
        fail("gr_page did not return through the stock resolver continuation")
    return uc.reg_read(UC_M68K_REG_D0)


def set_track_signature(uc: Uc, track: int, machine: int = 1,
                        sig: bytes = b"\x00\x00\x00") -> None:
    part_base = BANK + PART_OFFSET
    uc.mem_write(part_base + PART_MACHINE_OFF + track, bytes([machine]))
    uc.mem_write(part_base + PART_SIG_OFF + track * 30, sig)


def write_sample(uc: Uc, slot: int, track: int, name: bytes, flags: int,
                 frames: int, data: bytes, bytes_per_frame: int,
                 signed: bool = False) -> None:
    slot_record = BANK + PART_SIZE * 0 + SLOT_OFFSET + track * 5
    uc.mem_write(slot_record, bytes([slot]))
    set_track_signature(uc, track, 1, b"GR\x01" if signed else b"\x00\x00\x00")
    uc.mem_write(SETTINGS_BASE + slot * SETTINGS_STRIDE, name + b"\0")
    state = bytearray(POOL_STATE_STRIDE)
    struct.pack_into(">I", state, 0, flags)
    struct.pack_into(">I", state, 16, frames)
    uc.mem_write(POOL_STATE + slot * POOL_STATE_STRIDE, bytes(state))
    slot_bank = slot - 2 if slot < 128 else 4 + (slot - 128)
    data_address = POOL_DATA_BASE + slot_bank * 0x2000
    uc.mem_write(data_address, data)
    pool_samples[slot] = (frames, bytes_per_frame, data_address)


pool_samples: dict[int, tuple[int, int, int]] = {}
pool_calls = [0]
pool_errors: list[str] = []
pool_force_empty = [False]


def advance_stock_cursor(uc: Uc, address: int, _size: int, _data) -> None:
    if address == STOCK_RENDER:
        uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER + 0x400))


def emulate_pool_read(uc: Uc, address: int, _size: int, _data) -> None:
    if address != POOL_READ:
        return
    sp = uc.reg_read(UC_M68K_REG_A7)
    slot, frame, direction = struct.unpack(">III", uc.mem_read(sp + 4, 12))
    sample = pool_samples.get(slot)
    if pool_force_empty[0]:
        pool_calls[0] += 1
        data_address, available = 0, 0
    elif sample is None or direction != 1:
        pool_errors.append(f"unexpected pool request slot={slot} direction={direction}")
        data_address, available = 0, 0
    else:
        frames, bytes_per_frame, data_address = sample
        if frame >= frames:
            data_address, available = 0, 0
        else:
            page_start = frame - frame % POOL_PAGE_FRAMES
            available = min(POOL_PAGE_FRAMES - frame % POOL_PAGE_FRAMES, frames - frame)
            data_address += frame * bytes_per_frame
            if page_start > frame:
                pool_errors.append("pool reader frame calculation underflowed")
        pool_calls[0] += 1
    uc.reg_write(UC_M68K_REG_D0, data_address)
    uc.reg_write(UC_M68K_REG_D1, available)


def signed24(word: int) -> int:
    value = word >> 8
    return value - 0x1000000 if value & 0x800000 else value


def sample24_at(uc: Uc, address: int) -> int:
    return signed24(struct.unpack(">I", uc.mem_read(address, 4))[0])


def set_controls(uc: Uc, values: list[int], rev: int = 0, srev: int = 0) -> None:
    uc.mem_write(FP_REC, bytes(48))
    uc.mem_write(FP_REC, b"".join(struct.pack(">H", (value & 0x7F) << 8) for value in values))
    uc.mem_write(FP_REC + SETUP_OFFSET, bytes([1, 0, 0, rev & 1, srev & 1, 64]))
    uc.mem_write(FP_PTR_AT, struct.pack(">I", FP_REC))
    uc.mem_write(RS_REC, bytes(64))
    uc.mem_write(RS_PTR_AT, struct.pack(">I", RS_REC))


def render(uc: Uc, symbols: dict[str, int], track: int, start: int = 0,
           end: int = 16, trigger: bool = False) -> None:
    uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
    uc.mem_write(NIBBLE_BASE + track, b"\x10" if trigger else b"\x00")
    uc.mem_write(HEADER, bytes([0, 0, 0, end - start]) + bytes(12 + 16 * 8))
    instruction_count[0] = 0
    call(uc, symbols, "gr_render", track, 0, start, end)
    max_render_instructions[0] = max(max_render_instructions[0], instruction_count[0])


def count_instruction(_uc, _address, _size, _data) -> None:
    instruction_count[0] += 1


def check_page_descriptor(uc: Uc, symbols: dict[str, int]) -> None:
    mc_defaults = bytes(uc.mem_read(symbols["gr_mc_defaults"], 12))
    mc_row = struct.unpack(">I", uc.mem_read(symbols["gr_mc_row"], 4))[0]
    check("MACHINES client exports 12-byte defaults and assigned machine row",
          mc_defaults == bytes((64, 0, 48, 64, 80, 0, 2, 0, 0, 0, 0, 64))
          and 5 <= mc_row <= 7,
          f"row={mc_row}")

    uc.mem_write(symbols["gr_page_ready"], bytes(4))
    uc.mem_write(symbols["gr_page_descriptor"], bytes(0x192))
    clone = symbols["gr_page_descriptor"]
    check("MACHINES gr_mc_page builds and returns the GRANULAR descriptor",
          call(uc, symbols, "gr_mc_page", 0) == clone)

    write_sample(uc, 2, 0, b"folder/GrAnGate.wav", 2, 80, b"", 2)
    uc.mem_write(symbols["gr_page_ready"], bytes(4))
    uc.mem_write(symbols["gr_page_descriptor"], bytes(0x192))
    page = call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0)
    check("GRAN basename selects the FLEX descriptor clone", page == clone)

    page_bytes = bytes(uc.mem_read(clone, 0x192))
    stock_bytes = bytes(uc.mem_read(FLEX_PAGE, 0x192))
    check("stock descriptor header and enable fields are copied without a byte shift",
          page_bytes[:9] == stock_bytes[:9] and page_bytes[0x142:] == stock_bytes[0x142:])
    check("clone title is GRANULAR", page_bytes[9:18] == b"GRANULAR\0")
    names = (
        b"PTCH\0\0SCAN\0\0SIZE\0\0SPEED\0"
        b"DENS\0\0SCAT\0\0"
    )
    check("six six-byte control names occupy the parameter-name table",
          page_bytes[0x16:0x16 + 36] == names)
    setup_names = page_bytes[0x16 + 9 * 6:0x16 + 11 * 6]
    check("SRC SETUP slots D and E are relabeled REV and SREV",
          setup_names == b"REV\0\0\0SREV\0\0")
    minimums = struct.unpack_from(">6I", page_bytes, 0x6A)
    counts = struct.unpack_from(">6I", page_bytes, 0x9A)
    defaults = page_bytes[0x5E:0x64]
    formatters = struct.unpack_from(">6I", page_bytes, 0xCA)
    widgets = struct.unpack_from(">6I", page_bytes, 0xFA)
    handlers = struct.unpack_from(">6I", page_bytes, 0x12A)
    check("PTCH keeps the FLEX range and the other controls are 0..127",
          minimums == (4, 0, 0, 0, 0, 0) and counts == (121, 128, 128, 128, 128, 128)
          and defaults == bytes((64, 0, 48, 64, 80, 0)))
    check("PTCH retains stock's semitone formatter and knob handler",
          formatters == (0x4003B4B0, 0, 0, 0, 0, 0)
          and handlers == (0x40032D08, 0, 0, 0, 0, 0)
          and widgets == (0,) * 6,
          f"formatters={formatters} handlers={handlers}")
    rev_mins = struct.unpack_from(">2I", page_bytes, 0x6A + 9 * 4)
    rev_counts = struct.unpack_from(">2I", page_bytes, 0x9A + 9 * 4)
    rev_defaults = page_bytes[0x5E + 9:0x5E + 11]
    rev_fmts = struct.unpack_from(">2I", page_bytes, 0xCA + 9 * 4)
    rev_wdgs = struct.unpack_from(">2I", page_bytes, 0xFA + 9 * 4)
    check("REV and SREV use stock OFF/ON toggle formatter and widget",
          rev_mins == (0, 0) and rev_counts == (2, 2) and rev_defaults == b"\x00\x00"
          and rev_fmts == (TOGGLE_FMT, TOGGLE_FMT)
          and rev_wdgs == (TOGGLE_WDG, TOGGLE_WDG))
    enabled = struct.unpack_from(">I", page_bytes, 0x18E)[0]
    check("the stock FLEX page keeps all six encoder enable bits",
          all(((enabled >> (index * 4)) & 1) for index in range(6)))
    check("assembly page hook returns the custom page through stock continuation",
          call_page_hook(uc, symbols) == clone)

    write_sample(uc, 3, 0, b"OTHER.wav", 2, 80, b"", 2, signed=False)
    page = call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0)
    check("ordinary sample on unsigned FLEX track keeps the stock FLEX page",
          page == FLEX_PAGE)
    check("assembly page hook preserves ordinary sample routing",
          call_page_hook(uc, symbols) == FLEX_PAGE)

    write_sample(uc, 3, 0, b"OTHER.wav", 2, 80, b"", 2, signed=True)
    check("signed GRANULAR track activates on any FLEX sample without GRAN prefix",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0) == clone)

    write_sample(uc, 128, 0, b"", 2, 80, b"", 2, signed=True)
    check("signed GRANULAR track activates on unnamed R1 recorder buffer (slot 128)",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0) == clone)

    set_track_signature(uc, 0, machine=0, sig=b"GR\x01")
    check("stray GR signature on a STATIC track does not activate GRANULAR",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0) == FLEX_PAGE)


def check_render(uc: Uc, symbols: dict[str, int]) -> None:
    uc.hook_add(UC_HOOK_CODE, emulate_pool_read)
    uc.hook_add(UC_HOOK_CODE, advance_stock_cursor)
    uc.hook_add(UC_HOOK_CODE, count_instruction)
    uc.mem_write(POOL_READ, b"\x4e\x75")

    hann_rom = struct.unpack(">1024H", uc.mem_read(symbols["gr_hann_table"], 1024 * 2))
    check("Hann table matches raised-cosine values and exact 2/4-grain partition of unity",
          hann_rom == HANN_TABLE
          and all(hann_rom[i] + hann_rom[(i + 512) % 1024] == 256 for i in range(1024))
          and all(hann_rom[i] + hann_rom[i + 256] + hann_rom[i + 512] + hann_rom[i + 768] == 512
                  for i in range(256)))

    mono = [-3000 + frame * 100 for frame in range(80)]
    mono_data = b"".join(struct.pack(">h", sample) for sample in mono)
    write_sample(uc, 2, 0, b"folder/GRANmono.wav", 2, 80, mono_data, 2)
    uc.mem_write(symbols["gr_state"], bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0])
    uc.mem_write(VOICE_BASE, b"\xff")
    single_out: list[int] = []
    for block in range(4):
        render(uc, symbols, 0, trigger=(block == 0))
        single_out.extend(sample24_at(uc, HEADER + 16 + f * 8) for f in range(16))
    phase_step_64 = (1 << 24) // 64
    expected_single = [
        normalize_sum(mono[f] * hann_weight(f * phase_step_64), 1) * 256
        for f in range(64)
    ]
    check("single-grain Hann envelope renders smoothly across pool pages and reaches unity at midpoint",
          single_out == expected_single
          and single_out[0] == 0
          and single_out[32] == mono[32] * 256
          and abs(single_out[1]) <= abs(mono[1] * 256) // 64
          and abs(single_out[63]) <= abs(mono[63] * 256) // 64,
          f"pool reads={pool_calls[0]}")

    pool_calls[0] = 0
    uc.mem_write(symbols["gr_state"], bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 127, 0])
    uc.mem_write(VOICE_BASE, b"\xff")
    render(uc, symbols, 0, trigger=True)
    mono_output = [sample24_at(uc, HEADER + 16 + frame * 8) for frame in range(16)]
    check("the renderer uses the header captured before stock advances its cursor",
          struct.unpack(">I", uc.mem_read(CURSOR_AT, 4))[0] == HEADER + 0x400
          and any(mono_output[4:]))
    check("stock's neutral carrier parameters do not overwrite granular controls or REV/SREV",
          bytes(uc.mem_read(FP_REC, 12)) ==
          b"".join(struct.pack(">H", value << 8) for value in (64, 0, 0, 0, 127, 0))
          and bytes(uc.mem_read(FP_REC + SETUP_OFFSET, 6)) == bytes((1, 0, 0, 0, 0, 64)))
    steps = struct.unpack(">121I", uc.mem_read(symbols["gr_pitch_steps"], 121 * 4))
    check("all pitch coefficients match the exponential FLEX semitone mapping",
          steps == tuple(round(65536 * math.pow(2, (raw - 64) / 60)) for raw in range(4, 125)))
    check("the renderer consumes the pool's page-aware reader",
          pool_calls[0] >= 2 and not pool_errors,
          "; ".join(pool_errors) if pool_errors else f"{pool_calls[0]} page reads")
    state = symbols["gr_state"]
    density = struct.unpack(">I", uc.mem_read(state + 8 * 4, 4))[0]
    hop = struct.unpack(">I", uc.mem_read(state + 7 * 4, 4))[0]
    check("maximum density schedules four overlapping grains",
          density == 4 and hop == 16, f"density={density} hop={hop}")

    render(uc, symbols, 0)
    render(uc, symbols, 0)
    render(uc, symbols, 0, end=15)
    active_grains = [
        struct.unpack(">I", uc.mem_read(state + 13 * 4 + index * GRAIN_STATE_SIZE + 16, 4))[0]
        for index in range(4)
    ]
    next_grain = struct.unpack(">I", uc.mem_read(state + 11 * 4, 4))[0]
    check("four grains overlap and the ring wraps", all(active_grains) and next_grain == 0)

    # Check exact 4-grain constant-sum partition of unity on a DC signal
    dc_data = b"".join(struct.pack(">h", 12000) for _ in range(80))
    write_sample(uc, 2, 0, b"GRANdc.wav", 2, 80, dc_data, 2)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 127, 0])
    uc.mem_write(VOICE_BASE, b"\xff")
    for block in range(4):
        render(uc, symbols, 0, trigger=(block == 0))
    steady_dc = [sample24_at(uc, HEADER + 16 + f * 8) for f in range(16)]
    check("four overlapping Hann grains sum to exact DC unity with zero ripple",
          steady_dc == [12000 * 256] * 16)

    write_sample(uc, 2, 0, b"folder/GRANmono.wav", 2, 80, mono_data, 2)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 127, 0])
    uc.mem_write(VOICE_BASE, b"\xff")
    render(uc, symbols, 0, trigger=True)
    render(uc, symbols, 0)
    render(uc, symbols, 0)
    render(uc, symbols, 0, end=15)
    active_grains = [
        struct.unpack(">I", uc.mem_read(state + 13 * 4 + index * GRAIN_STATE_SIZE + 16, 4))[0]
        for index in range(4)
    ]
    next_grain = struct.unpack(">I", uc.mem_read(state + 11 * 4, 4))[0]
    uc.mem_write(VOICE_BASE, b"\x00")
    remaining = sum(active_grains)
    render(uc, symbols, 0)
    after_voice_end = [
        struct.unpack(">I", uc.mem_read(state + 13 * 4 + index * GRAIN_STATE_SIZE + 16, 4))[0]
        for index in range(4)
    ]
    check("active grains finish without spawning after the FLEX voice ends",
          sum(after_voice_end) < remaining and
          struct.unpack(">I", uc.mem_read(state + 11 * 4, 4))[0] == next_grain)

    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [4, 0, 0, 64, 0, 0])
    uc.mem_write(VOICE_BASE, b"\xff")
    render(uc, symbols, 0, trigger=True)
    scan_position = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0]
    render(uc, symbols, 0)
    render(uc, symbols, 0)
    half_speed_mid = sample24_at(uc, HEADER + 16)
    check("PTCH changes grain rate independently of SPEED",
          half_speed_mid == mono[16] * 256 and scan_position == 16 * 256,
          f"half-speed midpoint={half_speed_mid}, scan={scan_position >> 8}")

    for raw, expected_step in ((0, 32768), (4, 32768), (64, 65536),
                               (69, 69433), (124, 131072), (127, 131072)):
        uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
        set_controls(uc, [raw, 0, 0, 0, 0, 0])
        uc.mem_write(VOICE_BASE, b"\xff")
        render(uc, symbols, 0, trigger=True)
        grain = state + 13 * 4
        position, step = struct.unpack(">II", uc.mem_read(grain, 8))
        remainder = struct.unpack(">I", uc.mem_read(grain + 32, 4))[0]
        check(f"PTCH raw {raw}: exponential FLEX rate and fractional carry",
              step == expected_step and position == 16 * expected_step // 256
              and remainder == (16 * expected_step) % 256,
              f"rate={step / 65536:.6f}")

    set_controls(uc, [64, 127, 0, 0, 0, 0])
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    uc.mem_write(VOICE_BASE, b"\xff")
    render(uc, symbols, 0, trigger=True)
    scan_position = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0]
    render(uc, symbols, 0)
    render(uc, symbols, 0)
    scan_sample = sample24_at(uc, HEADER + 16)
    check("SCAN spans the legal grain-start range",
          scan_position == 16 * 256 and scan_sample == mono[16 + 32] * 256,
          f"start={scan_position >> 8} frames")

    set_controls(uc, [64, 0, 0, 64, 0, 0])
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    uc.mem_write(VOICE_BASE, b"\xff")
    render(uc, symbols, 0, trigger=True)
    for _ in range(4):
        render(uc, symbols, 0)
    second_grain_position = struct.unpack(
        ">I", uc.mem_read(state + 13 * 4 + GRAIN_STATE_SIZE, 4)
    )[0]
    check("SPEED advances the next grain independently of PTCH",
          second_grain_position == 32 * 256,
          f"second grain position={second_grain_position >> 8} frames")

    # Reverse Grain (REV = 1): steps backwards from start + grain_frames - 1 to 0 with page caching
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0], rev=1, srev=0)
    uc.mem_write(VOICE_BASE, b"\xff")
    pool_calls[0] = 0
    rev_out: list[int] = []
    for block in range(4):
        render(uc, symbols, 0, trigger=(block == 0))
        rev_out.extend(sample24_at(uc, HEADER + 16 + f * 8) for f in range(16))
    expected_rev = [
        normalize_sum(mono[63 - f] * hann_weight(f * phase_step_64), 1) * 256
        for f in range(64)
    ]
    rev_pos, _, _, _, rev_rem = struct.unpack(">5I", uc.mem_read(state + 13 * 4, 20))
    rev_sub = struct.unpack(">I", uc.mem_read(state + 13 * 4 + 32, 4))[0]
    check("REV steps grain backwards with exact Hann weighting, page caching, and no underflow",
          rev_out == expected_rev and rev_out[32] == mono[31] * 256
          and rev_rem == 0 and rev_pos == 0 and (rev_sub & GRAIN_REVERSE_BIT) != 0
          and pool_calls[0] <= 18,
          f"pool reads={pool_calls[0]}")
    check("REV setup byte is restored after stock carrier call",
          bytes(uc.mem_read(FP_REC + SETUP_OFFSET, 6)) == bytes((1, 0, 0, 1, 0, 64)))

    # Reverse Scan (SREV = 1): starts at scan_limit when SCAN=0, scans down to 0 and stops cleanly
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 64, 0, 0], rev=0, srev=1)
    uc.mem_write(VOICE_BASE, b"\xff")
    render(uc, symbols, 0, trigger=True)
    scan_after_1 = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0]
    render(uc, symbols, 0)
    scan_after_2 = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0]
    check("SREV scans backwards from scan_limit and stops cleanly at frame 0",
          scan_after_1 == 0 and scan_after_2 == SCAN_STOPPED,
          f"scan1={scan_after_1:#x}, scan2={scan_after_2:#x}")

    for track, slot, bits, channels in (
        (0, 2, 16, 1),
        (1, 3, 16, 2),
        (0, 2, 24, 1),
        (1, 3, 24, 2),
    ):
        expected_samples: list[tuple[int, int]] = []
        raw_data = bytearray()
        for frame in range(160):
            if bits == 16:
                left, right = -4000 + frame * 50, 3000 - frame * 25
                raw_data.extend(struct.pack(">h", left))
                if channels == 2:
                    raw_data.extend(struct.pack(">h", right))
                expected_samples.append((left, right))
            else:
                left, right = -0x200000 + frame * 0x800, 0x100000 + frame * 0x800
                raw_data.extend((left & 0xFFFFFF).to_bytes(3, "big"))
                if channels == 2:
                    raw_data.extend((right & 0xFFFFFF).to_bytes(3, "big"))
                expected_samples.append((left >> 8, right >> 8))
        flags = (2 if bits == 16 else 0) | (1 if channels == 2 else 0)
        bytes_per_sample = 2 if bits == 16 else 3
        write_sample(uc, slot, track, b"GRANformat.wav", flags, 160,
                     bytes(raw_data), bytes_per_sample * channels)
        for pitch in (64, 69):
            uc.mem_write(state + track * TRACK_STATE_SIZE, bytes(TRACK_STATE_SIZE))
            set_controls(uc, [pitch, 0, 0, 0, 0, 0])
            uc.mem_write(VOICE_BASE + track * VOICE_STRIDE, b"\xff")
            pool_calls[0] = 0
            out_lr: list[tuple[int, int]] = []
            for block in range(3):
                render(uc, symbols, track, trigger=(block == 0))
                out_lr.extend(
                    (sample24_at(uc, HEADER + 16 + f * 8),
                     sample24_at(uc, HEADER + 20 + f * 8))
                    for f in range(16)
                )
            step = round(65536 * math.pow(2, (pitch - 64) / 60))
            matches = True
            for frame in range(1, 48):
                position = frame * step >> 8
                index, fraction = position >> 8, position & 255
                w = hann_weight(frame * phase_step_64)
                expected = []
                for channel in range(2):
                    first = expected_samples[index][channel]
                    second = expected_samples[index + 1][channel]
                    interp = first + (((second - first) * fraction) >> 8)
                    expected.append(normalize_sum(interp * w, 1) * 256)
                if channels == 1:
                    expected[1] = expected[0]
                matches &= out_lr[frame] == (expected[0], expected[1])
            label = f"{'mono' if channels == 1 else 'stereo'} {bits}-bit, PTCH {pitch}"
            check(f"{label} interpolates and Hann-windows exactly across pool pages",
                  matches and pool_calls[0] >= 4, f"pool reads={pool_calls[0]}")

    # Live Recorder Buffer R1 (slot 128) on signed GRANULAR track + cross-track arena fallback
    rec_samples = [2000 + f * 40 for f in range(96)]
    rec_pcm = b"".join(struct.pack(">hh", s, -s) for s in rec_samples)
    write_sample(uc, 128, 0, b"", 3, 512, rec_pcm, 4, signed=True)
    # Simulate active Pass-1 recording: bank_bit=1 for rec 0, state=2, live_pos=68 -> grows to 96
    uc.mem_write(REC_BANK_BITS, struct.pack(">I", 1))
    rec0_base = REC_STATE_BASE + REC_BANK_STRIDE
    uc.mem_write(rec0_base + 2, b"\x02")
    uc.mem_write(rec0_base + 24, struct.pack(">I", 68))
    uc.mem_write(rec0_base + 32, struct.pack(">I", 0))
    # Stage arena page table at ARENA_BASE + block 1 * 6144 for cross-track live fallback
    arena_block_1 = symbols["ARENA_BASE"] + 6144
    uc.mem_write(arena_block_1, rec_pcm)
    uc.mem_write(POOL_ROW_TABLE_PTR, struct.pack(">I", POOL_ROWS_MEM))
    uc.mem_write(POOL_PAGE_TABLE_PTR, struct.pack(">I", POOL_PAGES_MEM))
    uc.mem_write(POOL_ROWS_MEM + 128 * 4, struct.pack(">I", 10))
    uc.mem_write(POOL_PAGES_MEM + 10 * 2, struct.pack(">H", 1))

    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0])
    uc.mem_write(VOICE_BASE, b"\xff")
    pool_force_empty[0] = True
    render(uc, symbols, 0, trigger=True)
    live_frames_1 = struct.unpack(">I", uc.mem_read(state + 2 * 4, 4))[0]
    uc.mem_write(rec0_base + 24, struct.pack(">I", 96))
    render(uc, symbols, 0)
    render(uc, symbols, 0)
    pool_force_empty[0] = False
    live_frames_2 = struct.unpack(">I", uc.mem_read(state + 2 * 4, 4))[0]
    r1_mid_l = sample24_at(uc, HEADER + 16)
    r1_mid_r = sample24_at(uc, HEADER + 20)
    uc.mem_write(rec0_base + 2, b"\x00")
    check("live R1 recorder buffer tracks growing frame head and resolves cross-track arena pages",
          live_frames_1 == 68 and live_frames_2 == 96
          and r1_mid_l == rec_samples[32] * 256
          and r1_mid_r == -rec_samples[32] * 256,
          f"frames {live_frames_1}->{live_frames_2}, mid=({r1_mid_l}, {r1_mid_r})")

    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    limits = bytearray(TRACK_STATE_SIZE)
    struct.pack_into(">I", limits, 0, 1)
    struct.pack_into(">I", limits, 4, 2)
    struct.pack_into(">I", limits, 8, 0xFFFFFF)
    struct.pack_into(">I", limits, 12, 2)
    struct.pack_into(">I", limits, 13 * 4, 0xFFFFFE00)
    struct.pack_into(">I", limits, 13 * 4 + 4, 131072)
    struct.pack_into(">I", limits, 13 * 4 + 16, 2)
    uc.mem_write(state, bytes(limits))
    uc.mem_write(VOICE_BASE, b"\x00")
    set_controls(uc, [124, 0, 0, 0, 0, 0])
    render(uc, symbols, 0, end=1)
    position = struct.unpack(">I", uc.mem_read(state + 13 * 4, 4))[0]
    remaining = struct.unpack(">I", uc.mem_read(state + 13 * 4 + 16, 4))[0]
    check("the longest supported sample ends without a fixed-point position wrap",
          position == 0xFFFFFE00 and remaining == 0)

    write_sample(uc, 3, 1, b"OTHERstereo.wav", 3, 80, bytes(raw_data), 6, signed=False)
    uc.mem_write(symbols["gr_state"] + TRACK_STATE_SIZE, bytes(TRACK_STATE_SIZE))
    set_controls(uc, [64, 0, 0, 0, 0, 0])
    uc.mem_write(VOICE_BASE + VOICE_STRIDE, b"\xff")
    render(uc, symbols, 1, trigger=True)
    check("ordinary sample remains stock audio", bytes(uc.mem_read(HEADER + 16, 8)) == bytes(8))
    print(f"  [INFO] max observed renderer cost: {max_render_instructions[0]} "
          "Unicorn instructions per call (not ColdFire cycles)")


def main() -> None:
    global pool_samples
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("remix", nargs="?", default=os.environ.get("REMIX") or registry.fixture("GRANULAR"))
    args = parser.parse_args()
    if "GRANULAR" not in registry.remix(args.remix).modules:
        fail(f"{args.remix} carries no GRANULAR")
    env = dict(os.environ, REMIX=args.remix, XBUS="1", SPEC="1")
    env.setdefault("BUILD", "0")
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools/build/build_bus.py")],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    if result.returncode:
        fail(f"building {args.remix} failed:\n{result.stdout}{result.stderr}")
    print(f"  [INFO] linked runtime freshly built for {args.remix}")
    uc, symbols = load_runtime()
    pool_samples = {}
    check_page_descriptor(uc, symbols)
    check_render(uc, symbols)


if __name__ == "__main__":
    main()
