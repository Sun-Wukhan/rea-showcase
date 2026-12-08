# RE Nightly: Freedoom 0.13.0 WADs (data-format teardown)

**Target:** `freedoom1.wad` and `freedoom2.wad` from Freedoom 0.13.0 (official GitHub release zip)
**Category:** (f) WAD / data-format teardown
**SHA-256:** zip `3f9b264f3e3ce503b4fb7f6bdcb1f419d93c7b546f4df3e874dd878db9688f59`; freedoom1.wad `7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d`; freedoom2.wad `a8772e088847032510d97ba2312406a6998f21cbab44d4ff10696faa9c0ecd4b` (full record in `raw/sha256.txt`; the 24 MB zip and 28 MB WADs were deleted after parsing to keep this folder lean, hashes and the release URL above are the reproducibility path)
**Legal basis:** Freedoom is a free, BSD-licensed IWAD project, downloaded from its own official release. No commercial DOOM assets.

## Method / commands

```bash
# download official release zip from github.com/freedoom/freedoom (v0.13.0), unzip
python3 raw/parse_wad.py   # self-written 12-byte header + 16-byte directory parser, no external WAD library
# plus a second pass (raw/extra-formats.txt) for PLAYPAL / COLORMAP / PNAMES / TEXTURE1 / patch headers
# and a bounds check: every lump offset+size inside the file, no overlapping non-empty spans
```

The WAD format is the whole lesson in miniature: a 12-byte header (`IWAD`, lump count, directory offset), then all data concatenated with no alignment, then a directory of 16-byte records (offset, size, 8-char name) at the end of the file. Names, not paths or IDs, are the only addressing.

## Findings

### 1. Two complete games in two flat files, verified structurally sound
freedoom1.wad: `IWAD`, 3,163 lumps, directory at 28,744,468, and directory end lands exactly on EOF (28,795,076 bytes). freedoom2.wad: 3,610 lumps, same exact fit (28,787,748 bytes). Bounds check on both: **0 out-of-bounds lumps, 0 overlapping non-empty spans**. Namespace markers do the filing: 247 flats between `F_START`/`F_END` in each, 854 sprite lumps in freedoom1 and 1,351 in freedoom2 between `S_START`/`S_END`. Zero-size marker lumps are the folders; everything else is convention over one flat namespace.

### 2. 68 maps, each a fixed 10-lump sequence with a precomputed BSP tree, REJECT matrix and BLOCKMAP
freedoom1 carries 36 maps (`E1M1` to `E4M9`), freedoom2 carries 32 (`MAP01` to `MAP32`). Every map is the map marker followed by exactly `THINGS, LINEDEFS, SIDEDEFS, VERTEXES, SEGS, SSECTORS, NODES, SECTORS, REJECT, BLOCKMAP`, and every lump size is an exact multiple of its fixed record size (THINGS 10, LINEDEFS 14, SIDEDEFS 30, VERTEXES 4, SEGS 12, SSECTORS 4, NODES 28, SECTORS 26 bytes) with no exceptions across all 68 maps. The engine does almost no runtime geometry work: `NODES` is a prebuilt BSP tree (E1M1: 681 nodes; root node partition line from (792, 64) with direction (-643, 0), children 453 and 679, the high bit of a child index being the subsector flag), `REJECT` is a precomputed sector-by-sector visibility bitmatrix (E1M1: 182 sectors, 4,141 bytes, exactly ceil(182 squared / 8); MAP01: 211 sectors, 5,566 bytes, also exact), and `BLOCKMAP` is a prebuilt collision grid. SIDEDEFS dominate storage: the single largest lumps in both files (up to 312,360 bytes in freedoom2).

