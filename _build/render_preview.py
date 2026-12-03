"""
Blender-Skript: rendert preview_mesh.json (aus build_mbtrac.py) und schreibt
Shop-Bild + Mod-Icon als PNG (Umwandlung in DDS: make_store_images.py).

Aufruf:
  blender -b --factory-startup -P render_preview.py -- <preview_mesh.json> <ausgabeordner> [check]
"""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out_dir = argv[0], argv[1]
check_mode = len(argv) > 2 and argv[2] == "check"
os.makedirs(out_dir, exist_ok=True)

data = json.load(open(src, encoding="utf-8"))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

mats = {}
for name, col in data["materials"].items():
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (col[0], col[1], col[2], 1)
    bsdf.inputs["Roughness"].default_value = 0.35 if name in ("glass", "galv") else 0.6
    if name == "galv":
        bsdf.inputs["Metallic"].default_value = 0.8
    m.use_backface_culling = True
    mats[name] = m

for obj in data["objects"]:
    # GIANTS (x, y, z) -> Blender (x, -z, y)
    verts = [(v[0], -v[2], v[1]) for v in obj["v"]]
    me = bpy.data.meshes.new(obj["name"])
    me.from_pydata(verts, [], [tuple(t) for t in obj["t"]])
    me.update()
    me.materials.append(mats[obj["mat"]])
    o = bpy.data.objects.new(obj["name"], me)
    scene.collection.objects.link(o)

# Boden-Schattenfaenger nur im Check-Modus nicht noetig
world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.92, 0.95, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
scene.world = world

sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 4.0
sun_o = bpy.data.objects.new("sun", sun)
sun_o.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
scene.collection.objects.link(sun_o)

target = bpy.data.objects.new("target", None)
target.location = (0, 0.2, 1.55)
scene.collection.objects.link(target)

cam = bpy.data.cameras.new("cam")
cam.lens = 50
cam_o = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(cam_o)
scene.camera = cam_o
con = cam_o.constraints.new("TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"

scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
scene.render.film_transparent = not check_mode
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"


def render(path, res, loc):
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    cam_o.location = loc
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def write_dds(png_path, dds_path):
    img = bpy.data.images.load(png_path)
    w, h = img.size
    px = list(img.pixels)
    header = struct.pack("<4s7I44x8I4I4x",
                         b"DDS ", 124, 0x100F, h, w, w * 4, 0, 0,
                         32, 0x41, 0, 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000,
                         0x1000, 0, 0, 0)
    rows = []
    for y in range(h - 1, -1, -1):          # Blender: unten nach oben -> DDS: oben nach unten
        row = bytearray()
        for x in range(w):
            i = (y * w + x) * 4
            r, g, b, a = (max(0, min(255, int(round(c * 255)))) for c in px[i:i + 4])
            row += bytes((b, g, r, a))
        rows.append(bytes(row))
    with open(dds_path, "wb") as f:
        f.write(header)
        f.write(b"".join(rows))


if check_mode:
    render(os.path.join(out_dir, "check_front_left.png"), 900, (9.5, -10.5, 4.2))
    render(os.path.join(out_dir, "check_side.png"), 900, (-15.0, 0.2, 2.2))
    render(os.path.join(out_dir, "check_rear.png"), 900, (6.0, 12.0, 4.5))
else:
    store_png = os.path.join(out_dir, "store_mbtrac900turbo.png")
    render(store_png, 512, (9.5, -10.5, 4.2))
    # PNGs bleiben liegen: make_store_images.py wandelt sie mit dem GIANTS textureTool in komprimierte DDS
    # (unkomprimierte DDS -> "Warning (performance): ... raw format" im log.txt)
    import shutil
    shutil.copy(store_png, os.path.join(out_dir, "icon_mbtrac900turbo.png"))
print("RENDER_DONE")
