"""Facts about a Terminator 2 (Midway 1991, rev LA4) game, read from the 128 KB RAM blob Mame.ram() returns.

Byte k of the blob is at TMS34010 bit address 0x1000000 + 8*k; words are little-endian. Each player has a block
0x5b0 bits long: P1 at 0x10a2340, P2 at 0x10a28f0. Found with scripts/ramscan.py; see docs/RAM.md.
"""
RAM_BASE = 0x1000000
PLAYER = {1: 0x10A2340, 2: 0x10A28F0}
SCORE, ENERGY, GUNPOWER, MISSILES = 0x000, 0x0C0, 0x0D0, 0x0E0
ENERGY_FULL, GUNPOWER_FULL = 100, 220


def u16(ram: bytes, bit_addr: int) -> int:
    k = (bit_addr - RAM_BASE) // 8
    return ram[k] | (ram[k + 1] << 8)


def u32(ram: bytes, bit_addr: int) -> int:
    return u16(ram, bit_addr) | (u16(ram, bit_addr + 16) << 16)


def player(ram: bytes, n: int) -> dict:
    b = PLAYER[n]
    energy = u16(ram, b + ENERGY)
    energy = energy - 0x10000 if energy & 0x8000 else energy  # reads -1 for a moment as a player dies
    return {"score": u32(ram, b + SCORE), "energy": max(0, energy), "gunpower": u16(ram, b + GUNPOWER),
            "missiles": u16(ram, b + MISSILES), "out": energy <= 0}


def facts(ram: bytes) -> dict:
    return {"p1": player(ram, 1), "p2": player(ram, 2)}
