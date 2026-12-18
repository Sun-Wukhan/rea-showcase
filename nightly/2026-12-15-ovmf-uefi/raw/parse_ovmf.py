import struct, os, hashlib, uuid
base="raw/work/deb-extract/usr/share/OVMF"; base2="raw/work/deb-extract/usr/share/ovmf"
KNOWN={uuid.UUID("8c8ce578-8a3d-4f1c-9935-896185c32dd3"), uuid.UUID("5473c07a-3dcb-4dca-bd6f-1e9689e7349a")}
def find_fvs(data):
    out=[]; i=0
    while True:
        j=data.find(b'_FVH', i)
        if j<0: break
        hs=j-40
        if hs>=0 and hs%0x1000==0:
            fvlen,=struct.unpack_from('<Q', data, hs+32)
            g=uuid.UUID(bytes_le=data[hs+16:hs+32])
            if g in KNOWN and 0<fvlen<=len(data)-hs:
                out.append((hs,fvlen,g))
        i=j+4
    return out
def parse_ffs(data, fv_off, fv_len, indent="  "):
    hdrlen,=struct.unpack_from('<H', data, fv_off+48)
    print(f"{indent}FV @0x{fv_off:x} len=0x{fv_len:x} hdrlen={hdrlen}")
    pos=fv_off+hdrlen; end=fv_off+fv_len; files=[]
    while pos+24<=end:
        if data[pos:pos+24] in (b'\xff'*24, b'\x00'*24): break
        guid=uuid.UUID(bytes_le=data[pos:pos+16]); typ=data[pos+18]
        size=struct.unpack_from('<I', data, pos+20)[0]&0xffffff
        if size==0xffffff:
            size,=struct.unpack_from('<Q', data, pos+24)
        if size<24 or pos+size>end: 
            print(f"{indent}  BAD FFS @0x{pos:x} size={size}"); break
        files.append((pos,guid,typ,size))
        print(f"{indent}  FFS @0x{pos:x} type=0x{typ:02x} size={size} guid={guid}")
        pos+=size; pos=(pos+7)&~7
    print(f"{indent}  count={len(files)}")
    return files
for name in ["OVMF_CODE_4M.fd","OVMF_CODE_4M.secboot.fd","OVMF_CODE_4M.secboot.strictnx.fd","OVMF_VARS_4M.fd","OVMF_VARS_4M.ms.fd","OVMF_VARS_4M.snakeoil.fd"]:
    p=os.path.join(base,name); data=open(p,'rb').read()
    print(f"\n== {name} size={len(data)} sha256={hashlib.sha256(data).hexdigest()} zero={data.count(0)/len(data)*100:.1f}% ff={data.count(255)/len(data)*100:.1f}%")
    for hs,ln,g in find_fvs(data): parse_ffs(data,hs,ln)
p=os.path.join(base2,"OVMF.fd"); data=open(p,'rb').read()
print(f"\n== unified OVMF.fd size={len(data)} sha256={hashlib.sha256(data).hexdigest()} zero={data.count(0)/len(data)*100:.1f}% ff={data.count(255)/len(data)*100:.1f}%")
for hs,ln,g in find_fvs(data): parse_ffs(data,hs,ln)
