import struct, datetime, re
img=open("combined.img","rb").read()
p1=img[262144:262144+16777216]
p2=img[17301504:17301504+109051904]
fmt="<IIIIIHHHHHHQQQQQQQQ"; print("sb size", struct.calcsize(fmt))
sb=struct.unpack(fmt, p2[:96])
keys=["magic","inodes","mkfs_time","block_size","fragments","compression_id","block_log","flags","no_ids","ver_major","ver_minor","root_inode_ref","bytes_used","id_table_start","xattr_table_start","inode_table_start","dir_table_start","fragment_table_start","export_table_start"]
for kk,v in zip(keys,sb):
    ex=f" ({datetime.datetime.utcfromtimestamp(v)} UTC)" if kk=='mkfs_time' else ""
    print(f"squashfs {kk} = {v}{ex}")
print("compression map 1=gzip,2=lzma,3=lzo,4=xz,5=lz4,6=zstd")
print("\npart1 scans:")
for needle in [b'menuentry', b'OpenWrt', b'root=', b'grub.cfg', b'vmlinuz', b'FAT12', b'FAT16', b'msdos', b'linux /', b'set root', b'console=']:
    idxs=[m.start() for m in re.finditer(re.escape(needle), p1)][:5]
    print(needle, idxs)
# dump text around menuentry
i=p1.find(b'menuentry')
if i>=0: print("\ngrub.cfg region:\n", p1[max(0,i-500):i+800].decode('utf-8','replace'))
# nonzero map of part1 in 64k blocks
nz=[n for n in range(0,len(p1),65536) if any(p1[n:n+65536])]
print("\npart1 nonzero 64KiB blocks (offset,count):", nz[:40], "total nonzero blocks", len(nz), "of", len(p1)//65536)
# ext magic check at 1080
print("part1 ext magic @1024+56:", p1[1080:1082].hex(), "(53ef = ext2/3/4)")
print("part2 tail beyond bytes_used zeros?", p2[sb[13]:sb[13]+64].hex() if False else "")
bu=sb[keys.index('bytes_used')]; print("squashfs bytes_used", bu, "partition size", len(p2), "tail bytes after fs:", len(p2)-bu, "tail all zero:", not any(p2[bu:]))
