import struct, json, os, sys
p=sys.argv[1]; out=sys.argv[2]
with open(p,"rb") as f:
    head=f.read(16)
    _, hlen, _, jlen = struct.unpack("<IIII", head)
    hdr=json.loads(f.read(jlen))
    base = 8 + hlen  # data start: 4(size field)+4? verified: header pickle total = 8+hlen rounded? use computed
    # ASAR spec: first pickle is 8 bytes (uint32 4, uint32 header_pickle_size); second pickle starts at 8
    # data offset base = 8 + hlen where hlen is size of second pickle
    def walk(node, prefix):
        for k,v in node.get("files",{}).items():
            path=os.path.join(prefix,k)
            if "files" in v:
                yield from walk(v, path)
            elif "link" not in v:
                yield path, v
    count=0
    for path, v in walk(hdr, out):
        if v.get("unpacked"): continue
        off = base + int(v["offset"]); size=v["size"]
        f.seek(off); data=f.read(size)
        if len(data)!=size: print("SHORT",path); continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path,"wb") as o: o.write(data)
        count+=1
    print("extracted",count,"base",base)
