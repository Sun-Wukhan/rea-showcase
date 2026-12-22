import struct, subprocess, re, sys
fname=sys.argv[1]
out=subprocess.run(['readelf','-S','-W',fname],capture_output=True,text=True).stdout
base=None
for line in out.splitlines():
    m=re.search(r'\.gopclntab\s+PROGBITS\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)',line)
    if m: base=int(m.group(2),16)
assert base is not None
data=open(fname,'rb').read()
def u64(o): return struct.unpack_from('<Q',data,base+o)[0]
magic=u32=struct.unpack_from('<I',data,base)[0]
nfunc=u64(8); textStart=u64(24); funcnameOff=u64(32); pclnOff=u64(64)
print(f"magic={magic:#x} nfunc={nfunc} textStart={textStart:#x}")
funcs=[]
for i in range(nfunc):
    entryoff, funcoff = struct.unpack_from('<II', data, base+pclnOff+i*8)
    fo = base+pclnOff+funcoff
    entryOff2, nameOff = struct.unpack_from('<Ii', data, fo)
    noff = base+funcnameOff+nameOff
    end=data.index(b'\0',noff)
    name=data[noff:end].decode('utf-8','replace')
    funcs.append((textStart+entryoff, name))
funcs.sort()
outname='go-functions-'+fname+'.txt'
with open(outname,'w') as f:
    for i,(addr,name) in enumerate(funcs):
        size=(funcs[i+1][0]-addr) if i+1<len(funcs) else 0
        f.write(f"{addr:#012x} {size:6d} {name}\n")
print("total",len(funcs),"->",outname)
