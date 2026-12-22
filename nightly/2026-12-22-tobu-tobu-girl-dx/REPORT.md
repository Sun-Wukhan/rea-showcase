# Tobu Tobu Girl Deluxe (tobudx.gb): Game Boy homebrew ROM teardown

Date: 2026-12-22 · Category: (b) homebrew/retro game ROM
Target: `tobudx.gb`, 262,144 bytes, SHA-256 `0a0e8018dbbc8d7f8cd99f05e7cdc7b4cc9e358ecfe9377ebfb2291a84c6e310`

## What it is

Tobu Tobu Girl Deluxe (Tangram Games, 2019) is a free, open-source arcade platformer for the original Game Boy: bounce, dash and flap up a vertical shaft after your cat. Code is MIT, assets CC BY 4.0. Source: `SimonLarsen/tobutobugirl-dx` on GitHub; the ROM is distributed free via itch.io and mirrored by gbdev's Homebrew Hub. This copy came from the gbdev/database repo (the Homebrew Hub's own data), and its SHA-256 matches the checksum published independently in the cartouche project's THIRD_PARTY_NOTICES.md, so the bytes are verified against two separate redistributors of the authors' release.

## Method

- Header, checksum, vector and bank-map analysis in Python (`raw/analyze_gb.py`, output `raw/analysis.txt`).
- Cross-reference against the authors' own source tree and the linker symbol file they ship in it (`raw/source-dx/tobudx.sym`, 909 lines, 182 parsed symbols plus area markers), plus the Makefile/songs.mk bank assignments. Every binary claim below is anchored to a byte offset, a symbol, or both.

## Findings

1. **The cartridge header is fully self-consistent, and it describes a triple-platform cart.** Title `TOBUDX`, entry point NOP + JP $0150, Nintendo logo bytes match. Header checksum stored 0x52, recomputed 0x52. Global checksum stored 0x9608, recomputed 0x9608. CGB flag is 0x80 (runs on DMG, enhanced on GBC), SGB flag is 0x03 (Super Game Boy features on), cart type 0x03 (MBC1 + RAM + BATTERY), ROM size byte 0x03 (256 KiB, 16 banks), RAM size byte 0x02 (8 KiB battery SRAM). One ROM file serves three hardware generations.

2. **The save system is 128 used bytes of an 8 KiB SRAM, guarded by an ASCII magic.** `initRAM` (source `init.c`, object assigned to ROM bank 10) enables MBC1 RAM, compares SRAM bytes 120-127 against the constant string `TOBUTOBU`, and wipes/reinitialises the save if the signature mismatches. The constant sits in the ROM at bank 10, $64A1 (file offset 0x2A4A1), exactly where the Makefile puts init.o. Layout (from `ram.c`): five high-score slots per level at 16-byte strides for levels 1-4 (2 bytes per record: seconds, score), 4-byte records for level 5 at offset 64, minigame time at 100-101, dash-counter option at 102, signature at 120. 98% of the battery RAM the header advertises is never used.

3. **All five interrupt vectors are the same 8-byte trampoline into WRAM.** VBlank ($40), LCD STAT ($48), Timer ($50), Serial ($58) and Joypad ($60) each run `push hl; ld hl, $C25D / $C26D / $C27D / $C28D / $C29D; jp $0067`. The real handlers are function pointers in work RAM (BSS base $C254 per the sym file), spaced 16 bytes apart, dispatched through shared code at $0067 in the RST page. Handlers can be swapped at runtime without touching ROM, which is how GBDK makes one binary behave differently per game state.

4. **The bank map is a clean functional split, and the music takes the last quarter of the cart.** Bank 0 (entropy 6.73) holds home code: the RLE decompressor `_set_bkg_data_rle` at $1165 and the fixed-point trig helpers `_cos32_64` ($1307), `_cos16_32_diff` ($1347), `_cos4_16` ($1367). Banks 2 and 4-7 are graphics-heavy (39-51% 0xFF, entropy 3.6-4.8: sparse tile data). Banks 12-15 are the soundtrack: songs.mk assigns MMLBANK 12-15 to 20+ songs and jingles compiled from MML text by the author's own mmlgb driver, and those banks measure dense with almost no zero bytes (0.8-1.7%), consistent with packed note streams. The raw MBC1 bank-select opcode scan (`ld ($2000),a`) finds only 2 literal sites because GBDK routes switching through its home-bank runtime, not inline writes.

5. **The SGB support is real code, not a header flag.** The sym file lists 21 SGB symbols in bank 1, including full border transfer packets (`_SGB_BORDER_CHR_TRN1/2` at $6451/$6461, `_SGB_BORDER_PCT_TRN` at $6471), palette and attribute-block packets per screen, freeze/unfreeze, and the MLT_REQ multiplayer probe (`_SGB_MLT_REQ1/2`, `_sgb_check2` at $6524) the game uses to detect SGB hardware, all sent through `_sgb_send_packet` at bank 0, $3968. The GBC path is parallel, not patched-on: nearly every screen ships a `_dx` twin asset (backgrounds, HUD, win screens, palettes), selected at runtime when CGB mode is detected.

## Cool factor

A 2019 game for a 1989 handheld that feature-detects three hardware generations at boot, hot-swaps its interrupt handlers through RAM, stores its entire persistent state in 128 bytes behind an ASCII magic word, and packs 20 songs written in a text music language into the last 64 KiB. The authors also shipped the symbol file and full source, which makes it a rare ROM you can reverse engineer and then verify against ground truth line by line.

## Profitable angle

- Interview-grade story: "I verified a shipped ROM byte-for-byte, checksums, bank map, save format and all, then confirmed every finding against the authors' own symbol file" is the REA showcase pattern (evidence first, ground truth second) applied to a new domain.
- Directly reusable in Bird Game 3 and the Toronto project: the RLE tilemap scheme (`_set_bkg_data_rle`, bank 0 $1165) and the 128-byte magic-guarded save layout are both small, proven patterns for fitting content and persistence into tight budgets.
- The save-signature pattern generalises: a magic + wipe-on-mismatch init is a tidy, auditable integrity check for any embedded or offline-first state store, including the trust network's local wallet storage.

## Raw outputs

`raw/` contains `tobudx.gb`, `analyze_gb.py`, `analysis.txt`, `sha256.txt`, `game.json` (Homebrew Hub metadata), and `source-dx/` (the authors' source clone used for cross-reference, including `tobudx.sym`).
