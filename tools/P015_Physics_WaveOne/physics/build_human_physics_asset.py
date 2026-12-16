"""P017 (PHYS-03): builds PA_MetaHuman_Human, the Chaos ragdoll asset of the MetaHuman bodies, in the live editor.

  python tools/unreal/live.py run tools/P015_Physics_WaveOne/physics/build_human_physics_asset.py [MESH=Female|Male]

It needs the module MakeAlive compiled with unreal/Source/MakeAlive/Physics/MAPhysicsAssetHelper.* (tools\\unreal.ps1 -Compile).
The asset goes to /Game/Authored/Physics/PA_MetaHuman_Human (Git LFS, kept by -Build) and is rebuilt in place when it exists. Bodies and
joints are sized from the bind pose of the mesh given (default the woman; the man's skeleton has the same bone names, and is checked too).
Everything below is in cm, degrees and kg; dimensions are in the character frame (left, forward, up).

Bodies (17): pelvis, spine_02, spine_04, neck_01, head; upperarm / lowerarm / hand and thigh / calf / foot, left and right.
  head -> /Game/Authored/Physics/PM_HeadBone, all others -> PM_Flesh (made here, plain, only when missing: P016's seed owns the real values).
Mass: 75 kg split after Dempster's segment table (head 6.9 %, neck 1.2 %, trunk 49.7 % as pelvis 14.2 / abdomen 13.0 / chest 22.5, upper arm
  2.8, forearm 1.6, hand 0.6, thigh 10.0, shank 4.65, foot 1.45 per side).
Joints (16): each body hangs from the nearest body above it. The limit cone is symmetric, so an asymmetric range is the same cone with the
  parent's frame turned to the middle of the range (MAPhysicsAssetHelper.cpp). Ranges are from the bind pose, except the knee and the
  elbow: from the straight limb (0 .. 140 and 0 .. 145 deg), so neither can hyperextend. Twist, swing1 (sideways) and swing2 (flexion) are all
  Limited, never Free; every body has angular damping 3..5, so a falling body folds and settles instead of whipping.
Collision: the two bodies of every joint never collide, nor a few pairs that overlap in the bind pose (upper arm / abdomen, head / chest, neck / abdomen).
The result is checked by UMAPhysicsAssetHelper::VerifyHumanPhysicsAsset on the woman and the man and written to work/gated/weekly/P017/report.md."""
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/weekly/P017"
if os.environ.get("MESH", "Female") == "Male":
    OUT = ROOT / "work/gated/weekly/P017_male"
DIR = "/Game/Authored/Physics"
NAME = "PA_MetaHuman_Human"  # the woman's; the man's is NAME + "_Male" (P019: the joint frames hold the bone spacing of the mesh they were built on, and a body
#   of other proportions ragdolled on them is pulled to that spacing: the man's pelvis-spine_02 joint came out 31 % off on the woman's asset)
if os.environ.get("MESH", "Female") == "Male":
    NAME += "_Male"
MESH = "/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh"
TOTAL_KG = 75.0
H = unreal.MAPhysicsAssetHelper
SPHYL, BOX = unreal.MAPhysShape.SPHYL, unreal.MAPhysShape.BOX

