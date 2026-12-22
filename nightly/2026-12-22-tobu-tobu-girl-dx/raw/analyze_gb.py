#!/usr/bin/env python3
"""Structural RE of tobudx.gb (Tobu Tobu Girl Deluxe, Tangram Games, MIT/CC-BY).
Header/checksum verification, bank map, symbol cross-reference from the
author-shipped tobudx.sym, save/RAM and feature anchors."""
import hashlib, math, re, sys
from collections import Counter

ROM = open('tobudx.gb','rb').read()
SYM = open('source-dx/tobutobugirl-dx.sym','r',errors='replace').read() if False else open('source-dx/tobudx.sym',errors='replace').read()

print(f"file size: {len(ROM)} bytes ({len(ROM)//1024} KiB)")
print(f"sha256: {hashlib.sha256(ROM).hexdigest()}")

# ---- header ----
logo = ROM[0x104:0x134]
NINTENDO_LOGO = bytes.fromhex('ceed6666cc0d000b03730083000c000d0008111f8889000edccc6ee6ddddd999bbbb67636e0eecccdddc999fbbb9333e')
print(f"nintendo logo match: {logo == NINTENDO_LOGO}")
title = ROM[0x134:0x13F].rstrip(b'\x00').decode()
print(f"title: {title!r}  manufacturer: {ROM[0x13F:0x143]!r}")
print(f"CGB flag: 0x{ROM[0x143]:02x} (0x80 = DMG+CGB dual compat)")
print(f"SGB flag: 0x{ROM[0x146]:02x} (0x03 = SGB functions supported)")
print(f"cart type: 0x{ROM[0x147]:02x} (0x03 = MBC1 + RAM + BATTERY)")
print(f"ROM size byte: 0x{ROM[0x148]:02x} -> {32 << ROM[0x148]} KiB, { (32 << ROM[0x148])//16 } banks of 16 KiB")
print(f"RAM size byte: 0x{ROM[0x149]:02x} -> {[0,2,8,32,128,64][ROM[0x149]]} KiB battery SRAM")
print(f"destination: 0x{ROM[0x14A]:02x}  version: {ROM[0x14C]}")

# header checksum: chk = -(sum(0x134..0x14C)) - 0x19  (i.e. 0 - x - 0x19)
x = 0
for i in range(0x134, 0x14D):
    x = (x - ROM[i] - 1) & 0xFF
print(f"header checksum: stored 0x{ROM[0x14D]:02x}, recomputed 0x{x:02x}, match: {x == ROM[0x14D]}")
g = sum(b for i, b in enumerate(ROM) if i not in (0x14E, 0x14F)) & 0xFFFF
stored_g = int.from_bytes(ROM[0x14E:0x150], 'big')
print(f"global checksum: stored 0x{stored_g:04x}, recomputed 0x{g:04x}, match: {g == stored_g}")

# ---- entry + vectors ----
print(f"\nentry @0x100: {ROM[0x100:0x104].hex(' ')} (00 = NOP, c3 50 01 = JP 0x0150)")
for name, off in [('VBlank',0x40),('LCD STAT',0x48),('Timer',0x50),('Serial',0x58),('Joypad',0x60)]:
    print(f"vector {name} @0x{off:02x}: {ROM[off:off+8].hex(' ')}")
print(f"RST vectors 0x00-0x38 first bytes: {[hex(ROM[i]) for i in range(0,0x40,8)]}")

# ---- bank map ----
def entropy(b):
    if not b: return 0.0
    c = Counter(b); n = len(b)
    return -sum((v/n)*math.log2(v/n) for v in c.values())

print("\nbank map (16 KiB banks):")
banks = []
for i in range(len(ROM)//0x4000):
    b = ROM[i*0x4000:(i+1)*0x4000]
    ff = b.count(0xFF)/len(b); zz = b.count(0x00)/len(b)
    used = 1 - max(ff, zz) if (ff > 0.5 or zz > 0.5) else 1.0
    last = max((j for j in range(len(b)-1, -1, -1) if b[j] not in (0xFF,)), default=-1)
    banks.append((i, entropy(b), ff, zz, last))
    print(f"  bank {i:2d}: entropy {entropy(b):5.2f}  0xFF {ff:5.1%}  0x00 {zz:5.1%}  last non-FF offset 0x{last:04x}")

# ---- sym file ----
syms = []
for line in SYM.splitlines():
    m = re.match(r'([0-9a-f]{2}):([0-9a-f]{4}) (\S+)$', line.strip())
    if m:
        syms.append((int(m.group(1),16), int(m.group(2),16), m.group(3)))
print(f"\nsymbols in tobudx.sym: {len(syms)}")
per_bank = Counter(b for b,_,_ in syms)
print("symbols per bank:", dict(sorted(per_bank.items())))
def show(pat, label):
    hits = [(b,a,n) for b,a,n in syms if re.search(pat, n, re.I)]
    print(f"\n{label} ({len(hits)}):")
    for b,a,n in sorted(hits)[:24]:
        print(f"  bank {b:2d} ${a:04x}  {n}")
show(r'rle', 'RLE decompression')
show(r'sgb', 'SGB (Super Game Boy)')
show(r'music|song|mml|sound', 'music/sound')
show(r'highscore|save|ram', 'highscore/save/RAM')
show(r'cos|sin|math', 'trig/math')

# ---- strings ----
strs = re.findall(rb'[\x20-\x7e]{5,}', ROM)
print(f"\nprintable ASCII strings >=5 chars: {len(strs)}")
for s in strs[:40]:
    print("  ", s.decode())

# ---- MBC1 bank-switch instruction scan (EA 00 20 = ld ($2000),a ; EA xx 20/30) ----
pats = {f'ld (${a:04x}),a': ROM.count(bytes([0xEA, a & 0xFF, a >> 8])) for a in (0x0000,0x2000,0x3000,0x4000,0x6000)}
print("\nMBC1 register-write opcode sites (EA lo hi, raw scan incl. data false positives):", pats)
