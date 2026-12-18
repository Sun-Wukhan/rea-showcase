import struct, uuid, lzma, os, collections
def decompress(code_path, out_bin):
    data=open(code_path,'rb').read()
    # FVMAIN FFS at 0x78
    fsize=struct.unpack_from('<I', data, 0x78+20)[0]&0xffffff
    pos=0x78+24; sz=struct.unpack_from('<I', data, pos)[0]&0xffffff
    doff,=struct.unpack_from('<H', data, pos+20)
    payload=data[pos+doff:pos+sz]
    out=lzma.decompress(payload, format=lzma.FORMAT_ALONE)
    open(out_bin,'wb').write(out)
    return out
def parse_nested(out):
    # find FV headers aligned
    res=[]
    i=0
    while True:
        j=out.find(b'_FVH', i)
        if j<0: break
        hs=j-40
        if hs>=0:
            fvlen,=struct.unpack_from('<Q', out, hs+32)
            if 0<fvlen<=len(out)-hs+0x100000:  # nested FV may claim larger?
                res.append((hs,fvlen))
        i=j+4
    return res
def parse_ffs(data, fv_off, fv_len):
    if fv_off+56>len(data): return []
    hdrlen,=struct.unpack_from('<H', data, fv_off+48)
    pos=fv_off+hdrlen; end=min(fv_off+fv_len, len(data)); files=[]
    while pos+24<=end:
        if data[pos:pos+24] in (b'\xff'*24, b'\x00'*24): break
        guid=uuid.UUID(bytes_le=data[pos:pos+16]); typ=data[pos+18]
        size=struct.unpack_from('<I', data, pos+20)[0]&0xffffff
        if size==0xffffff: size,=struct.unpack_from('<Q', data, pos+24)
        if size<24 or pos+size>end+24: break
        files.append((pos,guid,typ,size)); pos+=size; pos=(pos+7)&~7
    return files
def ui_names(data, files):
    # For DXE drivers, a UI section (type 0x15) inside file gives name; parse sections generically
    names={}
    for pos,guid,typ,size in files:
        p=pos+24; end=pos+size
        while p+4<=end:
            sz=struct.unpack_from('<I', data, p)[0]&0xffffff; st=data[p+3]
            if sz<4 or p+sz>end+4: break
            if st==0x15:
                raw=data[p+4:p+sz]
                try: names[str(guid)]=raw.decode('utf-16le').rstrip('\x00')
                except: pass
            p+=sz; p=(p+3)&~3
    return names
for label, fname in [("plain","OVMF_CODE_4M.fd"),("secboot","OVMF_CODE_4M.secboot.fd"),("strictnx","OVMF_CODE_4M.secboot.strictnx.fd")]:
    out=decompress(f"raw/work/deb-extract/usr/share/OVMF/{fname}", f"raw/fvmain-{label}.bin")
    print(f"\n== {label} decompressed {len(out)} bytes")
    for hs,ln in parse_nested(out):
        files=parse_ffs(out, hs, ln)
        names=ui_names(out, files)
        print(f" nested FV @0x{hs:x} len=0x{ln:x} files={len(files)}")
        types=collections.Counter(t for _,_,t,_ in files)
        print(f"  type histogram: {dict(types)}")
        for pos,guid,typ,size in files:
            print(f"   type=0x{typ:02x} size={size:7d} guid={guid} name={names.get(str(guid),'')}")
