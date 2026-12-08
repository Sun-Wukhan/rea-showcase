import struct, collections, json, os, sys
def parse(path):
    data=open(path,'rb').read()
    magic, n, diroff = struct.unpack('<4sII', data[:12])
    lumps=[]
    for i in range(n):
        off,size,name = struct.unpack('<II8s', data[diroff+i*16:diroff+i*16+16])
        name=name.rstrip(b'\x00').decode('ascii',errors='replace')
        lumps.append((name,off,size))
    return data, magic.decode(), n, diroff, lumps

for wadname in ['freedoom1.wad','freedoom2.wad']:
    path=f'raw/unzipped/freedoom-0.13.0/{wadname}'
    data,magic,n,diroff,lumps=parse(path)
    print(f"== {wadname}: magic={magic} lumps={n} diroff={diroff} filesize={len(data)} diroff+16*n={diroff+16*n}")
    cats=collections.Counter()
    # namespace markers
    in_flat=in_spr=False
    for name,off,size in lumps:
        if name in ('F_START',): in_flat=True
        if name in ('F_END',): in_flat=False
        if name in ('S_START',): in_spr=True
        if name in ('S_END',): in_spr=False
        cats['flat' if in_flat else 'sprite' if in_spr else 'other']+=1
    print(" namespace counts:", dict(cats))
    prefixes=collections.Counter(name[:2] for name,_,_ in lumps)
    print(" top prefixes:", prefixes.most_common(12))
    # maps: E?M? or MAP??
    maps=[]
    i=0
    lump_names=[l[0] for l in lumps]
    while i < len(lumps):
        name=lumps[i][0]
        ismap = (len(name)==4 and name[0]=='E' and name[2]=='M') or (len(name)==5 and name.startswith('MAP'))
        if ismap:
            # following lumps until next map / non-map lump set
            j=i+1; parts=[]
            MAPLUMPS={'THINGS','LINEDEFS','SIDEDEFS','VERTEXES','SEGS','SSECTORS','NODES','SECTORS','REJECT','BLOCKMAP','BEHAVIOR'}
            while j < len(lumps) and lumps[j][0] in MAPLUMPS:
                parts.append(lumps[j]); j+=1
            maps.append((name,parts)); i=j
        else:
            i+=1
    print(f" maps found: {len(maps)} {[m[0] for m in maps]}")
    for mname,parts in maps[:3]:
        print(f"  {mname}: {[(p[0],p[2]) for p in parts]}")
    # verify map lump sizes are multiples of record sizes
    rec={'THINGS':10,'LINEDEFS':14,'SIDEDEFS':30,'VERTEXES':4,'SEGS':12,'SSECTORS':4,'NODES':28,'SECTORS':26}
    for mname,parts in maps:
        for pname,off,size in parts:
            if pname in rec and size%rec[pname]!=0:
                print(f"  !! {mname} {pname} size {size} not multiple of {rec[pname]}")
    # largest lumps
    print(" largest lumps:", sorted(lumps,key=lambda x:-x[2])[:8])
    # music / sound / graphics counts
    for pat in ['D_','DS','DP','M_']:
        c=sum(1 for name,_,_ in lumps if name.startswith(pat))
        print(f"  prefix {pat}: {c}")
    # save full directory
    with open(f'raw/{wadname}.directory.tsv','w') as f:
        f.write("idx\tname\toffset\tsize\n")
        for idx,(name,off,size) in enumerate(lumps):
            f.write(f"{idx}\t{name}\t{off}\t{size}\n")
    # detailed first map analysis
    if maps:
        mname=maps[0][0]
        d={p[0]:(p[1],p[2]) for p in maps[0][1]}
        if 'THINGS' in d:
            off,size=d['THINGS']; things=[]
            for k in range(size//10):
                x,y,ang,typ,flags=struct.unpack('<hhhhH', data[off+k*10:off+k*10+10])
                things.append((x,y,ang,typ,flags))
            tc=collections.Counter(t[3] for t in things)
            print(f"  {mname} THINGS: {len(things)} types top: {tc.most_common(8)} player_start={[t for t in things if t[3]==1]}")
        if 'VERTEXES' in d and 'LINEDEFS' in d:
            print(f"  {mname} VERTEXES={d['VERTEXES'][1]//4} LINEDEFS={d['LINEDEFS'][1]//14} SECTORS={d['SECTORS'][1]//26} NODES={d['NODES'][1]//28}")
            # NODES: last node is root of BSP tree
            noff,nsize=d['NODES']
            if nsize>=28:
                root=struct.unpack('<12h2H', data[noff+nsize-28:noff+nsize])
                print(f"  {mname} BSP root node: partition=({root[0]},{root[1]})->(+{root[2]},+{root[3]}) bboxR={root[4:8]} bboxL={root[8:12]} children={root[12]} (0x{root[12]:04x}),{root[13]} (0x{root[13]:04x}) high-bit=subsector flag")
        if 'REJECT' in d:
            print(f"  {mname} REJECT size={d['REJECT'][1]} bytes = sector x sector bitmatrix, sectors={d['SECTORS'][1]//26}, expected ceil(n^2/8)={( (d['SECTORS'][1]//26)**2 +7)//8}")
    print()
