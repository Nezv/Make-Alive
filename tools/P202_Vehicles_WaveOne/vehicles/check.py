"""Checks the vehicles as written, standard library only: python tools/P202_Vehicles_WaveOne/vehicles/check.py [--family sedan] [--only taxi]

Per model and state: the three .glb load; LOD0 draws at most the four contract slots (paint, trim, glass, interior),
LOD1 paint + glass_far, LOD2 paint; triangles within the family budget (LOD0 without the interior; crashed and burned
within +10 % of the budget); 1-4 UCX_<id>_NN hulls; the empties walk_hood, walk_roof, walk_trunk, door_driver, trunk;
UV0 and UV1 on every LOD, COLOR_0 on LOD0; standing on the ground (lowest point 0) about the origin; the file's numbers
match the family json. Then the proportion table: the model's ratios against the ones measured off the references
(within 5 %), and the body's measured length, width and height (intact LOD1: door shut, no mirrors) against the family's."""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "assets" / "vehicles"
LOD_SLOTS = {"lod0": {"paint", "trim", "glass", "interior"}, "lod1": {"paint", "glass_far"}, "lod2": {"paint"}}
EMPTIES = {"walk_hood", "walk_roof", "walk_trunk", "door_driver", "trunk"}
BODY = {"sedan": {"length": 5.40, "width": 1.98, "height": 1.40}}


def load(path):
    data = path.read_bytes()
    magic, _, total = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and total == len(data), "not a whole .glb"
    n, _ = struct.unpack_from("<I4s", data, 12)
    return json.loads(data[20:20 + n])


def mesh_info(doc, skip_ucx=True):
    tris, slots, lo, hi, attrs = {}, set(), [1e9] * 3, [-1e9] * 3, set()
    for node in doc["nodes"]:
        if "mesh" not in node or (skip_ucx and node.get("name", "").startswith("UCX_")):
            continue
        t = node.get("translation", [0, 0, 0])
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            name = doc["materials"][p["material"]]["name"] if "material" in p else "?"
            slots.add(name)
            tris[name] = tris.get(name, 0) + doc["accessors"][p["indices"]]["count"] // 3
            a = doc["accessors"][p["attributes"]["POSITION"]]
            lo = [min(lo[i], a["min"][i] + t[i]) for i in range(3)]
            hi = [max(hi[i], a["max"][i] + t[i]) for i in range(3)]
            attrs |= set(p["attributes"])
    return tris, slots, lo, hi, attrs


def main():
    fam = sys.argv[sys.argv.index("--family") + 1] if "--family" in sys.argv else "sedan"
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    info = json.loads((OUT / f"{fam}.json").read_text(encoding="utf-8"))
    budget = info["budget"]
    bad = []

    def need(ok, text):
        if not ok:
            bad.append(text)

    rows = []
    for e in info["entries"]:
        if only and e["model"] not in only:
            continue
        vid = e["id"]
        extra = 1.0 if e["state"] == "intact" else 1.0 + budget["states_extra"]
        row, dims = [vid], ""
        for lod in ("lod0", "lod1", "lod2"):
            path = OUT / e["files"][lod]
            try:
                doc = load(path)
            except (OSError, AssertionError, ValueError, struct.error) as err:
                bad.append(f"{vid} {lod}: {err}")
                continue
            tris, slots, lo, hi, attrs = mesh_info(doc)
            need(slots <= LOD_SLOTS[lod], f"{vid} {lod}: slots {sorted(slots)} outside {sorted(LOD_SLOTS[lod])}")
            need(len(slots) <= {"lod0": 4, "lod1": 2, "lod2": 1}[lod], f"{vid} {lod}: {len(slots)} draw calls")
            total = sum(tris.values())
            counted = total - tris.get("interior", 0)
            need(total == e["triangles"][lod], f"{vid} {lod}: json says {e['triangles'][lod]} triangles, file has {total}")
            need(counted <= budget[lod] * extra, f"{vid} {lod}: {counted} triangles over {budget[lod] * extra:.0f}")
            need({"TEXCOORD_0", "TEXCOORD_1"} <= attrs, f"{vid} {lod}: UV0/UV1 missing ({sorted(attrs)})")
            if lod == "lod0":
                need("COLOR_0" in attrs, f"{vid}: no COLOR_0 on LOD0")
                ilim = budget.get("interior", 300)
                need(tris.get("interior", 0) <= ilim, f"{vid}: interior {tris.get('interior', 0)} triangles over {ilim}")
                names = {n.get("name", "") for n in doc["nodes"]}
                hulls = sorted(n for n in names if n.startswith(f"UCX_{vid}_"))
                need(1 <= len(hulls) <= 4, f"{vid}: {len(hulls)} hulls")
                need(all(h.get("ok") for h in e["hulls"]), f"{vid}: a hull is not convex/closed/small")
                need(EMPTIES <= names, f"{vid}: empties missing {sorted(EMPTIES - names)}")
                need(abs(lo[1]) < 0.003, f"{vid}: lowest point {lo[1]:.4f}, not on the ground")
                cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
                need(abs(cz) < 0.30 and (abs(cx) < 0.03 or e["state"] == "intact"),
                     f"{vid}: not about its origin (centre x {cx:.3f}, along {cz:.3f})")
                row.append(f"{counted}+{tris.get('interior', 0)}i")
            else:
                row.append(str(counted))
            body = info.get("body_by_model", {}).get(e["model"]) or BODY.get(fam)
            if lod == "lod1" and e["state"] == "intact" and body:
                L, W, H = hi[2] - lo[2], hi[0] - lo[0], hi[1] - lo[1]
                need(abs(W - body["width"]) / body["width"] < 0.02, f"{vid}: body width {W:.3f} m, family {body['width']}")
                if e["model"] != "police":       # the push bar adds to the police car's length
                    need(abs(L - body["length"]) / body["length"] < 0.02, f"{vid}: length {L:.3f} m, family {body['length']}")
                dims = f"{L:.2f}x{W:.2f}x{H:.2f}"
        rows.append(row + [dims])
    print(f"{'model':<18}{'LOD0 (+interior)':>18}{'LOD1':>7}{'LOD2':>7}   intact body L x W x H (LOD1)")
    for r in rows:
        print(f"{r[0]:<18}{r[1] if len(r) > 1 else '':>18}{r[2] if len(r) > 2 else '':>7}{r[3] if len(r) > 3 else '':>7}   "
              f"{r[4] if len(r) > 4 else ''}")
    tables = [("", info["reference_ratios"], info["model_ratios"])]
    tables += [(m + " ", r["reference"], r["model"]) for m, r in info.get("ratios_by_model", {}).items()
               if not only or m in only]
    for tag, ref, mod in tables:
        if not ref:
            continue
        print(f"\n{tag + 'ratio':<34}{'reference':>10}{'model':>10}{'off':>8}")
        for k, v in ref.items():
            m = mod[k]
            off = (m - v) / v
            need(abs(off) <= 0.05, f"{tag}ratio {k}: model {m:.3f}, reference {v:.3f} ({off * 100:+.1f} %)")
            print(f"{k:<34}{v:>10.3f}{m:>10.3f}{off * 100:>+7.1f}%")
    for line in bad:
        print("FAIL", line)
    print(f"vehicles check ({fam}): {len(rows)} models, {len(bad)} faults")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