### 3. Playable levels decode in a few lines, and the numbers check out against the game
E1M1: 292 THINGS, player start (type 1) at (-416, 256) facing angle 0, most common types 2014 (30, armour bonus), 2015 (22), 2035 (22, explosive barrel), 3001 (18, imp-class monster); 1,196 vertexes, 1,175 linedefs, 182 sectors. MAP01 in freedoom2: 200 THINGS, player start at (-192, -192), 1,189 vertexes, 1,274 linedefs, 211 sectors. Nothing is compressed or encrypted anywhere in either file: a ~90-line Python parser recovers every level completely.

### 4. Graphics are three layered indirection tables, all internally consistent
`PLAYPAL` is 10,752 bytes = 14 palettes of 768 bytes (256 RGB colours; the extra palettes are the damage/pain and pickup tints). `COLORMAP` is 8,704 bytes = 34 light-level maps of 256 bytes. Walls go name to number to pixels: `PNAMES` lists 1,049 patch names in freedoom1 (1,054 in freedoom2, size exactly 4 + count x 8 in both), `TEXTURE1` composes them into 801 named textures (963 in freedoom2; first entry `AASTINKY`, 32x72). Sprites and wall patches share one column-post format: `PLAYA1` header reads 36x56 with anchor offset (18, 54), and its first column offset (152) sits inside its 1,680-byte lump. An embedded plain-text `DEHACKED` lump (20,938 bytes, "Patch File for DeHackEd v3.0, Doom version = 19") patches game behaviour from inside the data file, plus a `GENMIDI` lump (11,908 bytes) carrying the MIDI instrument bank.

### 5. The format's trust model is the security lesson: the parser believes the directory completely
There are no checksums, no signatures, no per-lump type tags and no bounds metadata beyond the directory's own offset/size pairs. A WAD parser that trusts a lump size, a `TEXTURE1` offset table, a patch column offset or a `NODES` child index without validating it against the file length is a ready-made out-of-bounds read/write, which is exactly the historical bug class in DOOM source ports handling untrusted PWADs. Freedoom's own files are clean (Finding 1), so they make a perfect known-good corpus: any WAD parser or fuzzer can diff its behaviour against these verified counts first.

## Cool factor

A 1993 container design (header at the front, index at the back, names as addresses, zero compression) still ships two complete modern games in 2024, and every subsystem an engine needs (levels, BSP visibility, collision grids, palettes, light maps, texture composition, music, even behaviour patches) is a named lump you can pull apart with `struct.unpack` and verify to the byte. The REJECT check is the satisfying part: a 30-year-old precomputation whose expected size you can predict from first principles and match exactly, 68 times in a row.

## Profitable angle

1. **Direct transfer to Toronto 3D / Grand Theft Toronto:** WAD is the canonical example of chunked, name-addressed level data with precomputed spatial structures. The BSP + BLOCKMAP + REJECT trio is the same trade Toronto 3D is making with its 696 chunk files: pay storage and build time so runtime streaming stays cheap. A Godot-side WAD-style directory (one index at the end, fixed-size records, precomputed visibility) is a concrete design worth borrowing for chunk metadata.
2. **pickle-sentry pattern, in reverse:** pickle-sentry exists because a data format was trusted as code. WAD shows the safer sibling: a pure-data format with fixed records is fully validatable (record-size multiples, directory bounds, offset tables inside their lump), and Finding 5's checklist is a reusable validator spec for any chunked format Navid ships, including Bird Game 3 level files (the rea-examples crash-trace demo was a broken level loader; a WAD-style validator would have caught that class at load).
3. **Interview-grade story:** "I reverse engineered Freedoom's IWADs with a hand-written parser and verified 68 maps' BSP trees and visibility matrices to the byte" is a compact, verifiable data-formats story, and the parser in `raw/` is the receipt.

## Raw outputs

`raw/` in this folder: `parse_wad.py` (the parser), `parse-output.txt` (full per-WAD, per-map output), `extra-formats.txt` (PLAYPAL/COLORMAP/PNAMES/TEXTURE1/patch headers plus the bounds check), `freedoom1.wad.directory.tsv` and `freedoom2.wad.directory.tsv` (complete lump directories, 3,163 and 3,610 rows), `sha256.txt`.
