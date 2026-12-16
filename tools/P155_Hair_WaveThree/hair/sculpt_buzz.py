"""Blender -b -P tools/P155_Hair_WaveThree/hair/sculpt_buzz.py. P155 shell, P156 density in Col.B."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
import build_hair as h
import bpy
import numpy as np

views = h.GATED / "sculpt"
views.mkdir(parents=True, exist_ok=True)


def stubble(c, style, A, R):
    male = c.sex == "M"
    # Azimuth and polar angle. Recession, temple point, ear arch and nape.
    line = ([(0,72),(16,67),(30,65),(37,65),(40,76),(53,82),
             (61,100),(66,100),(70,85),(82,78),(97,81),(111,98),
             (122,122),(142,134),(180,138)] if male else
            [(0,70),(14,69),(27,67),(34,68),(42,75),(54,81),
             (62,95),(66,94),(72,84),(84,81),(98,85),(113,104),
             (125,121),(148,132),(180,135)])
    center = h.Vector((0,-.018 if male else -.014,c.z_top-(.105 if male else .093)))
    grid = dict(A=A,R=R,P=np.zeros((R+1,A,3)),feather=np.zeros((R+1,A)))
    for j in range(A):
        az = 360*j/A
        angle = min(az,360-az)
        edge = np.interp(angle,*zip(*line))
        for i in range(R+1):
            t = i/R
            d = h.dir_from(az,edge*t)
            hit = c.head_bvh.ray_cast(center,d,1)[0]
            if hit is None:
                raise ValueError((az,t))
            grid["P"][i,j] = hit+d*(.00045+.64/A**2+.09/R**2)
            fade = np.clip((1-t)*edge/(4 if male and angle<60 else 8),0,1)
            density = .84-.19*h.smoothstep(45,105,t*edge)
            grid["feather"][i,j] = density*fade
    part = h.shell_mesh(c,style,grid)
    part["col"][0,2] = .84
    return dict(part,kind="shell")


def preview_material(c):
    # Clay approximation of P156 coverage. UE uses the strand atlas and temporal dithering.
    mat = h.clay((.03,.025,.024),.65)
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED")
    attr = tree.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Col"
    split = tree.nodes.new("ShaderNodeSeparateColor")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 190
    noise.inputs["Detail"].default_value = 1
    contrast = tree.nodes.new("ShaderNodeMath")
    contrast.operation="MULTIPLY_ADD"
    contrast.inputs[1].default_value=3
    contrast.inputs[2].default_value=-.5
    strength = tree.nodes.new("ShaderNodeMath")
    strength.operation="MULTIPLY"
    strength.use_clamp=True
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (.62,.50,.44,1) if c.sex=="F" else (.55,.43,.38,1)
    mix.inputs[2].default_value = (.016,.013,.012,1)
    for source,target in [(attr.outputs[0],split.inputs[0]),(noise.outputs[0],contrast.inputs[0]),
                          (contrast.outputs[0],strength.inputs[0]),(split.outputs[2],strength.inputs[1]),
                          (strength.outputs[0],mix.inputs[0]),(mix.outputs[0],shader.inputs["Base Color"])]:
        tree.links.new(source,target)
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    coverage = tree.nodes.new("ShaderNodeMixShader")
    output = next(n for n in tree.nodes if n.type=="OUTPUT_MATERIAL")
    tree.links.new(split.outputs[2],coverage.inputs[0])
    tree.links.new(transparent.outputs[0],coverage.inputs[1])
    tree.links.new(shader.outputs[0],coverage.inputs[2])
    tree.links.new(coverage.outputs[0],output.inputs[0])
    return mat


for sex in ("M","F"):
    c = h.load_scene(sex)
    style = h.STYLES["quiff_short" if sex=="M" else "bob_sweep"]
    out = h.ROOT / "assets/hair/sculpt" / sex
    out.mkdir(parents=True,exist_ok=True)
    mat = h.hair_material(style)
    shell = h.build_shell_grid(c,style,40,18)
    guides = h.load_guides("quiff_short" if sex=="M" else "bob_sweep")
    bones = h.chain_bones(c,h.make_locks_guided(c,style,shell,guides,90))
    obs = []
    for lod,(a,r) in enumerate([(96,40),(64,28),(40,18),(22,9)]):
        ob,_ = h.make_object(c,style,[stubble(c,style,a,r)],"Buzz"+sex+str(lod),bones,mat)
        ob.hide_render = lod!=0
        obs.append(ob)
    cam = h.setup_preview(c,obs[0],(440,460))
    sc = bpy.context.scene
    sc.render.engine="CYCLES"
    sc.cycles.samples=16
    sc.cycles.use_denoising=True
    obs[0].data.materials[0]=preview_material(c)
    for az in ([] if "--no-render" in sys.argv else (0,45,100,145,-35)):
        h.aim(cam,c,az,dist=1.16,dz=.025)
        h.render(views/f"{'male_' if sex=='M' else ''}buzz_{az}.png")
    obs[0].data.materials[0]=mat
    h.export_fbx(c,h.make_armature(c,bones),obs,out,"buzz_"+sex)


