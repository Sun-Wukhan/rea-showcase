import struct, uuid
for name in ["OVMF_VARS_4M.fd","OVMF_VARS_4M.ms.fd","OVMF_VARS_4M.snakeoil.fd"]:
    data=open(f"raw/work/deb-extract/usr/share/OVMF/{name}","rb").read()
    print(f"\n== {name}")
    fvlen,=struct.unpack_from('<Q', data, 32)
    hdrlen,=struct.unpack_from('<H', data, 48)
    print(f" FV len=0x{fvlen:x} hdrlen={hdrlen} fs_guid={uuid.UUID(bytes_le=data[16:32])}")
    # Variable store header at hdrlen
    vs=hdrlen
    print(f" varstore guid={uuid.UUID(bytes_le=data[vs:vs+16])} size=0x{struct.unpack_from('<I',data,vs+16)[0]:x} format=0x{data[vs+20]:02x} state=0x{data[vs+21]:02x}")
    pos=vs+28  # sizeof(EFI_VARIABLE_STORE_HEADER)=28? guid16+size4+format1+state1+reserved2+reserved4=28
    count=0
    while pos+60<=len(data):
        if data[pos:pos+2]!=b'\xaa\x55': 
            #print(f"  end at 0x{pos:x}: {data[pos:pos+8].hex()}")
            break
        startid, state = struct.unpack_from('<HB', data, pos)
        attrs, = struct.unpack_from('<I', data, pos+4)
        name_sz, data_sz = struct.unpack_from('<II', data, pos+36)
        guid=uuid.UUID(bytes_le=data[pos+44:pos+60])
        name_bytes=data[pos+60:pos+60+name_sz]
        try: vname=name_bytes.decode('utf-16le').rstrip('\x00')
        except: vname=repr(name_bytes)
        print(f"  var @{0+pos:#x} name={vname!r} guid={guid} attrs=0x{attrs:x} name_sz={name_sz} data_sz={data_sz} state=0x{state:02x} data_first32={data[pos+60+name_sz:pos+60+name_sz+min(32,data_sz)].hex()}")
        total=60+name_sz+data_sz
        # align 4? Auth variable header? For authenticated vars there's extra 32+? Actually EFI_VARIABLE_HEADER is 60, but AUTHENTICATED_VARIABLE_HEADER is different.
        # EDK2 variable store uses VARIABLE_HEADER with MonotonicCount etc totalling 60? check next AA55 alignment scan
        nxt=pos+total
        # variables are 4-byte aligned? scan forward up to 8 for AA55 if not aligned
        if data[nxt:nxt+2]!=b'\xaa\x55':
            found=None
            for k in range(nxt, nxt+64):
                if data[k:k+2]==b'\xaa\x55': found=k; break
            if found: nxt=found
        pos=nxt; count+=1
        if count>40: break
    print(f"  variables parsed={count}")
