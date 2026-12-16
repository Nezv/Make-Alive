"""P163: writes cargo4.json and leggings4.json next to this file, derived from the wave-3 jeans pattern (lower/jeans3.json, read only).

  python make_patterns.py
"""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
J = json.load(open(os.path.join(HERE, "..", "lower", "jeans3.json")))


def set_edge(p, panel, name, pts):
    for e in p["panels"][panel]["edges"]:
        if e["name"] == name:
            e["pts"] = pts
            return
    raise KeyError(name)


# ------------------------------------------------------------------------------------------------------------ cargo trousers
c = copy.deepcopy(J)
c["name"] = "cargo4"
c["fabric"] = "twill"
c["doc"] = ("P163 work/cargo trousers: jeans3's pattern with a relaxed straight leg (thigh +8 cm, knee +9.5 cm ease), hem at 15.5 cm (as the jeans: it rests on a boot collar and clears a sneaker's) so it "
            "lands on a boot's collar. No rivets, no coin pocket; the bellows cargo pockets are built in 3D by cargo_make.py.")
c["vars"].update({
    "z_hem": "0.235",
    "hw_hip": "(hip_girth + 0.065) / 8",
    "hw_th": "(thigh_girth + 0.080) / 4",
    "hw_kn": "(knee_girth + 0.095) / 4",
    "hw_hem": "hw_kn * 0.92",
    "hw_cr": "hw_th * 1.04",
})
keep = []
for ft in c["construction"]:
    if ft.get("kind") == "hardware" and ft.get("part") == "rivet":
        continue
    if ft.get("kind") == "patch" and ft.get("panel") == "front":     # the coin pocket
        continue
    if ft.get("kind") == "bartack" and ft.get("panel") == "front" and ft.get("at", "").startswith("[hw_top - 0.058 + 0.003"):
        pass
    keep.append(ft)
c["construction"] = keep
json.dump(c, open(os.path.join(HERE, "cargo4.json"), "w"), indent=1)

# ------------------------------------------------------------------------------------------------------------ leggings
g = copy.deepcopy(J)
g["name"] = "leggings4"
g["fabric"] = "jersey2"
g["doc"] = ("P163 fitted matte leggings: a high-rise two-piece pattern 3% under the body's girths at thigh, knee, calf and ankle, "
            "ending at the narrowest part of the ankle so it tucks inside a sneaker or a boot.")
g["vars"] = {
    "band_h": "0.050",
    "z_top": "waist - 0.012",
    "z_topb": "z_top",
    "g_top": "girth(z_top)",
    "z_hem": "ankle_z + 0.004",
    "hw_top": "g_top * 0.985 / 8",
    "hw_hip": "hip_girth * 0.975 / 8",
    "hw_th": "thigh_girth * 0.97 / 4",
    "hw_kn": "knee_girth * 0.97 / 4",
    "hw_cf": "calf_girth * 0.97 / 4",
    "hw_hem": "ankle_girth * 0.985 / 4",
    "hw_cr": "hw_th * 1.02",
}
for panel, k in (("front", 1.0), ("back", 1.0)):
    bk = "z_topb" if panel == "back" else "z_top"
    f = "" if panel == "front" else " * 1.03"
    set_edge(g, panel, "outer", [["hw_top", bk], ["hw_hip" + f, "hip"], ["hw_th" + f, "thigh_z"], ["hw_kn", "knee_z"], ["hw_cf", "calf_z"], ["hw_hem", "z_hem"]])
    set_edge(g, panel, "inseam", [["-hw_hem", "z_hem"], ["-hw_cf", "calf_z"], ["-hw_kn", "knee_z"], ["-hw_th" + f, "thigh_z"], ["-hw_cr", "crotch"]])
    for e in g["panels"][panel]["edges"]:
        if e["name"] in ("cf", "cb"):
            e["pts"] = [["-hw_cr", "crotch"], ["-hw_hip" + f, "hip"], ["-hw_top", bk]]
g["panels"]["fband"]["stiff"] = 1.0
g["panels"]["bband"]["stiff"] = 1.0
cons = []
for panel in ("front", "back"):
    cuts = "cf" if panel == "front" else "cb"
    for edge, w in (("outer", 0.003), ("inseam", 0.003), (cuts, 0.003)):
        cons.append({"panel": panel, "kind": "ridge", "pts": f"pts('{edge}')", "width": w, "height": 0.4})
        cons.append({"panel": panel, "kind": "stitch", "type": "single", "pts": f"inset('{edge}', 0.004)"})
    cons.append({"panel": panel, "kind": "ridge", "pts": "inset('hem', 0.006)", "width": 0.010, "height": 0.7})
    cons.append({"panel": panel, "kind": "stitch", "type": "single", "pts": "inset('hem', 0.009)"})
for band in ("fband", "bband"):
    cons.append({"panel": band, "kind": "stitch", "type": "single", "pts": "inset('top', 0.004)"})
    cons.append({"panel": band, "kind": "stitch", "type": "single", "pts": "inset('bot', 0.004)"})
g["construction"] = cons
json.dump(g, open(os.path.join(HERE, "leggings4.json"), "w"), indent=1)
print("wrote cargo4.json leggings4.json")
