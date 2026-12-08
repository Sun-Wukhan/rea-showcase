# RE Nightly: OpenWrt 24.10.2 x86-64 firmware (router firmware teardown)

**Target:** `openwrt-24.10.2-x86-64-generic-squashfs-combined.img.gz` plus the matching standalone `generic-kernel.bin` and `rootfs.tar.gz`, all from the official OpenWrt 24.10.2 release directory (downloads.openwrt.org/releases/24.10.2/targets/x86/64/)
**Category:** (d) router / IoT firmware
**SHA-256:** every downloaded file MATCHES the hash published in the official release index: combined image `2bceffbd…`, kernel `179d7164…`, rootfs tar `5f3725bb…`, manifest `9a90fbbc…`, profiles.json, version.buildinfo and config.buildinfo also match (full record in `raw/sha256.txt`). Decompressed disk image: 126,353,408 bytes, `1eef7162…`. The 12 MB image, the 126 MB carved disk and the extracted rootfs were deleted after analysis to keep this folder lean (172 KB total); hashes plus the official URL above are the reproducibility path.
**Legal basis:** OpenWrt is GPL open-source router firmware, published by the project for device owners. No vendor-proprietary firmware, no dumps.

## Method / commands

```bash
# download the 7 release files, verify each SHA-256 against the official index (all MATCH)
gzip -dc ...-squashfs-combined.img.gz > combined.img     # note: "trailing garbage ignored" - Finding 2
python3 raw/parse_partitions.py    # hand-written MBR parser + bzImage header read
python3 raw/parse_squashfs_grub.py # hand-written SquashFS superblock parser + GRUB config scan
debugfs -R "ls -l /boot" part1.bin # read the ext2 boot partition without mounting
debugfs -R "dump /boot/vmlinuz vmlinuz-extracted" part1.bin   # then sha256 vs standalone kernel.bin
tar -xzf rootfs.tar.gz             # the project's own rootfs export, used as the file-level inventory
source ~/workspace/rea-test/rea-env.sh
rea inspect-binary-hardening rootfs/sbin/ubusd     # + procd, dropbear, busybox (REA 6.10.1)
```

## Findings

### 1. The whole boot chain verifies byte-for-byte, and it is tiny
The disk image is a plain MBR disk (boot signature `55aa`, disk signature `cd0d6008`). Partition 1 (boot flag 0x80, type 0x83, LBA 512, 16 MiB) is an ext2 filesystem holding exactly five files: GRUB `boot.img` (512 bytes), `core.img` (153,412), `grub.cfg` (471), `lost+found`, and `/boot/vmlinuz` (5,751,808 bytes). That vmlinuz is **byte-identical to the standalone `generic-kernel.bin`** from the same release (same SHA-256, `cmp` clean). `grub.cfg` was recovered verbatim from inside the partition: serial console at 115200, 5-second timeout, two entries (normal and failsafe), both booting `linux /boot/vmlinuz root=PARTUUID=cd0d6008-02 rootwait console=tty1 console=ttyS0,115200n8 noinitrd` — the PARTUUID prefix is exactly the MBR disk signature, and `noinitrd` confirms the root filesystem is mounted directly. Kernel is **6.6.93**: `/lib/modules/6.6.93` in the rootfs, and the bzImage carries the string `6.6.93 (builder@buildhost) #0 SMP Mon Jun 23 20:40:36 2025`, which is the same minute as the SquashFS build time in Finding 3. One build, every artifact timestamped alike.

