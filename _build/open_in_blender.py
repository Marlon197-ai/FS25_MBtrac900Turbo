"""
Baut aus preview_mesh.json (kompletter Stand aus build_mbtrac.py) eine .blend-Datei zum Ansehen.

  blender --background --factory-startup --python open_in_blender.py -- <preview_mesh.json> <ausgabe.blend>

Danach die .blend normal in Blender oeffnen. Nur zum Anschauen: Aenderungen dort fliessen NICHT
zurueck in den Mod (Quelle bleiben build_mbtrac.py und blender_model.py).
"""
import json
import math
import sys

import bmesh
import bpy

args = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = args[0], args[1]
data = json.load(open(SRC, encoding="utf-8"))
ALPHA = {"glass": 0.28}
METAL = {"galv": 0.9}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

mats = {}
for name, rgb in data["materials"].items():
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45
    bsdf.inputs["Metallic"].default_value = METAL.get(name, 0.0)
    if name in ALPHA:
        bsdf.inputs["Alpha"].default_value = ALPHA[name]
        bsdf.inputs["Roughness"].default_value = 0.05
    m.diffuse_color = (*rgb, ALPHA.get(name, 1.0))   # Farbe im Solid-Modus
    mats[name] = m

# Ein Blender-Objekt je Teil (Name vor dem letzten _Material)
groups = {}
for obj in data["objects"]:
    base = obj["name"].rsplit("_" + obj["mat"], 1)[0]
    groups.setdefault(base, []).append(obj)

coll = bpy.data.collections.new("MBtrac900turbo")
scene.collection.children.link(coll)
tex_mats = {}


def textured(mname, path):
    """Material mit gebackener Textur (Farbe aus dem Bild, Glanz/Metall wie das Grundmaterial)."""
    key = (mname, path)
    if key not in tex_mats:
        m = mats[mname].copy()
        m.name = mname + "_tex"
        nt = m.node_tree
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(path, check_existing=True)
        nt.links.new(img.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
        tex_mats[key] = m
    return tex_mats[key]


for base, objs in groups.items():
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    mat_list = []
    for o in objs:
        mi = len(mat_list)
        mat_list.append(textured(o["mat"], o["tex"]) if "tex" in o else mats[o["mat"]])
        vs = [bm.verts.new((p[0], -p[2], p[1])) for p in o["v"]]   # GIANTS -> Blender
        for a, b, c in o["t"]:
            try:
                f = bm.faces.new((vs[a], vs[b], vs[c]))
                f.material_index = mi
            except ValueError:
                continue   # doppelte Flaeche
            if "uv" in o:
                for loop, vi in zip(f.loops, (a, b, c)):
                    loop[uv_layer].uv = o["uv"][vi]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(base)
    bm.to_mesh(me)
    bm.free()
    for m in mat_list:
        me.materials.append(m)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(35))
    ob = bpy.data.objects.new(base, me)
    coll.objects.link(ob)

# Boden, Sonne, Kamera
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
bpy.context.active_object.name = "Boden"
sun = bpy.data.objects.new("Sonne", bpy.data.lights.new("Sonne", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("Kamera", bpy.data.cameras.new("Kamera"))
cam.location = (6.5, -7.5, 3.6)
cam.rotation_euler = (math.radians(75), 0, math.radians(40))
scene.collection.objects.link(cam)
scene.camera = cam
world = bpy.data.worlds.new("Welt")
world.color = (0.55, 0.65, 0.78)
scene.world = world

# Ansicht beim Oeffnen: Materialvorschau
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.shading.type = "MATERIAL"

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("BLEND_OK", OUT, len(groups), "Teile")
