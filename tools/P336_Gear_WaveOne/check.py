"""Plain-Python checks and manifest writer for P336 Gear Wave One (no Blender needed).

    python tools/P336_Gear_WaveOne/check.py                    check every built item
    python tools/P336_Gear_WaveOne/check.py --item vest_0_0    check one item
    python tools/P336_Gear_WaveOne/check.py --write-manifest   (re)write assets/garments/wave5/manifest.json first

Checks, per built item and sex:
  - fit json matches gear.py (item, sex, kind, title, files, textures, master)
  - every referenced file exists (master .blend, 4 GLB + 4 FBX, textures); FBX has the Kaydara binary header
  - GLB parses (JSON + BIN chunks, declared length); tools/glb_info.py triangle count equals fit json lods[i]
  - LOD triangle chain is strictly decreasing (4 LODs)
  - GLB has one skinned mesh with JOINTS_0/WEIGHTS_0; skin joint names match the survivor rig bones
    (work/gated/P336/npz/rig_<S>.npz, cross-checked with dump_rig.log); every weighted joint exists in the rig
  - backpack weights are 100% spine_03; vests are skinned to survivor bones (several used, all in the rig)
  - GLB material is double-sided, embeds the three textures, and the embedded image bytes equal the files on disk
  - assets/garments/wave5/manifest.json lists the item with matching files / LODs / textures
"""
import ast
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'tools'))
import gear  # noqa: E402
import glb_info  # noqa: E402

SEXES = ('F', 'M')
LODS = 4
MANIFEST = gear.OUT / 'manifest.json'
TYPES = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
JPEG = b'\xff\xd8\xff'
PNG = b'\x89PNG\r\n\x1a\n'


