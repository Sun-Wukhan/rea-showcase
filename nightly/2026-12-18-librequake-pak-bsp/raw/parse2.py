#!/usr/bin/env python3
"""LibreQuake v0.09-beta deep checks: entity parsing, visofs range validation,
headnode bounds, stub-map detection, loose-vs-PAK BSP identity."""
import struct, zipfile, io, re, collections, hashlib, json

LUMP_NAMES = ["entities","planes","textures","vertices","visibility","nodes",
  "texinfo","faces","lighting","clipnodes","leafs","marksurfaces","edges",
  "surfedges","models"]

def parse_pak(data):
    assert data[:4]==b'PACK'
    dirofs, dirlen = struct.unpack_from('<ii', data, 4)
    entries=[]
    for i in range(dirlen//64):
        nm,pos,ln = struct.unpack_from('<56sii', data, dirofs+i*64)
        entries.append((nm.split(b'\0')[0].decode('ascii','replace'),pos,ln))
    return entries

def analyse_bsp(data):
    ver, = struct.unpack_from('<i', data, 0)
    L={}
    for i,nm in enumerate(LUMP_NAMES):
        L[nm]=struct.unpack_from('<ii', data, 4+i*8)
    nleaf=L['leafs'][1]//28; nvis=L['visibility'][1]
    vis_bad_range=0; vis_neg=0; vis_dist=collections.Counter()
    for i in range(nleaf):
        c,vis = struct.unpack_from('<ii', data, L['leafs'][0]+i*28)
        if vis==-1: vis_neg+=1
        elif vis<0 or vis>=max(nvis,1): vis_bad_range+=1
    # entities
    eo,el=L['entities']
    text=data[eo:eo+el].split(b'\0')[0].decode('ascii','replace')
    classes=collections.Counter(); nent=0; worldspawn=None
    for m in re.finditer(r'\{(.*?)\}', text, re.S):
        blk=m.group(1); kv=dict(re.findall(r'"([^"]*)"\s+"([^"]*)"', blk))
        if 'classname' in kv:
            nent+=1; classes[kv['classname']]+=1
            if kv['classname']=='worldspawn': worldspawn=kv.get('message') or kv.get('wad')
    # headnodes bounds
    nnode=L['nodes'][1]//24; nclip=L['clipnodes'][1]//8; hn_bad=0
    for i in range(L['models'][1]//64):
        hn=struct.unpack_from('<4i', data, L['models'][0]+i*64+36)
        for j,h in enumerate(hn):
            lim = nclip if j>=2 else nnode  # headnode[2],[3] are clipnode trees in BSP29? actually all 4 index nodes for hulls via clipnodes for hull1/2
            if h>=0 and h>= (nclip if j>0 else nnode): hn_bad+=1
            if h<0 and -h-1>=nleaf: hn_bad+=1
    return dict(ver=ver, size=len(data), models=L['models'][1]//64, nodes=nnode,
        leafs=nleaf, faces=L['faces'][1]//20, entities=nent, classes=classes,
        worldspawn=worldspawn, vis_neg=vis_neg, vis_bad_range=vis_bad_range, hn_bad=hn_bad)

z=zipfile.ZipFile('full.zip')
loose={}
for n in z.namelist():
    if n.startswith('full/id1/maps/') and n.endswith('.bsp'):
        loose[n.split('/')[-1]]=hashlib.sha256(z.read(n)).hexdigest()
pak_maps={}
out=[]
for pakname in ['full/id1/pak0.pak','full/id1/pak1.pak']:
    data=z.read(pakname)
    entries=parse_pak(data)
    exts=collections.Counter(e[0].rsplit('.',1)[-1].lower() if '.' in e[0] else '(none)' for e in entries)
    out.append(f"PAK {pakname}: size={len(data)} entries={len(entries)} exts={dict(exts.most_common(12))}")
    for ename,pos,ln in entries:
        if ename.lower().endswith('.bsp'):
            blob=data[pos:pos+ln]
            r=analyse_bsp(blob)
            r['pak']=pakname.split('/')[-1]; r['name']=ename
            pak_maps[ename]=r
    # progs.dat header
    for ename,pos,ln in entries:
        if ename.lower() in ('progs.dat','qwprogs.dat'):
            d=data[pos:pos+ln]
            ver,crc=struct.unpack_from('<ii', d, 0)
            out.append(f"PROGS {pakname}!{ename}: size={ln} version={ver} crc={crc} sha256={hashlib.sha256(d).hexdigest()[:16]}")
        if ename.lower()=='gfx.wad':
            d=data[pos:pos+ln]
            magic,nd,do=struct.unpack_from('<4sii', d, 0)
            out.append(f"WAD2 {pakname}!{ename}: size={ln} magic={magic} entries={nd} dirofs={do}")

maps=sorted(pak_maps.values(), key=lambda r:r['size'])
out.append(f"TOTAL BSP in PAKs: {len(maps)}")
stubs=[m for m in maps if m['entities']<=20]
out.append(f"STUB-SIZE maps (entities<=20): {len(stubs)}")
for m in stubs: out.append(f"  STUB {m['pak']}!{m['name']} size={m['size']} entities={m['entities']} faces={m['faces']} models={m['models']} worldspawn={m['worldspawn']!r}")
big=maps[-5:]
for m in big: out.append(f"  BIG {m['pak']}!{m['name']} size={m['size']} entities={m['entities']} faces={m['faces']} nodes={m['nodes']} leafs={m['leafs']} top={m['classes'].most_common(4)}")
tot_visbad=sum(m['vis_bad_range'] for m in maps); tot_visneg=sum(m['vis_neg'] for m in maps); tot_hn=sum(m['hn_bad'] for m in maps)
out.append(f"VIS: leaves with visofs=-1 (no-vis)={tot_visneg}; visofs out-of-range={tot_visbad}; headnode bad refs={tot_hn}")
allc=collections.Counter()
for m in maps: allc.update(m['classes'])
out.append(f"ENTITIES total={sum(allc.values())} distinct classnames={len(allc)} top={allc.most_common(12)}")
# loose vs pak identity
for name,h in sorted(loose.items()):
    match=[f"{m['pak']}!{m['name']}" for m in maps if hashlib.sha256(z.read('full/id1/'+ ('pak0.pak' if False else ''))) and False]
out.append(f"LOOSE maps/*.bsp in zip: {len(loose)}")
# compare loose hashes to pak bsp hashes: need hashes
pak_hash={}
for pakname in ['full/id1/pak0.pak','full/id1/pak1.pak']:
    data=z.read(pakname)
    for ename,pos,ln in parse_pak(data):
        if ename.lower().endswith('.bsp'):
            pak_hash[hashlib.sha256(data[pos:pos+ln]).hexdigest()]=f"{pakname.split('/')[-1]}!{ename}"
same=0
for name,h in sorted(loose.items()):
    hit=pak_hash.get(h)
    out.append(f"  LOOSE {name}: {'identical to '+hit if hit else 'NOT in any PAK'}")
    same+= bool(hit)
out.append(f"LOOSE identical to a PAK map: {same}/{len(loose)}")
print('\n'.join(out))
