import struct
data=open('direnv.linux-amd64','rb').read()
base=0x4c22c0  # file offset of .gopclntab
def u64(o): return struct.unpack_from('<Q',data,base+o)[0]
def u32(o): return struct.unpack_from('<I',data,base+o)[0]
nfunc=u64(8); textStart=u64(24); funcnameOff=u64(32); pclnOff=u64(64)
print(f"nfunc={nfunc} textStart={textStart:#x} funcnameOff={funcnameOff:#x} pclnOff={pclnOff:#x}")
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
with open('go-functions.txt','w') as f:
    for i,(addr,name) in enumerate(funcs):
        size = (funcs[i+1][0]-addr) if i+1<len(funcs) else 0
        f.write(f"{addr:#012x} {size:6d} {name}\n")
print("total",len(funcs))
mine=[x for x in funcs if x[1].startswith('main.') or 'direnv/direnv' in x[1]]
print("direnv-owned",len(mine))
for a,n in mine: print(hex(a),n)