class CheckFail(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise CheckFail(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ---- rig --------------------------------------------------------------------------------------------------------------

def npy_strings(npz_path, member):
    """Read a 1-D Unicode string array from an .npz without numpy."""
    with zipfile.ZipFile(npz_path) as z:
        raw = z.read(member + '.npy')
    need(raw[:6] == b'\x93NUMPY', f'{member}.npy: not an npy file')
    major = raw[6]
    if major == 1:
        hlen = struct.unpack('<H', raw[8:10])[0]
        off = 10
    else:
        hlen = struct.unpack('<I', raw[8:12])[0]
        off = 12
    header = ast.literal_eval(raw[off:off + hlen].decode('latin1'))
    descr = header['descr']
    need(descr.startswith('<U') and header['shape'], f'{member}.npy: unexpected dtype {descr}')
    width = int(descr[2:])
    n = header['shape'][0]
    body = raw[off + hlen:]
    step = width * 4
    return [body[i * step:(i + 1) * step].decode('utf-32-le').rstrip('\x00') for i in range(n)]


def dump_log_counts():
    """{sex: (verts, tris, groups, bones)} from work/gated/P336/dump_rig.log."""
    raw = (gear.WORK / 'dump_rig.log').read_bytes()
    text = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8', 'replace')
    out = {}
    for line in text.splitlines():
        if line.startswith('DUMPRIG ') and 'verts' in line:
            p = line.split()
            sex = p[1]
            out[sex] = (int(p[2]), int(p[4]), int(p[6]), int(p[8]))
    return out


def rig_info():
    log = dump_log_counts()
    info = {}
    for s in SEXES:
        npz = gear.WORK / 'npz' / f'rig_{s}.npz'
        need(npz.exists(), f'rig npz missing: {npz}')
        bones = npy_strings(npz, 'bones')
        groups = npy_strings(npz, 'groups')
        need(s in log, f'dump_rig.log has no line for {s}')
        v, t, g, b = log[s]
        need((len(groups), len(bones)) == (g, b), f'rig_{s}: npz {len(groups)} groups {len(bones)} bones vs log {g}/{b}')
        info[s] = {'bones': bones, 'bone_set': set(bones), 'groups': groups, 'verts': v, 'tris': t}
    return info


# ---- GLB --------------------------------------------------------------------------------------------------------------

def read_glb(path):
    data = path.read_bytes()
    need(len(data) >= 20, f'{path.name}: too small')
    magic, version, length = struct.unpack('<4sII', data[:12])
    need(magic == b'glTF' and version == 2, f'{path.name}: not glTF 2 binary')
    need(length == len(data), f'{path.name}: header length {length} != file size {len(data)}')
    off = 12
    doc, bin_chunk = None, b''
    while off + 8 <= len(data):
        clen, kind = struct.unpack('<I4s', data[off:off + 8])
        chunk = data[off + 8:off + 8 + clen]
        need(len(chunk) == clen, f'{path.name}: truncated chunk {kind!r}')
        if kind == b'JSON':
            need(doc is None, f'{path.name}: two JSON chunks')
            doc = json.loads(chunk)
        elif kind == b'BIN\x00':
            bin_chunk = chunk
        off += 8 + clen
    need(doc is not None, f'{path.name}: no JSON chunk')
    need(off == len(data), f'{path.name}: trailing bytes after chunks')
    return doc, bin_chunk


def accessor(doc, bin_chunk, idx):
    a = doc['accessors'][idx]
    bv = doc['bufferViews'][a['bufferView']]
    need(bv.get('buffer', 0) == 0, 'accessor in a non-embedded buffer')
    fmt = TYPES[a['componentType']]
    n = NCOMP[a['type']]
    size = struct.calcsize(fmt)
    stride = bv.get('byteStride') or size * n
    base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    need(base + (a['count'] - 1) * stride + size * n <= len(bin_chunk), 'accessor runs past the BIN chunk')
    out = []
    for i in range(a['count']):
        out.append(struct.unpack_from('<' + fmt * n, bin_chunk, base + i * stride))
    return out, a


def glb_images(doc, bin_chunk):
    """{name: bytes} of the embedded images."""
    out = {}
    for im in doc.get('images', []):
        bv = doc['bufferViews'][im['bufferView']]
        o = bv.get('byteOffset', 0)
        out[im['name']] = bin_chunk[o:o + bv['byteLength']]
    return out


def check_glb(path, rig, item, sex, lod, expect_tris, texture_files):
    doc, bin_chunk = read_glb(path)
    # triangle count through tools/glb_info.py
    info = glb_info.info(str(path))
    need(info['triangles'] == expect_tris, f'{path.name}: glb_info triangles {info["triangles"]} != fit json {expect_tris}')
    need(info['meshes'] == 1 and len(info['placed']) == 1, f'{path.name}: expected one placed mesh, got {info["placed"]}')
    need(info['collision'] == 0, f'{path.name}: unexpected collision nodes')
    # mesh + material
    it = gear.ITEMS[item]
    mats = doc.get('materials', [])
    need(len(mats) == 1, f'{path.name}: {len(mats)} materials')
    mat = mats[0]
    need(mat.get('name') == f'M_{it["cap"]}', f'{path.name}: material {mat.get("name")} != M_{it["cap"]}')
    need(mat.get('doubleSided') is True, f'{path.name}: material not double-sided')
    pbr = mat.get('pbrMetallicRoughness', {})
    need('baseColorTexture' in pbr and 'metallicRoughnessTexture' in pbr and 'normalTexture' in mat,
         f'{path.name}: material lacks BC/ORM/N texture slots')
    # embedded images match the disk textures
    prefix = 'vest' if item.startswith('vest_') else item
    imgs = glb_images(doc, bin_chunk)
    need(set(imgs) == {f'T_{prefix}_{k}' for k in ('BC', 'N', 'ORM')}, f'{path.name}: images {sorted(imgs)}')
    for slot in ('BC', 'N', 'ORM'):
        name = f'T_{prefix}_{slot}'
        disk = texture_files[slot]
        need(disk.exists(), f'{path.name}: texture file missing {disk}')
        need(sha(imgs[name]) == sha(disk.read_bytes()), f'{path.name}: embedded {name} differs from {disk.name}')
    # skin joints vs rig bones
    skins = doc.get('skins', [])
    need(len(skins) == 1, f'{path.name}: {len(skins)} skins')
    joints = [doc['nodes'][j].get('name') for j in skins[0]['joints']]
    need(len(joints) == len(set(joints)), f'{path.name}: duplicate skin joint names')
    missing = sorted(set(joints) - rig['bone_set'])
    need(not missing, f'{path.name}: skin joints not in survivor rig: {missing[:8]}')
    need(len(joints) == len(rig['bones']), f'{path.name}: {len(joints)} joints, rig has {len(rig["bones"])}')
    # weights
    meshes = doc['meshes']
    prim = meshes[0]['primitives'][0]
    attrs = prim['attributes']
    need('JOINTS_0' in attrs and 'WEIGHTS_0' in attrs, f'{path.name}: no JOINTS_0/WEIGHTS_0')
    jrows, _ = accessor(doc, bin_chunk, attrs['JOINTS_0'])
    wrows, wacc = accessor(doc, bin_chunk, attrs['WEIGHTS_0'])
    need(len(jrows) == len(wrows), f'{path.name}: joints/weights count mismatch')
    if wacc['componentType'] != 5126:
        scale = {5121: 255.0, 5123: 65535.0}.get(wacc['componentType'])
        need(scale, f'{path.name}: weight componentType {wacc["componentType"]}')
        wrows = [tuple(x / scale for x in r) for r in wrows]
    usage = {}
    wmin, wmax = 9.0, -9.0
    for jr, wr in zip(jrows, wrows):
        s = sum(wr)
        wmin, wmax = min(wmin, s), max(wmax, s)
        for j, w in zip(jr, wr):
            if w > 0:
                need(0 <= j < len(joints), f'{path.name}: joint index {j} out of range')
                usage[j] = usage.get(j, 0.0) + w
    need(abs(wmin - 1.0) < 2e-3 and abs(wmax - 1.0) < 2e-3,
         f'{path.name}: weights do not sum to 1 ({wmin:.4f}..{wmax:.4f})')
    need(usage, f'{path.name}: no weighted vertices')
    used = sorted({joints[j] for j in usage})
    need(set(used) <= rig['bone_set'], f'{path.name}: weighted bones not in rig: {sorted(set(used) - rig["bone_set"])[:8]}')
    if item == 'backpack':
        need(used == ['spine_03'], f'{path.name}: backpack weights on {used}, expected only spine_03')
    else:
        need(len(used) >= 4, f'{path.name}: vest uses only {len(used)} bone(s): {used}')
    return {'tris': info['triangles'], 'joints': len(joints), 'used_bones': used, 'verts': len(jrows)}


def check_fbx(path):
    need(path.exists() and path.stat().st_size > 1024, f'{path.name}: missing or tiny')
    head = path.read_bytes()[:23]
    need(head.startswith(b'Kaydara FBX Binary'), f'{path.name}: not an FBX binary (head {head[:12]!r})')


# ---- item / manifest ---------------------------------------------------------------------------------------------------

def built_sexes(item):
    return [s for s in SEXES if (gear.WORK / 'fit' / f'{item}_{s}.json').exists()]


def item_status():
    """{item: [sexes with fit json]} in gear.ITEMS order; also reports half-built items."""
    out = {}
    for item in gear.ITEMS:
        have = built_sexes(item)
        if have:
            out[item] = have
    return out


def check_item(item, sex, rigs, manifest, errors, log):
    it = gear.ITEMS[item]
    fit_path = gear.WORK / 'fit' / f'{item}_{sex}.json'
    f = json.loads(fit_path.read_text(encoding='utf-8'))
    sexdir = gear.OUT / item
    try:
        need(f['item'] == item and f['sex'] == sex, f'fit json item/sex {f["item"]}/{f["sex"]}')
        need(f['kind'] == it['kind'] and f['title'] == it['title'], 'fit json kind/title differs from gear.py')
        need(f['master'] == f'{item}_{sex}_master.blend', f'master name {f["master"]}')
        master = sexdir / f['master']
        need(master.exists() and master.stat().st_size > 1024, f'master missing: {master.name}')
        need(isinstance(f['lods'], list) and len(f['lods']) == LODS, f'lods list length {len(f.get("lods", []))}')
        need(all(isinstance(t, int) and t > 0 for t in f['lods']), f'bad lods {f["lods"]}')
        need(all(a > b for a, b in zip(f['lods'], f['lods'][1:])), f'LOD chain not decreasing: {f["lods"]}')
        tex = f.get('textures', {})
        need(set(tex) == {'BC', 'N', 'ORM'}, f'texture slots {sorted(tex)}')
        texture_files = {}
        for slot, rel in tex.items():
            p = gear.OUT / rel
            need(p.exists() and p.stat().st_size > 1024, f'texture missing: {rel}')
            head = p.read_bytes()[:8]
            need(head.startswith(JPEG) or head.startswith(PNG), f'texture not JPEG/PNG: {rel}')
            texture_files[slot] = p
        expected = []
        for i in range(LODS):
            expected += [f'SKM_{it["cap"]}_{sex}_LOD{i}.glb', f'SKM_{it["cap"]}_{sex}_LOD{i}.fbx']
        need(sorted(f['files']) == sorted(expected), f'files list differs: {sorted(set(f["files"]) ^ set(expected))}')
        for name in expected:
            p = sexdir / name
            need(p.exists() and p.stat().st_size > 1024, f'missing file {name}')
            if name.endswith('.fbx'):
                check_fbx(p)
        # binding metadata
        if it['kind'] == 'backpack':
            need(f.get('bone') == it.get('bone') == 'spine_03', f'backpack bone {f.get("bone")}')
        else:
            need('inside_rest' not in f or f['inside_rest'] == 0, f'inside_rest {f.get("inside_rest")}')
        # GLBs
        tris, used = [], None
        for i in range(LODS):
            gp = sexdir / f'SKM_{it["cap"]}_{sex}_LOD{i}.glb'
            r = check_glb(gp, rigs[sex], item, sex, i, f['lods'][i], texture_files)
            tris.append(r['tris'])
            if i == 0:
                used = r
        need(tris == f['lods'], f'GLB triangles {tris} != fit json {f["lods"]}')
        # manifest entry
        entry = next((x for x in manifest.get('items', []) if x.get('id') == item), None)
        need(entry is not None, 'manifest.json has no entry')
        need(entry.get('kind') == it['kind'] and entry.get('title') == it['title'], 'manifest kind/title mismatch')
        need(entry.get('textures') == tex, 'manifest textures mismatch')
        se = entry.get('sexes', {}).get(sex)
        need(se is not None, 'manifest has no entry for this sex')
        need(se.get('lods') == f['lods'], 'manifest lods mismatch')
        if 'glb_tris' in se:
            need(se['glb_tris'] == tris, f'manifest glb_tris {se["glb_tris"]} != GLB {tris} (rerun --write-manifest)')
        need(se.get('master') == f'{item}/{f["master"]}', 'manifest master path mismatch')
        need(sorted(se.get('files', [])) == sorted(f'{item}/{n}' for n in f['files']), 'manifest files mismatch')
        for rel in [se['master']] + se['files'] + list(tex.values()):
            need((gear.OUT / rel).exists(), f'manifest path missing on disk: {rel}')
        log(f'PASS {item}/{sex}: {tris[0]} -> {tris[1]} -> {tris[2]} -> {tris[3]} tris, '
            f'{used["joints"]} joints, {len(used["used_bones"])} bone(s) weighted'
            + (' (spine_03 only)' if item == 'backpack' else ''))
    except CheckFail as e:
        errors.append(f'FAIL {item}/{sex}: {e}')
        log(errors[-1])
    except Exception as e:  # noqa: BLE001
        errors.append(f'FAIL {item}/{sex}: {type(e).__name__}: {e}')
        log(errors[-1])


def build_manifest(rigs):
    """Summarise every built item from fit jsons + GLBs + rig npz."""
    status = item_status()
    log = dump_log_counts()
    manifest = {
        'item': 'P336',
        'title': 'Gear Wave One',
        'generated': '2026-12-20',
        'root': 'assets/garments/wave5',
        'rig': {},
        'shared_textures': {},
        'items': [],
        'pending': [n for n in gear.ITEMS if n not in status],
    }
    for s in SEXES:
        v, t, g, b = log[s]
        manifest['rig'][s] = {
            'source': f'models/{"dice" if s == "F" else "dice_male"}/{"her" if s == "F" else "his"}_rig.blend',
            'armature': 'root', 'bones': len(rigs[s]['bones']), 'groups': len(rigs[s]['groups']),
            'verts': v, 'tris': t,
        }
    shared = gear.OUT / '_shared' / 'vest_atlas'
    if shared.exists():
        manifest['shared_textures']['_shared/vest_atlas'] = {
            p.stem: {'path': f'_shared/vest_atlas/{p.name}', 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())}
            for p in sorted(shared.glob('T_vest_*'))
        }
    for item, sexes in status.items():
        it = gear.ITEMS[item]
        f0 = json.loads((gear.WORK / 'fit' / f'{item}_{sexes[0]}.json').read_text(encoding='utf-8'))
        entry = {
            'id': item, 'title': it['title'], 'kind': it['kind'], 'path': f'{item}/',
            'textures': f0['textures'],
            'bind': ({'type': 'rigid-bone', 'bone': it['bone'], 'skeleton': 'survivor rig (root)'}
                     if it['kind'] == 'backpack' else
                     {'type': 'skinned', 'skeleton': 'survivor rig (root)'}),
            'sexes': {},
        }
        if it['kind'] == 'backpack':
            entry['bind']['note'] = 'all vertex weights 1.0 on spine_03; follows the survivor spine'
        else:
            entry['bind']['note'] = 'weights transferred from the survivor skin, bound to its armature'
        for sex in sexes:
            f = json.loads((gear.WORK / 'fit' / f'{item}_{sex}.json').read_text(encoding='utf-8'))
            sexdir = gear.OUT / item
            gp = sexdir / f'SKM_{it["cap"]}_{sex}_LOD0.glb'
            used = []
            if gp.exists():
                doc, bin_chunk = read_glb(gp)
                skin = doc['skins'][0]
                joints = [doc['nodes'][j]['name'] for j in skin['joints']]
                prim = doc['meshes'][0]['primitives'][0]
                jrows, _ = accessor(doc, bin_chunk, prim['attributes']['JOINTS_0'])
                wrows, _ = accessor(doc, bin_chunk, prim['attributes']['WEIGHTS_0'])
                us = {}
                for jr, wr in zip(jrows, wrows):
                    for j, w in zip(jr, wr):
                        if w > 0:
                            us[j] = us.get(j, 0.0) + w
                used = sorted({joints[j] for j in us})
            se = {
                'master': f'{item}/{f["master"]}',
                'files': [f'{item}/{n}' for n in f['files']],
                'lods': f['lods'],
                'glb_tris': [glb_info.info(str(sexdir / f'SKM_{it["cap"]}_{sex}_LOD{i}.glb'))['triangles']
                             for i in range(LODS) if (sexdir / f'SKM_{it["cap"]}_{sex}_LOD{i}.glb').exists()],
                'fit_json': f'work/gated/P336/fit/{item}_{sex}.json',
            }
            if it['kind'] == 'backpack':
                se['bone'] = f.get('bone', it['bone'])
                se['offset'] = f.get('offset')
            else:
                se['scale'] = f.get('scale')
                se['ease'] = f.get('ease')
            se['weights'] = {'used_bones': used, 'bone_count': len(used)}
            entry['sexes'][sex] = se
        manifest['items'].append(entry)
    return manifest


def main(argv):
    only = None
    write = '--write-manifest' in argv
    if '--item' in argv:
        only = argv[argv.index('--item') + 1]
    rigs = rig_info()
    dump_log_counts_ok = all(s in dump_log_counts() for s in SEXES)
    errors = []
    log = lambda *a: print(*a, flush=True)  # noqa: E731
    if write:
        manifest = build_manifest(rigs)
        MANIFEST.write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf-8')
        log(f'WROTE {MANIFEST.relative_to(ROOT)} ({len(manifest["items"])} items, pending {manifest["pending"]})')
    need_manifest = MANIFEST.exists()
    if not need_manifest:
        errors.append(f'FAIL manifest missing: {MANIFEST.relative_to(ROOT)}')
        manifest = {'items': []}
    else:
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if not dump_log_counts_ok:
        errors.append('FAIL dump_rig.log missing F/M lines')
    status = item_status()
    if only:
        if only not in gear.ITEMS:
            errors.append(f'FAIL unknown item {only}')
        elif only not in status:
            errors.append(f'FAIL {only}: not built (no fit json)')
        status = {only: status.get(only, [])} if only in status else {}
    checked = 0
    for item in gear.ITEMS:
        if item not in status or (only and item != only):
            continue
        sexes = status[item]
        for sex in SEXES:
            if sex in sexes:
                check_item(item, sex, rigs, manifest, errors, log)
                checked += 1
            else:
                msg = f'FAIL {item}/{sex}: fit json missing (only {sexes} built)'
                errors.append(msg)
                log(msg)
    pending = [n for n in gear.ITEMS if n not in status or not status[n]]
    log(f'rigs: F {len(rigs["F"]["bones"])} bones / {len(rigs["F"]["groups"])} groups, '
        f'M {len(rigs["M"]["bones"])} bones / {len(rigs["M"]["groups"])} groups')
    if only is None:
        manifest_ids = {x.get('id') for x in manifest.get('items', [])}
        for item in gear.ITEMS:
            if item in pending:
                if item in manifest_ids:
                    errors.append(f'FAIL manifest lists pending item {item}')
                elif item == 'jacket':
                    log('PENDING jacket: no fit json / files yet (not in manifest)')
                else:
                    log(f'PENDING {item}: no fit json / files yet (not in manifest)')
            else:
                if item not in manifest_ids:
                    errors.append(f'FAIL manifest lacks built item {item}')
                    log(errors[-1])
        extra = manifest_ids - set(gear.ITEMS)
        if extra:
            errors.append(f'FAIL manifest has unknown items {sorted(extra)}')
            log(errors[-1])
        # stale manifest check: defined items' lods/files must match now
        for entry in manifest.get('items', []):
            item = entry.get('id')
            if item in pending:
                continue
            for sex, se in entry.get('sexes', {}).items():
                fp = gear.WORK / 'fit' / f'{item}_{sex}.json'
                if fp.exists():
                    f = json.loads(fp.read_text(encoding='utf-8'))
                    if se.get('lods') != f['lods']:
                        errors.append(f'FAIL manifest {item}/{sex} lods stale (rerun --write-manifest)')
                        log(errors[-1])
    log('SUMMARY', f'{checked} item-sex checked, {len(errors)} failure(s)'
        + (f', pending: {", ".join(pending)}' if pending else ''))
    for e in errors:
        log(e)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
