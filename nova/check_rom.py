#!/usr/bin/env python3
"""Validate an iNES ROM, split PRG/CHR, report vectors. Usage: check_rom.py file.nes [outdir]"""
import sys, os, hashlib, struct
path = sys.argv[1]
outdir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(path)), "extracted")
data = open(path, "rb").read()
print(f"file: {path}  size: {len(data)} bytes  sha256: {hashlib.sha256(data).hexdigest()}")
assert data[:4] == b"NES\x1a", "NOT an iNES file (missing NES\\x1a magic)"
prg_units, chr_units = data[4], data[5]
flags6, flags7 = data[6], data[7]
mapper = (flags6 >> 4) | (flags7 & 0xF0)
trainer = bool(flags6 & 0x04)
mirroring = "vertical" if (flags6 & 1) else "horizontal"
print(f"PRG: {prg_units} x 16KB = {prg_units*16384} bytes | CHR: {chr_units} x 8KB = {chr_units*8192} bytes")
print(f"mapper: {mapper} | mirroring: {mirroring} | trainer: {trainer}")
off = 16 + (512 if trainer else 0)
prg = data[off:off + prg_units*16384]; chr_ = data[off+len(prg):off+len(prg)+chr_units*8192]
os.makedirs(outdir, exist_ok=True)
open(os.path.join(outdir, "prg.bin"), "wb").write(prg)
if chr_: open(os.path.join(outdir, "chr.bin"), "wb").write(chr_)
# Vectors live in the LAST bank, at CPU $FFFA-$FFFF -> PRG offsets len-6..len
nmi, reset, irq = struct.unpack("<HHH", prg[-6:])
print(f"vectors (from last PRG bank): NMI=${nmi:04X}  RESET=${reset:04X}  IRQ=${irq:04X}")
print(f"extracted -> {outdir}/prg.bin ({len(prg)} B)" + (f", chr.bin ({len(chr_)} B)" if chr_ else ""))
if prg_units == 2 and chr_units == 1 and mapper == 0:
    print("MATCHES Super Mario Bros. retail layout: 32KB PRG + 8KB CHR, NROM (mapper 0)")
