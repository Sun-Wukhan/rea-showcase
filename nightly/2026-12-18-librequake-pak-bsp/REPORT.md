# LibreQuake v0.09-beta: PAK and BSP teardown (retry of the stalled Dec 17 run)

Target: LibreQuake v0.09-beta (released 2025-11-05), `full.zip` from the official GitHub release of lavenderdotpet/LibreQuake. LibreQuake is the Freedoom of Quake: a fully free replacement game dataset (maps, models, sounds, QuakeC logic) that runs on any Quake engine. Category (f), data-format teardown. Legal basis: open-source project, official release asset.

SHA-256 of full.zip: 623e463b35811216244f9ba15e0c45abc1765288650b5e3d36a899b35e4bcf3d (115,678,161 bytes, ZIP integrity verified with testzip; yesterday's attempt died on a truncated 32 MB download of this same asset, which is why run 2026-12-17 produced no report).

## Method

Pure-Python structural parsers written for this run (raw/parse_pak_bsp.py, raw/parse2.py, plus the verify*.txt passes):

- PAK: parse the PACK header and 64-byte directory entries, check every entry for bounds and overlap, inventory by extension.
- BSP v29: parse all 15 lumps, check lump bounds and header overlap, validate leaf visofs ranges, model headnode references, and parse the entity lump into classname counts.
- BSP2: after one map failed every v29 check, identify the format from its magic and re-parse with the widened BSP2 record layouts (float bounding boxes, 32-bit indices).
- Cross-checks: SHA-256 every loose .bsp in the zip against every .bsp inside both PAKs; byte-diff the same-size placeholder maps; read the progs.dat and gfx.wad headers.

Corpus: pak0.pak (370 entries, 94,730,968 bytes) and pak1.pak (106 entries, 100,635,264 bytes), 54 BSP maps in total, 19,120 entities across 90 distinct classnames, plus 13 loose deathmatch maps shipped outside the PAKs.

## Findings

1. One map in 54 is a different file format, and a v29 parser reads it as garbage. maps/lq_e2m4.bsp (in pak1.pak, 8,543,692 bytes, the second-largest map in the game) does not start with version integer 29. It starts with the ASCII magic "BSP2", the extended-limits format from the Remake Quake project. Parsed as v29 it produces nonsense: 17,727 leaf records with out-of-range visibility offsets and "contents" values that are actually float bit patterns (for example 1140850688 = 0x44000000 = 512.0f). Re-parsed with BSP2 record sizes (node 44 bytes, leaf 44 bytes with float mins/maxs, clipnode 12 bytes, face 28 bytes, model 64 bytes) it is perfectly clean: 18,567 leafs, 21,476 nodes, 132,554 clipnodes, 22,932 faces, 276 models, every visofs in range, zero bad headnode references. Practical consequence: any engine or tool without BSP2 support cannot load Episode 2 Map 4, and any BSP validator that assumes v29 will falsely condemn the file. Format detection has to key off the magic, not the extension or the lump layout, because the 15-lump directory sits at the same offset in both formats.

2. Eleven episode maps are placeholders wearing real map names. lq_e1m6, lq_e2m1, lq_e2m6, lq_e2m7, lq_e3m5, lq_e3m7, lq_e4m2, lq_e4m6, lq_e4m7, lq_e4m8 and lq_end each carry only 11 to 15 entities (worldspawn, a player start, a few lights), against 497 to 1,805 entities in finished maps like lq_e2m5. Three of them (lq_e4m2, lq_e4m6, lq_e4m8) are exactly 155,912 bytes with identical lump counts, but they are not byte copies: lq_e4m2 and lq_e4m6 differ in 11,846 bytes across the texture and vertex region, so they are siblings from a shared template, not duplicates. The game ships four episodes of slots, and roughly a third of the episode slots are scaffolding. That is the honest state of a 0.09-beta, and it is measurable from the release artifact alone, no source repo needed.

3. The other tiny maps are not placeholders at all. Thirteen maps named b_shell0/1, b_nail0/1, b_rock0/1, b_batt0/1, b_bh10/25/100, b_explob and b_exbox2 have 1 to 6 entities and 14 to 125 faces. These are Quake's pickup brush models: the ammo boxes and health packs are themselves miniature BSPs referenced by the item entities, exactly as in id's original data layout. A size-based "unfinished content" heuristic that does not know the b_ prefix convention would flag 13 good files to find the 11 real stubs.

4. Everything else is structurally clean, and the gameplay logic is two small files. Across the 53 genuine v29 maps: zero out-of-bounds lumps, zero lumps overlapping the header, zero bad model headnode references, and every leaf visofs either -1 (no visibility data, 39,691 leafs) or inside the visibility lump. The entire game's behaviour lives in pak0.pak as progs.dat (331,814 bytes, QuakeC version 6, CRC 5927) plus qwprogs.dat (151,150 bytes, CRC 54730) for QuakeWorld servers; the 2D graphics live in gfx.wad, a WAD2 archive of 149 lumps. Sound dominates the bytes: 221 .wav files across both PAKs.

5. Release hygiene details an engine will happily leak. Every map's worldspawn entity still carries the build machine's relative texture path, "wad" "../../../../texture-wads/lq_dev.wad;..." pointing four directories up from wherever the mapper's project sat. Harmless in play, but it is build-environment metadata baked into all 54 shipped maps. Separately, the 13 deathmatch maps (lqdm1 to lqdm13, with coloured .lit lighting files) ship loose in the zip's maps/ folder and are byte-identical to nothing inside either PAK (0 of 13 hashes match a PAK entry): they exist only as loose files, which in Quake's filesystem take precedence over PAK contents, so the full.zip layout is itself part of the install semantics.

## Cool factor

A complete, playable, legally free Quake hides two different generations of the BSP format inside one pair of archives, and the only way to notice is to parse the bytes: the odd map out announces itself with four ASCII bytes, then quietly corrupts every statistic a v29-only tool reports. The dataset also grades itself: entity counts separate finished maps, template placeholders and pickup models into three clean bands with no source access at all.

## Profitable angle

- Interview-grade story: "my validator flagged 17,727 corrupt visibility offsets; the file was fine, my format assumption was wrong" is a compact, true story about magic-first format detection and not trusting your own parser's output. Directly reusable in the REA showcase.
- Transferable QA technique: structural validation of shipped game data (lump bounds, reference ranges, entity census) is exactly the release-exposure audit pattern from the K67 run, applied to data instead of code. The same checker shape works on WAD, PAK and BSP, which is three of Navid's nightly formats now covered by one approach.
- Bird Game 3 / Toronto 3D: the placeholder census is a cheap release gate. Counting entities or actors per shipped level and flagging template-sized outliers would catch an unfinished level shipping in a build, and the b_ model lesson applies too: know your naming conventions before your own audit flags good files.
- Engine compatibility note worth reusing: if Navid ever ships content for multiple Quake-family or Godot export targets, a magic-and-version census of the shipped artifacts is a five-minute check that catches the one file in fifty-four that half the runtimes cannot load.

## Raw outputs

- raw/full.zip: the verified release asset analysed.
- raw/parse_pak_bsp.py and raw/parse.txt: first-pass PAK and v29 BSP parser and its output (this is the pass that misread lq_e2m4, kept deliberately as evidence).
- raw/parse2.py and raw/parse2.txt: entity census, stub detection, progs.dat and gfx.wad headers, loose-vs-PAK hash comparison.
- raw/verify.txt, raw/verify2.txt, raw/verify3.txt, raw/verify4.txt, raw/verify5.txt: the follow-up passes: identical-hash groups, visofs distribution per map, the BSP2 identification, lump-by-lump divisibility checks, and the clean BSP2 re-parse of lq_e2m4.
