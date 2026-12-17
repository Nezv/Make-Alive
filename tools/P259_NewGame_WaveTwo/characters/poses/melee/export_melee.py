"""S119 P010 · the melee poses 11-20 as single-frame FBX animation sequences, on her and on him, plus the grey props. Blender only.

    blender -b --factory-startup --python tools/P259_NewGame_WaveTwo/characters/poses/melee/export_melee.py [-- --out <dir>]
    (start it through tools/night/turn.py)

Reads poses_melee.json (made by make_melee.py), puts each pose on her_rig.blend and his_rig.blend, then writes into
assets/poses/melee_11_20/:
    her/AS_Melee_NN_<id>.fbx, his/AS_Melee_NN_<id>.fbx   armature + a one-frame action (bones of MAIN only), centimetres
    props/SM_<item>.fbx                                  the grey weapon (and the belt), origin at the butt, centimetres
    attachments.json                                     per pose: item, bone, offset against the bone (Blender pose-bone space,
                                                         metres, quaternion w,x,y,z) and where it stands in the rig's world frame
    report.json                                          the checks of every pose on both bodies
and the pictures work/gated/S119/melee_poses_{F,M}_5x2.png (front views, numbered 11-20) plus grip close-ups.
"""
import json
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_melee as mm  # noqa: E402

ROOT = mm.ROOT
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ROOT / (ARGV[ARGV.index("--out") + 1] if "--out" in ARGV else "assets/poses/melee_11_20")
GATED = ROOT / "work/gated/S119"
TMP = GATED / "melee_export_tmp"
DOC = json.loads((HERE / "poses_melee.json").read_text())


def only(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def key_pose(rig, entry, action_name):
    """One frame: a keyframe on every posed bone of the entry (rotation, and location of the pelvis)."""
    arm = rig.arm
    arm.animation_data_create()
    act = bpy.data.actions.new(action_name)
    arm.animation_data.action = act
    sc = bpy.context.scene
    sc.frame_start = sc.frame_end = 1
    sc.frame_set(1)
    for nm in entry["bones"]:
        pb = rig.pb.get(nm)
        if pb is None:
            continue
        pb.keyframe_insert("rotation_quaternion", frame=1)
        if nm == "pelvis":
            pb.keyframe_insert("location", frame=1)
    return act


def export_pose(rig, path):
    only([rig.arm])
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
                             bake_anim_simplify_factor=0.0, apply_scale_options="FBX_SCALE_ALL")


def export_props():
    (OUT / "props").mkdir(parents=True, exist_ok=True)
    kinds = sorted({h["item"] for e in DOC["poses"] for h in e["held"]})
    for k in kinds:
        w = mm.Weapon(k)
        w.obj.matrix_world = Matrix.Identity(4)
        only([w.obj])
        bpy.ops.export_scene.fbx(filepath=str(OUT / "props" / f"SM_{k}.fbx"), use_selection=True, object_types={"MESH"},
                                 add_leaf_bones=False, mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_ALL")
        bpy.data.objects.remove(w.obj)
    return kinds


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    report, attach = {}, {}
    poses = DOC["poses"]
    # props first, in a clean scene of her rig
    for who in ("her", "his"):
        rig = mm.Rig(who)
        if who == "her":
            kinds = export_props()
        (OUT / who).mkdir(parents=True, exist_ok=True)
        for i, e in enumerate(poses):
            pid, nn = e["id"], 11 + i
            mm.apply_entry(rig, e)
            r = report.setdefault(pid, {})
            fh, fc, ff = mm.facing(rig)
            ce, cn = mm.torso_clearance(rig)
            r[who] = {"feet_z_cm": round(mm.feet_z(rig) * 100, 2), "facing_hips_chest_face_deg": [round(fh), round(fc), round(ff)],
                      "contacts_cm": {s: round(z * 100, 2) for s, z in mm.foot_contacts(rig).items()},
                      "torso_clearance": round(ce, 2), "grip_off_axis_cm": {}}
            objs, att = [], []
            for h in e["held"]:
                w = mm.Weapon(h["item"])
                rel = Matrix.LocRotScale(Vector(h["loc"]), Quaternion(h["rot"]), Vector((1, 1, 1)))
                w.obj.matrix_world = rig.pb[h["bone"]].matrix @ rel
                objs.append(w.obj)
                M = w.obj.matrix_world
                att.append({"item": h["item"], "mesh": f"props/SM_{h['item']}.fbx", "bone": h["bone"], "loc_m": h["loc"], "rot_wxyz": h["rot"],
                            "world_loc_m": [round(v, 4) for v in M.translation],
                            "world_rot_wxyz": [round(v, 5) for v in M.to_quaternion()]})
                for gi in h["grips"]:
                    s = gi["bone"][-1]
                    d = mm.line_dist(rig.grip_centre(s), M.translation, mm.grip_axis(h["item"], M))
                    r[who]["grip_off_axis_cm"][gi["bone"]] = round(d * 100, 1)
            attach.setdefault(pid, {"number": nn, "name": e["name"], "story": e["story"], "role": e["role"]})[who] = att
            # the front picture, then the one-frame FBX
            mm.shoot(rig, objs, str(TMP / f"{pid}_{who}"), ("front",))
            act = key_pose(rig, e, f"AS_Melee_{nn}_{pid}")
            export_pose(rig, OUT / who / f"AS_Melee_{nn}_{pid}.fbx")
            rig.arm.animation_data.action = None
            bpy.data.actions.remove(act)
            for o in objs:
                bpy.data.objects.remove(o)
            print(f"EXPORT {who} {nn} {pid}: {r[who]}")
    (OUT / "attachments.json").write_text(json.dumps({"convention": "loc/rot: the prop's origin (its butt) against the bone, Blender pose-bone "
                                                      "space (metres). world_*: where the prop stands in the rig's Blender world frame (X her "
                                                      "left, -Y front, Z up). Props are authored in metres with their handle along +Z.",
                                                      "poses": attach}, indent=1))
    (OUT / "report.json").write_text(json.dumps(report, indent=1))
    # the sheets: front, numbered 11-20
    for who, tag, label in (("her", "F", "her"), ("his", "M", "his")):
        tmp = TMP / f"sheet_{who}"
        tmp.mkdir(exist_ok=True)
        for e in poses:
            src = TMP / f"{e['id']}_{who}_front.png"
            (tmp / f"{e['id']}.png").write_bytes(src.read_bytes())
        subprocess.check_call(["python", str(HERE.parent / "sheet.py"), str(tmp), str(HERE / "poses_melee.json"),
                               str(GATED / f"melee_poses_{tag}_5x2.png"), f"S119 P010 melee poses 11-20, {label}, front", "10"])
    print("DONE", OUT)


main()
