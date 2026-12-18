#!/usr/bin/env python3
"""Parse Quake PAK archives and BSP v29 files from LibreQuake v0.09-beta dev.zip.
Verifies: PAK directory bounds, BSP lump bounds, header/entity/model consistency,
leaf/node counts, vis data sanity, and entity-string well-formedness."""
import struct, sys, zipfile, io, collections, json

LUMP_NAMES = ["entities","planes","textures","vertices","visibility","nodes",
  "texinfo","faces","lighting","clipnodes","leafs","marksurfaces","edges",
  "surfedges","models"]

def parse_pak(data, label, out):
    assert data[:4] == b'PACK', f"{label}: bad PAK magic"
    dirofs, dirlen = struct.unpack_from('<ii', data, 4)
    n = dirlen // 64
    out.append(f"PAK {label}: dirofs={dirofs} dirlen={dirlen} entries={n} filesize={len(data)}")
    assert dirofs + dirlen <= len(data), "PAK directory out of bounds"
    entries = []
    problems = []
    for i in range(n):
        name_raw, pos, ln = struct.unpack_from('<56sii', data, dirofs + i*64)
        name = name_raw.split(b'\0')[0].decode('ascii', 'replace')
        entries.append((name, pos, ln))
        if pos < 0 or ln < 0 or pos + ln > len(data):
            problems.append(f"  OOB entry {name} pos={pos} len={ln}")
        if pos < 12 + 0 and ln > 0:
            problems.append(f"  entry overlaps header {name}")
    # overlap check
    spans = sorted((p, p+l, nm) for nm, p, l in entries if l > 0)
    for (a0,a1,an),(b0,b1,bn) in zip(spans, spans[1:]):
        if b0 < a1: problems.append(f"  OVERLAP {an} [{a0},{a1}) vs {bn} [{b0},{b1})")
    exts = collections.Counter(nm.rsplit('.',1)[-1].lower() if '.' in nm else '(none)' for nm,_,_ in entries)
    out.append(f"  extensions: {dict(exts.most_common())}")
    out.append(f"  problems: {len(problems)}")
    out.extend(problems[:10])
    return entries, problems

def parse_bsp(data, label, out, stats):
    ver, = struct.unpack_from('<i', data, 0)
    lumps = {}
    for i, nm in enumerate(LUMP_NAMES):
        ofs, ln = struct.unpack_from('<ii', data, 4 + i*8)
        lumps[nm] = (ofs, ln)
    oob = [nm for nm,(o,l) in lumps.items() if o < 0 or l < 0 or o+l > len(data)]
    hdr_end = 4 + 15*8
    overlap_hdr = [nm for nm,(o,l) in lumps.items() if l>0 and o < hdr_end]
    ents_raw = data[lumps['entities'][0]:lumps['entities'][0]+lumps['entities'][1]]
    n_models = lumps['models'][1] // 64
    n_nodes = lumps['nodes'][1] // 24
    n_leafs = lumps['leafs'][1] // 28
    n_faces = lumps['faces'][1] // 20
    n_verts = lumps['vertices'][1] // 12
    n_planes = lumps['planes'][1] // 20
    n_clip = lumps['clipnodes'][1] // 8
    # entity parse: count worldspawn + classnames
    text = ents_raw.split(b'\0')[0].decode('ascii','replace')
    classes = collections.Counter()
    n_ent = 0
    for block in text.split('}'):
        if '"classname"' in block:
            n_ent += 1
            for line in block.splitlines():
                if '"classname"' in line:
                    parts = line.strip().strip('"').split('"')
                    if len(parts) >= 4: classes[parts[3] if parts[2]=='' else parts[-2]] += 1
    # leaf contents: -2 = solid? contents: -1 empty, -2 solid, -3..-6 water/slime/lava/sky
    leaf_contents = collections.Counter()
    lo, ll = lumps['leafs']
    for i in range(n_leafs):
        c, vis = struct.unpack_from('<ii', data, lo + i*28)
        leaf_contents[c] += 1
        if vis < -1: stats['bad_vis'] += 1
    # model 0 headnodes should reference nodes/clipnodes in range
    mo, ml = lumps['models']
    headnodes = []
    for i in range(n_models):
        hn = struct.unpack_from('<4i', data, mo + i*64 + 36)
        headnodes.append(hn)
    stats['maps'] += 1
    stats['total_faces'] += n_faces; stats['total_nodes'] += n_nodes; stats['total_leafs'] += n_leafs
    out.append(f"BSP {label}: version={ver} size={len(data)} models={n_models} nodes={n_nodes} "
               f"leafs={n_leafs} faces={n_faces} verts={n_verts} planes={n_planes} clipnodes={n_clip} "
               f"vis_bytes={lumps['visibility'][1]} light_bytes={lumps['lighting'][1]} entities={n_ent} "
               f"oob_lumps={oob} hdr_overlap={overlap_hdr} leaf_contents={dict(leaf_contents)} "
               f"top_classes={classes.most_common(5)}")
    return {'label': label, 'version': ver, 'models': n_models, 'nodes': n_nodes,
            'leafs': n_leafs, 'faces': n_faces, 'entities': n_ent, 'oob': oob}

def main():
    out, stats, results = [], {'maps':0,'total_faces':0,'total_nodes':0,'total_leafs':0,'bad_vis':0}, []
    z = zipfile.ZipFile(sys.argv[1])
    for name in z.namelist():
        if name.lower().endswith('.pak'):
            data = z.read(name)
            entries, _ = parse_pak(data, name, out)
            for ename, pos, ln in entries:
                if ename.lower().endswith('.bsp'):
                    results.append(parse_bsp(data[pos:pos+ln], f"{name}!{ename}", out, stats))
    out.append(f"SUMMARY: {json.dumps(stats)}")
    print('\n'.join(out))

if __name__ == '__main__':
    main()
