"""
Textur-Backen fuer den MB trac 900 turbo Forst (Blender 5.3, Cycles).

Aufruf (macht build_mbtrac.py automatisch, nur fuer geaenderte Teile):
  blender --background --factory-startup --python bake_textures.py -- <bake_input.json> <cache_dir>

Eingabe: je Teil (Schluessel = Hash der Geometrie) die Dreiecke je Material in Knoten-Koordinaten.
Ausgabe je Teil im cache_dir:
  <key>.json          neue Dreiecke mit UVs (gleiche Positionen und Normalen, Glas unveraendert)
  <key>_diffuse.png   Grundfarbe x Ambient Occlusion, Schmutz in Ritzen, leichte Farbschwankung

Ablauf je Teil: Mesh mit den Original-Normalen aufbauen -> Smart-UV-Projektion -> in Cycles backen:
AO (Verdeckung) und DIFFUSE/COLOR (Materialfarbe je Texel) -> in numpy mischen -> PNG.
Glas wird nicht gebacken (bleibt eigenes, durchsichtiges Material) und verdeckt beim AO nichts.

UV-Konvention im GIANTS Editor geprueft (2026-11-30, Testquad + renderScreenshot): v = 1 ist oben im Bild,
wie in Blender. PNG wird darum normal (Zeile 0 = oben) gespeichert.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
SRC, CACHE = args[0], args[1]
data = json.load(open(SRC, encoding="utf-8"))
COLORS = data["materials"]                 # name -> lineare RGB-Farbe (wie diffuseColor in der i3d)
NO_BAKE = set(data.get("no_bake", []))     # Materialien, die nicht in die Textur kommen (Glas)
TEXEL_PER_M = 300.0                        # Ziel-Aufloesung (Pixel je Meter Oberflaeche, Wurzel der Flaeche)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.render.bake.margin = 6
if scene.world is None:
    scene.world = bpy.data.worlds.new("w")
scene.world.light_settings.distance = 0.9   # AO-Reichweite in Metern (2026-12-02: 0.6 -> 0.9, Nutzerwunsch staerker)


def mat_for(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        rgb = COLORS.get(name, (0.5, 0.5, 0.5))
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    return m


def build_object(key, parts):
    """Mesh aus den Teil-Dreiecken (ohne NO_BAKE-Materialien) mit Original-Normalen."""
    me = bpy.data.meshes.new(key)
    verts, vnormals, faces, face_mats, mats = [], [], [], [], []
    for mname, part in parts.items():
        if mname in NO_BAKE:
            continue
        mi = len(mats)
        mats.append(mname)
        base = len(verts)
        verts.extend(p for p, n, uv in part["v"])
        vnormals.extend(n for p, n, uv in part["v"])      # Eingabe ist schon je Normale getrennt
        for tri in part["t"]:
            faces.append(tuple(base + i for i in tri))
            face_mats.append(mi)
    me.from_pydata(verts, [], faces)
    for mname in mats:
        me.materials.append(mat_for(mname))
    me.polygons.foreach_set("material_index", face_mats)
    me.validate(clean_customdata=False)
    me.normals_split_custom_set_from_vertices(vnormals)
    ob = bpy.data.objects.new(key, me)
    scene.collection.objects.link(ob)
    return ob, mats


def surface_area(ob):
    return sum(p.area for p in ob.data.polygons)


def unwrap(ob, size):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    margin = 5.0 / size
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(ob, mats, size, kind, pass_filter=None):
    img = bpy.data.images.new(f"{ob.name}_{kind}", size, size, float_buffer=True, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    for mname in mats:
        nt = bpy.data.materials[mname].node_tree
        node = nt.nodes.get("bakeTarget") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "bakeTarget"
        node.image = img
        nt.nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    kw = {"type": kind, "margin": 6, "use_clear": True}
    if pass_filter:
        kw["pass_filter"] = pass_filter
    bpy.ops.object.bake(**kw)
    px = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(size, size, 4)[:, :, :3]           # Zeile 0 = unten (Blender)


def blur(a, r):
    """Einfacher Kastenfilter (separierbar) fuer Rauschen und Schmutzverlauf."""
    k = 2 * r + 1
    for axis in (0, 1):
        c = np.cumsum(np.pad(a, [(r + 1, r) if i == axis else (0, 0) for i in range(a.ndim)], mode="edge"),
                      axis=axis)
        a = (np.take(c, range(k, c.shape[axis]), axis=axis) - np.take(c, range(0, c.shape[axis] - k), axis=axis)) / k
    return a


def compose(color, ao, seed):
    """Grundfarbe x AO, Schmutz in verdeckten Bereichen, leichte grossflaechige Farbschwankung."""
    rng = np.random.default_rng(seed)
    h, w = ao.shape[:2]
    occ = np.clip(ao[:, :, 0], 0.0, 1.0)
    shade = 0.15 + 0.85 * np.power(occ, 1.5)                   # Ritzen deutlich dunkler, nie ganz schwarz (2026-12-02 verstaerkt)
    noise = blur(rng.standard_normal((h, w)).astype(np.float32), max(2, h // 64))
    noise = noise / (np.abs(noise).max() + 1e-6)
    dirt_mask = np.clip((0.75 - occ) / 0.45, 0, 1) * np.clip(0.6 + 0.6 * noise, 0, 1)
    dirt = np.array([0.10, 0.08, 0.055], dtype=np.float32)    # Erde/Staub (linear)
    out = color * shade[:, :, None] * (1.0 + 0.05 * noise[:, :, None])
    out = out * (1 - 0.55 * dirt_mask[:, :, None]) + dirt * 0.55 * dirt_mask[:, :, None]
    return np.clip(out, 0, 1)


def to_srgb(lin):
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


def save_png(lin, path):
    """Lineare Farbe -> sRGB -> PNG. Array-Zeile 0 = unten (Blender-Reihenfolge), Blender speichert richtig herum."""
    h, w = lin.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = to_srgb(lin)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def export(ob, mats, parts):
    """Dreiecke mit UVs zurueckschreiben; Positionen/Normalen aus der Eingabe (unveraendert)."""
    me = ob.data
    uvl = me.uv_layers.active.data
    out = {}
    for mname, part in parts.items():          # Glas unveraendert durchreichen
        if mname in NO_BAKE:
            out[mname] = {"v": part["v"], "t": part["t"]}
    # Zuordnung Mesh-Vertex -> (Position, Normale) aus der Eingabe in Aufbaureihenfolge
    src = []
    for mname, part in parts.items():
        if mname not in NO_BAKE:
            src.extend(part["v"])
    corner_normals = me.corner_normals
    idx_maps = {}
    for poly in me.polygons:
        mname = mats[poly.material_index]
        o = out.setdefault(mname, {"v": [], "t": []})
        imap = idx_maps.setdefault(mname, {})
        tri = []
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv = uvl[li].uv
            n = corner_normals[li].vector
            key = (vi, round(uv[0], 5), round(uv[1], 5), round(n[0], 3), round(n[1], 3), round(n[2], 3))
            k = imap.get(key)
            if k is None:
                k = len(o["v"])
                imap[key] = k
                p = src[vi][0]
                o["v"].append([p, [round(c, 4) for c in n], [round(uv[0], 5), round(uv[1], 5)]])
            tri.append(k)
        o["t"].append(tri)
    return out


os.makedirs(CACHE, exist_ok=True)
for key, item in data["shapes"].items():
    parts = item["parts"]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    ob, mats = build_object(key, parts)
    if not ob.data.polygons:
        json.dump({"parts": parts, "size": 0}, open(os.path.join(CACHE, key + ".json"), "w"))
        continue
    area = surface_area(ob)
    size = int(2 ** round(math.log2(max(128.0, min(2048.0, math.sqrt(area) * TEXEL_PER_M)))))
    unwrap(ob, size)
    scene.cycles.samples = 48
    ao = bake(ob, mats, size, "AO")
    scene.cycles.samples = 1
    col = bake(ob, mats, size, "DIFFUSE", {"COLOR"})
    final = compose(col, ao, seed=int(key[:8], 16))
    save_png(final, os.path.join(CACHE, key + "_diffuse.png"))
    with open(os.path.join(CACHE, key + ".json"), "w", encoding="utf-8") as f:
        json.dump({"parts": export(ob, mats, parts), "size": size, "name": item["name"]}, f)
    print(f"BAKED {item['name']} {key} size={size} area={area:.2f}", flush=True)
print("BAKE_OK")
