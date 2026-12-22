import struct, sys
data=open('direnv.linux-amd64','rb').read()
# ELF section headers via readelf-free parse
e_shoff=struct.unpack_from('<Q',data,0x28)[0]
e_shentsize,e_shnum,e_shstrndx=struct.unpack_from('<HHH',data,0x3a)
secs=[]
for i in range(e_shnum):
    off=e_shoff+i*e_shentsize
    name,typ,flags,addr,offset,size=struct.unpack_from('<IIQQQQ',data,off)
    secs.append((name,typ,flags,addr,offset,size))
strtab_off=secs[e_shstrndx][4]
def sname(n):
    end=data.index(b'\0',strtab_off+n); return data[strtab_off+n:end].decode()
for s in secs: print(sname(s[0]), hex(s[3]), hex(s[4]), s[5])
# scan for pclntab magic candidates
for magic in (0xFFFFFFF2,0xFFFFFFF1,0xFFFFFFF0,0xFFFFFFFA):
    mb=struct.pack('<I',magic)
    idx=0
    while True:
        i=data.find(mb,idx)
        if i<0: break
        idx=i+1
        if i+8>len(data): break
        minLC=data[i+6]; ptrSize=data[i+7]
        if minLC not in (1,2,4) or ptrSize!=8: continue
        nfunc,nfiles=struct.unpack_from('<QQ',data,i+8)
        if 100<nfunc<200000 and 0<nfiles<100000:
            print(f"CANDIDATE magic={magic:#x} off={i:#x} minLC={minLC} nfunc={nfunc} nfiles={nfiles}")
