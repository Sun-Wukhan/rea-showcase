# Reverse-engineering report: Lan Master (NES homebrew, 2011) — Shiru

Category: (b) homebrew/retro game ROM. First (b) in the rotation; the last seven runs covered (e)/(a), (f), (d), (g), (c), (a), (h).

## What it is

- A connect-the-network puzzle for the NES: rotate cable pieces and computers on a grid until every machine is linked into one network, against a timer. 50 levels, 4-digit passcodes.
- Author: Shiru (code, graphics, music). Released into the **public domain** (manual: "It is free of charge, released into Public Domain"; cover "PD 2011 Shiru"). Legal target per the run rules.
- Build stamp inside the ROM at $EECE: `Lan Master v1.09 14.06.11`.
- Source of this copy: FredyGames' homebrew library, which redistributes author-released free homebrew (page source names the bundle file; licence stated on the game page). File: `lan_master.nes`, 40,976 bytes, SHA-256 `becfeafb80479c330333c9e9385417f68f3c88e85443dfb37b05ae9283f3ea45` (see `raw/sha256.txt`).

## Cartridge facts (raw/rom-check.txt)

- iNES, mapper 0 (NROM), vertical mirroring, no trainer/battery.
- PRG 2 x 16 KB = 32 KB at $8000-$FFFF (no bank switching), CHR 1 x 8 KB ROM.
- CHR: 512 tiles, only 235 unique, 74 all-zero (`raw/data-tables.txt`).
- 6,753 of 32,768 PRG bytes (20.6%) are $FF filler in 4 runs ($9D9E/610 B, $B9BC/1,604 B, $DF58/168 B, $EEE7/4,371 B): the whole game fits in about 26 KB of code and data.

## Method / commands

- `python3 ~/workspace/mario-re/check_rom.py lan_master.nes extracted` — iNES parse, PRG/CHR split, vector read.
- Ghidra 12.2 headless (REA env, JDK 25) on `prg.bin`, BinaryLoader base $8000, processor `6502:LE:16:default`, `DumpListing.java` capped at 30,000 instructions: 2,891 instructions, 64 functions identified (`raw/lan-listing.txt`, `raw/ghidra.log`). Auto-analysis covers $8000-$9D1D densely plus referenced islands at $E4C9/$E556; the rest of the upper PRG is data (music, text, level/passcode tables) verified by targeted Python probes (`raw/*.txt`).
- REA itself has no 6502 target, so this run used the established Ghidra 6502 pipeline from `~/workspace/mario-re/`, same as the Nova the Squirrel teardown.

## Findings

### 1. The NMI vector points into zero-page RAM, and the IRQ vector is $0000

Vectors (last 6 PRG bytes, `raw/vector-analysis.txt`): NMI = **$00FA**, RESET = $8000, IRQ = **$0000**. The game never enables IRQs, so a $0000 IRQ vector is a deliberate don't-care. The NMI vector is the interesting one: $00FA is RAM. A routine at **$8A64** builds a 3-byte trampoline at $00FA-$00FC at run time:

```
8a64  ASL A            ; handler index x2
8a65  TAX
8a66  LDA 0x8acc,X     ; pointer table at $8ACC
8a69  LDY 0x8acd,X
8a6c  LDX #0x40        ; RTI opcode
8a6e  STX 0x00fa       ; 1. plant RTI first (safe no-op handler)
8a70  STA 0x00fb       ; 2. write target low byte
8a72  STY 0x00fc       ; 3. write target high byte
8a74  LDA #0x4c        ; JMP opcode
8a76  STA 0x00fa       ; 4. arm the trampoline last
8a78  RTS
```

The write order is a two-phase commit: if an NMI lands mid-install, the CPU hits RTI and nothing breaks; the JMP only becomes live once the address is fully written. Handler table at $8ACC (verified bodies): index 0 = $8A79 (`INC $FF; RTI`, frame counter only, installed by RESET at $8032), index 1 = $8A7C (frame counter + register save + `JSR $98C5`, the sound engine), index 2 = $8A8C, index 3 = $E564 (game-state handler; installed at $E54B with `LDA #3 / JSR $8A64`, right before the main loop parks at `JMP $E550`). Interrupt behaviour is swapped per screen/state by index, like a pluggable handler registry. Full excerpt: `raw/excerpt-trampoline.txt`.

### 2. All 50 passcodes extracted; level 50's code is "6502"

The code-entry screen (routine at $8D30) edits four decimal digits in RAM at $00D9-$00DC (drawn to the PPU at $2295 with a +$57 tile offset; up/down wrap 0<->9, left/right move the cursor over $00EA). On confirm, the validator at $8E05-$8E3B walks a 100-byte table at **$8F0B**: 50 entries x 2 bytes, each entry packing the 4 digits as BCD nibbles (byte+1 high/low = digits 1-2, byte+0 high/low = digits 3-4). A match sets the level ($00D7 = index+1) and continues at $8BCE; a miss draws tiles $4C-$4F at $2297 and plays an error sound. The full decoded list is in `raw/passcode-table.txt` — all 50 codes are unique, and the last one is a joke only a 6502 programmer would plant:

