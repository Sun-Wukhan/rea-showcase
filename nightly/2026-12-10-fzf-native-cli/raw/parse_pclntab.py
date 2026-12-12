import struct, subprocess, json
# Use readelf to find .gopclntab and .text offsets
out=subprocess.check_output(["readelf","-S","-W","/home/hatch/workspace/rea-nightly/2026-12-10-fzf-native-cli/raw/fzf"]).decode()
secs={}
for line in out.splitlines():
    p=line.split()
    # [Nr] Name Type Address Off Size ...
    if len(p)>=7 and p[0].startswith("["):
        try:
            name=p[2]; addr=int(p[4],16); off=int(p[5],16); size=int(p[6],16)
            secs[name]=(addr,off,size)
        except Exception: pass
print(secs.get(".gopclntab"), secs.get(".text"))
data=open("/home/hatch/workspace/rea-nightly/2026-12-10-fzf-native-cli/raw/fzf","rb").read()
addr,off,size=secs[".gopclntab"]
pc=data[off:off+size]
magic=struct.unpack("<I",pc[0:4])[0]
print(hex(magic))
# go1.20 header: magic(4) pad(2) minLC(1) ptrSize(1) nfunc(8) nfiles(8) textStart(8) funcnameOffset(8) cuOffset(8) filetabOffset(8) pctabOffset(8) pclnOffset(8)
nfunc,nfiles,textStart,funcnameOff,cuOff,filetabOff,pctabOff,pclnOff=struct.unpack("<8Q",pc[8:72])
print("nfunc",nfunc,"textStart",hex(textStart))
funcs=[]
functab=pclnOff
for i in range(nfunc):
    entryoff,funcoff=struct.unpack("<II",pc[functab+i*8:functab+i*8+8])
    fbase=pclnOff+funcoff
    nameoff=struct.unpack("<i",pc[fbase+4:fbase+8])[0]
    end=pc.find(b"\x00",funcnameOff+nameoff)
    name=pc[funcnameOff+nameoff:end].decode()
    funcs.append((textStart+entryoff,name))
funcs.sort()
print("total",len(funcs))
targets={}
for i,(a,n) in enumerate(funcs):
    if "algo." in n or n.endswith("Matcher.scan") or "ChunkCache" in n:
        sz=funcs[i+1][0]-a if i+1<len(funcs) else 0
        targets[n]=(hex(a),sz)
        print(hex(a),sz,n)
json.dump(targets,open("/home/hatch/workspace/rea-nightly/2026-12-10-fzf-native-cli/raw/algo-addresses.json","w"),indent=1)