# (bone, side-less mass share %, shape, axis-to bone | (left, forward, up), length|None, extra, start, offset, radius, box (x, y), linear damp, angular damp)
# Bone names with {s} are made for both sides (_l, _r); the share is per side.
BODIES = [
    ("pelvis",      14.2, BOX,   (0, 0, 1),      17.5,  0, -9.5, (0, 0, 0),   0,   (22, 32), 0.05, 3.0),
    ("spine_02",    13.0, BOX,   (0, 0, 1),      15.0,  0,  0.0, (0, 0, 0),   0,   (21, 30), 0.05, 3.0),
    ("spine_04",    22.5, BOX,   (0, 0, 1),      27.0,  0,  0.0, (0, 0, 0),   0,   (23, 35), 0.05, 3.0),
    ("neck_01",      1.2, SPHYL, "head",          None, 2, -1.0, (0, 0, 0),   5.2, (0, 0),   0.05, 5.0),
    ("head",         6.9, SPHYL, (0, 0, 1),       22.0, 0, -3.0, (0, 1.5, 0), 9.0, (0, 0),   0.05, 5.0),
    ("upperarm_{s}", 2.8, SPHYL, "lowerarm_{s}",  None, 2, -1.0, (0, 0, 0),   4.6, (0, 0),   0.05, 4.0),
    ("lowerarm_{s}", 1.6, SPHYL, "hand_{s}",      None, 2, -1.0, (0, 0, 0),   3.7, (0, 0),   0.05, 4.0),
    ("hand_{s}",     0.6, BOX,   "middle_01_{s}", 18.0, 0, -1.5, (0, 0, 0),   0,   (9, 4),   0.05, 5.0),
    ("thigh_{s}",   10.0, SPHYL, "calf_{s}",      None, 3, -2.0, (0, 0, 0),   7.5, (0, 0),   0.05, 4.0),
    ("calf_{s}",     4.65, SPHYL, "foot_{s}",     None, 2, -1.0, (0, 0, 0),   5.5, (0, 0),   0.05, 4.0),
    ("foot_{s}",     1.45, BOX,  (0, 1, 0),       24.5, 0, -5.5, (0, 0, -4.0), 0,  (8, 9.5), 0.05, 5.0),
]

# (child, parent, twist axis: bone | (l, f, u), flexion target, flexion min, max, absolute?, swing1, twist)
F, B, U, D = (unreal.MAFlexTarget.FORWARD, unreal.MAFlexTarget.BACK, unreal.MAFlexTarget.UP, unreal.MAFlexTarget.DOWN)
JOINTS = [
    ("spine_02",     "pelvis",       (0, 0, 1),        F, -25, 40,  False, 22, 20),
    ("spine_04",     "spine_02",     (0, 0, 1),        F, -20, 35,  False, 20, 25),
    ("neck_01",      "spine_04",     "head",           F, -35, 45,  False, 30, 40),
    ("head",         "neck_01",      (0, 0, 1),        F, -35, 40,  False, 30, 40),
    ("upperarm_{s}", "spine_04",     "lowerarm_{s}",   F, -60, 130, False, 75, 70),
    ("lowerarm_{s}", "upperarm_{s}", "hand_{s}",       F, 0,   145, True,  8,  15),
    ("hand_{s}",     "lowerarm_{s}", "middle_01_{s}",  F, -45, 45,  False, 45, 35),
    ("thigh_{s}",    "pelvis",       "calf_{s}",       F, -20, 120, False, 45, 35),
    ("calf_{s}",     "thigh_{s}",    "foot_{s}",       B, 0,   140, True,  4,  6),
    ("foot_{s}",     "calf_{s}",     (0, 1, 0),        U, -45, 20,  False, 20, 20),
]
EXTRA_NO_COLLISION = [("upperarm_{s}", "spine_02"), ("spine_04", "head"), ("spine_02", "neck_01")]


def sides(name):
    return [name.format(s=s) for s in ("l", "r")] if "{s}" in name else [name]


def lateral(v, bone):
    """A direction or shift in the character frame: the right side mirrors the left (x = toward the character's left)."""
    return unreal.Vector(-v[0] if bone.endswith("_r") else v[0], v[1], v[2])


def material(name, friction, restitution, density):
    path = "%s/%s" % (DIR, name)
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew())
    m.set_editor_property("friction", friction)
    m.set_editor_property("restitution", restitution)
    m.set_editor_property("density", density)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    unreal.log("P017 made the placeholder material " + path)
    return m


