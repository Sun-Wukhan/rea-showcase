import struct, hashlib, re, datetime, os
img=open("combined.img","rb").read()
print(f"combined.img: {len(img)} bytes = {len(img)/1048576:.1f} MiB, sha256={hashlib.sha256(img).hexdigest()}")
print(f"boot signature: {img[510:512].hex()}")
parts=[]
for i in range(4):
    e=img[446+i*16:446+(i+1)*16]
    boot,ptype=e[0],e[4]; lba,sectors=struct.unpack("<II",e[8:16])
    if ptype:
        parts.append((i+1,boot,ptype,lba,sectors)); print(f"MBR part {i+1}: boot=0x{boot:02x} type=0x{ptype:02x} ({'FAT/EFI-ish' if ptype==0x83 else ptype}) start_lba={lba} sectors={sectors} bytes={sectors*512} offset={lba*512}")
# GRUB check first bytes
print("first 64 bytes hex:", img[:64].hex())
print("GRUB magic search:", img[:1048576].find(b'GRUB'), img[:512].find(b'GRUB'))
for idx,boot,ptype,lba,sectors in parts:
    off=lba*512; data=img[off:off+sectors*512]; open(f"part{idx}.bin","wb").write(data)
    print(f"\n-- part{idx} ({len(data)} bytes) first16={data[:16].hex()} ascii={data[:16]!r}")
    if data[:4]==b'hsqs':
        fmt="<IHHHHHHHIIIIHHHHHHQQQQQQQQQQ"; sb=struct.unpack(fmt, data[:96])
        keys=["magic","inodes","mkfs_time","block_size","fragments","compression_id","block_log","flags","no_ids","ver_major","ver_minor","root_inode_ref","bytes_used","id_table_start","xattr_table_start","inode_table_start","dir_table_start","fragment_table_start","export_table_start"]
        for kk,v in zip(keys,sb):
            ex=f" ({datetime.datetime.utcfromtimestamp(v)} UTC)" if kk=='mkfs_time' else ""
            print(f"   squashfs {kk} = {v}{ex}")
    else:
        # FAT BPB
        print("   jump:", data[:3].hex(), "OEM:", data[3:11], "bytes/sector:", struct.unpack('<H',data[11:13])[0], "sectors/cluster:", data[13], "reserved:", struct.unpack('<H',data[14:16])[0], "fats:", data[16], "media:", hex(data[21]), "label@0x47:", data[0x47:0x52], "fstype@0x36:", data[0x36:0x3b], " @0x52:", data[0x52:0x57])
        # scan for bzImage inside
        j=data.find(b'HdrS'); print("   HdrS (bzImage header) at offset in partition:", j)
        kv=data.find(b'Linux version'); print("   'Linux version' string at:", kv, data[kv:kv+90] if kv>=0 else b'')
        g=data.find(b'GRUB'); print("   GRUB string at:", g)
k=open("openwrt-24.10.2-x86-64-generic-kernel.bin","rb").read()
print(f"\nkernel.bin standalone: {len(k)} bytes sha256={hashlib.sha256(k).hexdigest()}")
print("  HdrS at", k.find(b'HdrS'), "0x202 field:", k[0x202:0x206], "setup_sects:", k[0x1f1], "boot protocol:", hex(struct.unpack('<H',k[0x206:0x208])[0]), "kernel_version ptr:", hex(struct.unpack('<H',k[0x200:0x202])[0]))
voff=struct.unpack('<H',k[0x200:0x202])[0]+0x200
print("  version string at computed offset:", k[voff:voff+120])
# is kernel.bin identical to file inside boot partition? compare later via tar
t=open("trailing-after-gzip.bin","rb").read()
print("\ntrailing-after-gzip 34 bytes hex:", t.hex())
print("trailing ascii:", t)