- Level 1: 0471 · Level 25: 1538 · Level 49: 4752 · **Level 50: 6502** (the CPU itself)

There is also a hard-coded special case ahead of the table lookup ($8DF5): codes starting **68** whose last two digits form a value under 12 skip the table and call $89AC with that value instead — the shape of a hidden sound-test cheat (flagged as an interpretation; the branch and the <12 bound are byte-verified).

### 3. The win check is a breadth-first flood fill over a 16-wide grid

Function **$9330** decides whether a level is solved. Board state lives in RAM: piece types at $0300, per-cell flags at $0400, BFS queue at $0600. Starting from a seed cell it expands to neighbours at offsets -1, +1, -16, +16 (16-cell row stride), and for each direction it checks both sides of the connection: the current cell's port mask and the neighbour's reciprocal port bit. Port masks come from a table at **$9547**, one byte per piece type, holding two nibbles; a `ROR x4` nibble swap at $9389 selects which nibble applies, which is how one table encodes the piece's rotations. Reached computers are tallied ($0087-$0089) and the result is compared against the level's computer count at $00CC ($9519-$9537). Excerpt: `raw/excerpt-trampoline.txt`.

### 4. Sound is Shiru's FamiTone2, and the pad reader defends against it

The music/SFX engine sits at $98C5-$9D1D: channel state in RAM $0200-$027F, a pattern-stream decoder at $9B00 whose byte classes are `<$40` note, `$80-$BF`/`$C0+` control classes, `$FE` loop-back, `$FF` jump (classic FamiTone2 stream format), a note-period table at $9D1E, and a DPCM sample player at $9BC1 that writes $4010-$4013 directly. It is called from the NMI handler ($8A7C) and from the frame-wait loop ($8A31), so music tempo is locked to vblank. The joypad poller at $9797 reads each pad **three times** and majority-votes the result — the standard defence against the NES DMC channel corrupting controller reads while samples play, which matters precisely because this engine uses DPCM.

### 5. Small, honest footprint — and the usual client-side secret lesson

One 40,976-byte file holds the entire game: ~26 KB used PRG, 235 unique CHR tiles, a version string with a build date, and every "secret" (all 50 passcodes, the cheat prefix) sitting in cleartext-equivalent packed BCD that took one table dump to recover. Nothing is encrypted or obfuscated; on a 2 KB-RAM machine there was no budget for it, and there did not need to be — until someone dumps the table.

## Cool factor

A game about wiring up a LAN, written in C (cc65 + neslib, judging by the library layout at $8000-$9D1D) for a 1989 console with no networking, whose final level's password is the part number of its own CPU. And its interrupt design is genuinely elegant: a RAM trampoline armed RTI-first is the 6502 version of safe live patching.

## Profitable angle

- **Cloneable core for Navid's own games:** findings 2+3 are a complete puzzle-game kernel in about 2 KB of ideas — nibble-packed port masks + BFS connectivity check + packed-BCD level codes. That drops straight into Toronto 3D / Bird Game 3 as a "rewire the substation" minigame, or as a K67 easter egg (a `k67 lan` mini-puzzle whose level-50 code is, obviously, 6502).
- **Interview-grade story:** "the NMI vector points at RAM" is a memorable way to explain handler indirection, two-phase commit ordering, and why write order matters in concurrent systems — the same reasoning as safe config swaps and blue/green deploys in his DevOps work.
- **Reusable security/QA lesson:** passcodes in a shipped binary are public the moment anyone dumps one table — the retro twin of the K67 release-exposure audit (Dec 5 run) and a clean anecdote for pickle-sentry: secrets do not belong in client artifacts, and a 100-byte table is all it takes to prove it.

## Raw outputs

`raw/` contains: `lan_master.nes` (the ROM), `sha256.txt`, `rom-check.txt`, `extracted/prg.bin` + `extracted/chr.bin`, `lan-listing.txt` (Ghidra, 2,891 instructions / 64 functions), `ghidra.log`, `excerpt-trampoline.txt`, `vector-analysis.txt`, `nmi-trampoline-hunt.txt`, `trampoline-bytes.txt`, `strings-and-stats.txt`, `data-tables.txt`, `rodata-context.txt`, `rng-and-data.txt`, `passcode-hunt.txt`, `passcode-table.txt` (all 50 codes), `DumpListing.java`.

Note: an earlier probe clone of the gbdev/database repo in /tmp was flagged by an execution-risk check and was **not** used — no file from it was copied, run, or analysed. The ROM analysed here came from the FredyGames bundle URL found in that site's own page source, a separate clean download.