### 2. The .img.gz has a 34-byte trailer outside the gzip stream, and it literally says "# fake certificate"
`gzip -dc` reports "decompression OK, trailing garbage ignored" and Python's `gzip.decompress()` refuses the file outright (`BadGzipFile`, magic `b'# '`). Isolating the bytes after the gzip member with `zlib.decompressobj` gives exactly **34 bytes** (kept as `raw/trailing-after-gzip.bin`, SHA-256 `8900c7ed…`): the 18 ASCII bytes `# fake certificate`, then `FWx0`, then 12 binary bytes (`fc f1 3c 1d` followed by zeros and a trailing `22`). The rootfs itself shows why an image is expected to carry something there: `/lib/upgrade/fwtool.sh` extracts an image signature with `fwtool -q -s /tmp/sysupgrade.ucert` and verifies it with `ucert -V` before sysupgrade will trust an image. So the release pipeline appends a certificate slot after the payload, and for this generic x86 image what sits in that slot reads as a placeholder rather than a real certificate. Interpretation flagged as such: the bytes and the fwtool/ucert mechanism are evidence; that this specific trailer is the (dummy) signature slot is the consistent reading, not a proven one. The practical bug is real either way: any tool that feeds this official image to a strict gzip reader (Python `gzip.decompress`, some CI artifact steps) breaks on a vendor file that `gzip -dc` accepts.

### 3. The 120.5 MiB disk is 82% zeros, on purpose: a 5.7 MiB SquashFS in a 104 MiB partition
Partition 2 (LBA 33,792, 109,051,904 bytes) starts with a SquashFS 4.0 superblock, parsed field by field: XZ compression (id 4), 256 KiB blocks, **1,567 inodes**, 47 fragments, built **2025-06-23 20:40:36 UTC**, and `bytes_used` of only **5,955,418**. Everything after that offset to the end of the disk is zero (last non-zero byte of the whole 126 MB image is at offset 23,256,916; 103,096,491 trailing zero bytes). That empty space is the design, not waste: the root partition is sized for the writable overlay and future sysupgrades, while the read-only system itself is under 6 MB compressed. The project's own `rootfs.tar.gz` export of the same system inventories 954 files, 215 symlinks and 111 directories (1,280 tar entries) and **129 opkg packages** (manifest in `raw/rootfs-inventory.txt`). Note the honest gap: 1,567 SquashFS inodes vs 1,280 tar entries was not reconciled — no `unsquashfs` or Python SquashFS library was installable on this box, so the SquashFS file listing itself was not enumerated; the superblock numbers and the tar inventory are reported as the two separate measurements they are.

### 4. The default attack surface, read straight out of the shipped configs
Enabled at boot (from `etc/rc.d`): dropbear SSH, uhttpd/LuCI web, dnsmasq, odhcpd, firewall, rpcd, cron, sysntpd. The shipped defaults are a deliberate LAN-trust model:
- `etc/shadow`: **root has an empty password field** (`root:::0:99999:7:::`), and `etc/config/dropbear` ships `PasswordAuth 'on'`, `RootPasswordAuth 'on'`, port 22.
- `etc/config/uhttpd`: LuCI listens on `0.0.0.0:80`, `[::]:80`, `0.0.0.0:443`, `[::]:443` with `redirect_https 0` (plain HTTP is not redirected to HTTPS).
- The compensating control is `etc/config/firewall` (firewall4/nftables, `nft` binary present): defaults `input REJECT, forward REJECT, syn_flood 1`; the WAN zone is `input REJECT` with NAT masquerade, and the only WAN-side accepts are DHCP/DHCPv6 renewals, ping, IGMP/MLD and essential ICMPv6. LAN zone input is ACCEPT, so the empty-password, HTTP-admin posture is only safe because the firewall keeps the WAN side shut — flash this on a bridged or LAN-exposed port and the posture is exactly as open as it looks.
- One clean hardening fact: **zero setuid/setgid files in the entire rootfs** (`find -perm -4000/-2000` returns nothing).
- Default LAN is generated at first boot, not shipped: `etc/board.d/99-default_network` assigns eth0 to LAN and eth1 (if present) to WAN.