def build(mesh):
    flesh = material("PM_Flesh", 0.7, 0.1, 1.06)
    head = material("PM_HeadBone", 0.6, 0.2, 1.4)
    pa = H.create_or_reset_physics_asset(mesh, DIR, NAME)
    errors, notes = [], []
    for bone, share, shape, axis, length, extra, start, offset, radius, box, lin, ang in BODIES:
        for b in sides(bone):
            s = unreal.MAPhysBodySpec()
            s.bone, s.shape = b, shape
            if isinstance(axis, str):
                s.axis_to_bone = axis.format(s=b[-1])
            else:
                s.axis_dir = lateral(axis, b)
            s.length = -1.0 if length is None else length
            s.length_extra, s.along_start = extra, start
            s.offset = lateral(offset, b)
            s.radius, s.box_size = radius, unreal.Vector2D(*box)
            s.mass_kg = TOTAL_KG * share / 100.0
            s.linear_damping, s.angular_damping = lin, ang
            s.phys_material = head if b == "head" else flesh
            e = H.add_body(pa, mesh, s)
            if e:
                errors.append(e)
    for child, parent, axis, target, fmin, fmax, absolute, swing1, twist in JOINTS:
        for c in sides(child):
            side = c[-1]
            j = unreal.MAPhysJointSpec()
            j.child, j.parent = c, parent.format(s=side)
            if isinstance(axis, str):
                j.axis_to_bone = axis.format(s=side)
            else:
                j.axis_dir = lateral(axis, c)
            j.flex_target, j.flex_min_deg, j.flex_max_deg, j.flex_absolute = target, fmin, fmax, absolute
            j.swing1_deg, j.twist_deg = swing1, twist
            e = H.add_joint(pa, mesh, j)
            if e:
                notes.append("%s: %s" % (c, e))
    for a, b in EXTRA_NO_COLLISION:
        for x in sides(a):
            H.disable_collision_between(pa, x, b.format(s=x[-1]) if "{s}" in b else b)
    H.finish_physics_asset(pa, mesh)
    unreal.EditorAssetLibrary.save_loaded_asset(pa)
    return pa, errors, notes


def check(pa, mesh):
    lines = H.verify_human_physics_asset(pa, mesh, TOTAL_KG).split("\n")
    return lines[0].startswith("RESULT: PASS"), lines


def main():
    who = os.environ.get("MESH", "Female")
    mesh = unreal.load_asset(MESH % (who, who))
    err = None
    if mesh is None:
        err = "no mesh " + MESH % (who, who)
    else:
        pa, errors, notes = build(mesh)
        out = ["# P017 - PA_MetaHuman_Human", "", "Built on %s (%s). Asset: %s/%s" % (mesh.get_name(), who, DIR, NAME), ""]
        out += ["Builder errors: " + (", ".join(errors) if errors else "none"), "Joint notes: " + ("; ".join(notes) if notes else "none"), ""]
        verdicts, summary = [], ""
        for other in (("Female", "Male") if who == "Female" else ("Male",)):
            m = unreal.load_asset(MESH % (other, other))
            if m is None:
                out.append("(no %s mesh to check)" % other)
                continue
            ok, lines = check(pa, m)
            verdicts.append(ok)
            summary = lines[0]
            out += ["## Check on %s" % m.get_name(), "RESULT: " + ("PASS" if ok else "FAIL"), "```"] + lines + ["```", ""]
            for ln in lines:
                if ln.startswith("ERROR"):
                    unreal.log_warning("P017 [%s] %s" % (other, ln))
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "report.md").write_text("\n".join(out), encoding="utf-8")
        unreal.log("P017 %s builder_errors=%d verdicts=%s %s" % (NAME, len(errors), verdicts, summary))
        if errors or not all(verdicts):
            err = "P017 failed: see %s" % (OUT / "report.md")
    return err


try:
    error = main()
except Exception as e:  # shows in the live log and the done file
    import traceback
    unreal.log_error(traceback.format_exc())
    error = repr(e)
if "LIVE" not in globals():
    unreal.SystemLibrary.quit_editor()
elif error:
    raise RuntimeError(error)  # the live editor's done file then says FAILED
