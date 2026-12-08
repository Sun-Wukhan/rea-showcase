# Reverse-engineering report: Nova the Squirrel (NES homebrew, v1.0.6a)
Legal source: author's own GitHub release (NovaSquirrel/NovaTheSquirrel), nova.nes
SHA-256: e4780e90b9d1587489bfb797d2ca395be21371ea9262fa9f87f99324ec6960ab

## Cartridge facts (check_rom.py)
- 262,160 bytes; PRG 16 x 16KB = 256KB, CHR 0 (uses CHR RAM)
- Mapper 1 (MMC1), vertical mirroring, no trainer
- Vectors (last bank): NMI=$C92F, RESET=$C973, IRQ=$C96F (IRQ = JMP ($7264) indirect)

## Method
MMC1 banks: fixed last 16KB bank loaded at $C000 in Ghidra (6502:LE:16:default),
BinaryLoader, auto-analysis + DumpListing.java. 613 listing lines, 21 functions in fixed bank.

## Findings
- NMI handler at $C92F: saves registers/zero-page, writes $8000 (MMC1 register),
  JSR $CA59 (bank switch), JSR $80A1 (call into switchable bank) — bank-switching visible in-handler.
- RESET at $C973 is textbook NES boot: SEI, CLD, PPU off ($2000/$2001=0), APU off ($4015=0),
  stack=$FF, PPU warm-up wait (LDA $2002 / BPL loop), full 2KB RAM clear ($0000-$07FF),
  then pointer initialisation at $CC-$CE.
- IRQ at $C96F: JMP ($7264) — indirect jump through a RAM vector.

## Files
nova.nes, nova-extracted/{prg.bin,bank0.bin,bank-fixed.bin}, nova-fixed-listing.txt