### 5. REA hardening: the daemons are fully hardened, BusyBox is the exception, and everything is sstrip'd
REA `inspect-binary-hardening` on four binaries extracted from the rootfs (all musl, dynamically linked, **no section headers** — OpenWrt's `sstrip`, so REA reports `stripped: unknown` rather than guessing):
- `ubusd` (32,970 bytes, the IPC bus daemon; evidence `ev_9dee150e9f9e72aa1e000328731417271fc82c655de9f299fd8bfccaa234ffb4`): PIE enabled, NX enabled, full RELRO (PT_GNU_RELRO + BIND_NOW), stack protector enabled, no RPATH/RUNPATH. Its strings confirm the design in one line: it listens on the Unix socket `/var/run/ubus/ubus.sock` and speaks `ubus.object.add` / `ubus.object.remove`.
- `procd` (PID 1; evidence `ev_28375dc9ddf4705062cf4a4de52f708a050a131a1affc1232739ba00b3e06707`): same full profile. Its strings show it invokes `/sbin/ujail` (the jail helper; `procd-ujail` is a separate opkg package) and `/usr/libexec/validate_firmware_image`, and it probes `/.dockerenv` and `/pantavisor`, i.e. PID 1 detects container environments.
- `dropbear` (evidence `ev_2b2513f9e33e439149df50b29d7f67bce7970bba27a177f3715d2453e42d945d`): same full profile.
- `busybox` (evidence `ev_560000dc870580843aec402219fbaa31fd289eaa4df41055e1d1eedd9d15345e`): NX, RELRO and stack protector enabled, but **PIE disabled** (ET_EXEC) — the one binary that runs as dozens of core utilities is the one without ASLR-friendly layout.

## Cool factor

A complete, modern router operating system — kernel, bootloader, web admin, SSH, DNS/DHCP, nftables firewall, package manager — fits in a 5.7 MB read-only filesystem, boots from a two-entry GRUB config you can read out of the image with `debugfs`, and every layer of it (release hash, disk signature vs PARTUUID, embedded kernel vs standalone kernel, build timestamps) cross-checks against every other layer. And the official download still manages to break Python's gzip module with a 34-byte trailer that announces itself as a fake certificate.

## Profitable angle

1. **A reusable firmware / golden-image audit recipe for DevOps and QA work:** verify the published hash, carve the partitions, parse the filesystem superblock, extract and hash the embedded kernel against the standalone artifact, then audit the shipped (not source) configs and run REA hardening on the daemons. That is a one-afternoon pipeline that works on any vendor image a client hands over, and "I tore down OpenWrt's official image and verified its boot chain byte-for-byte" is a concrete interview story with receipts in `raw/`.
2. **A signing design worth borrowing for Navid's own releases:** OpenWrt's sysupgrade path refuses to trust an image until `fwtool` extracts an appended `ucert` signature and `ucert -V` verifies it against keys baked into the running firmware (`/lib/upgrade/fwtool.sh`, `/usr/libexec/validate_firmware_image`). K67's releases currently ship with no appended metadata or signature at all (Dec 5 run); the fwtool pattern — metadata and signature appended after the payload, verified by the updater before anything is written — is the transferable blueprint, and Finding 2's placeholder trailer is the cautionary half of the same lesson: a signature slot nobody fills is worse than none, because tooling assumes it means something.
3. **pickle-sentry-adjacent parser lesson:** Finding 2 is the mirror image of the Freedoom WAD lesson. There, the parser trusted the data; here, two standard tools disagree about the same official file (`gzip -dc` tolerates the trailer, Python's `gzip.decompress` rejects the whole file). Any artifact-ingesting tool Navid ships should state its trailing-data policy explicitly, and this 34-byte file is a ready-made regression test.

## Raw outputs

`raw/` in this folder: `sha256.txt` (all hashes, incl. the trailer), `firmware-parse.txt` and `partition-detail.txt` (MBR, ext2, SquashFS superblock and GRUB scan output), `parse_partitions.py` and `parse_squashfs_grub.py` (the parsers), `trailing-after-gzip.bin` (the 34-byte trailer itself), `rootfs-inventory.txt` (services, accounts, setuid scan, package list), `rootfs-tar-listing.txt` (all 1,280 tar entries), `default-configs.txt` (firewall, dropbear, uhttpd, board defaults verbatim), `binary-strings.txt` (ubusd/procd strings, upgrade scripts), and `rea-ubusd-hardening.txt`, `rea-procd-hardening.txt`, `rea-dropbear-hardening.txt`, `rea-busybox-hardening.txt` (REA evidence, IDs in Finding 5).
