import bpy, bmesh, sys
from mathutils import Vector
for o in bpy.data.objects:
    if o.name.startswith("SM_hide"):
        pass
import importlib
