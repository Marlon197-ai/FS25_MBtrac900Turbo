"""
Blender-Modellteile fuer den MB trac 900 turbo (Blender 5.3, ohne GIANTS-Exporter).

Aufruf (macht build_mbtrac.py automatisch):
  blender --background --factory-startup --python blender_model.py -- <ausgabe.json>

Blender baut die Formen (Fasen, Drehkoerper, gehaertete Normalen), das Skript schreibt die fertigen
Dreiecke als JSON. build_mbtrac.py setzt sie in die i3d ein.

Koordinaten: Alle Angaben hier in GIANTS-Koordinaten (X links, Y oben, Z vorne). Umrechnung nach
Blender (Z oben): B = (x, -z, y), zurueck: G = (bx, bz, -by). Beides hat Determinante +1, die
Dreiecks-Umlaufrichtung bleibt also erhalten.
"""
import json
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = sys.argv[sys.argv.index("--") + 1]


def g2b(p):
    return Vector((p[0], -p[2], p[1]))


def b2g(v):
    return (v[0], v[2], -v[1])


# ------------------------------------------------------------------ Szene leeren, Materialien
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
MATS = {}


def mat(name):
    if name not in MATS:
        MATS[name] = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    return MATS[name]


PARTS = {}  # Teilname -> Liste Objekte


def new_obj(part, name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(mat(m))
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    PARTS.setdefault(part, []).append(ob)
    return ob


def add_bevel(ob, width, segments=3, angle=40, harden=True):
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = harden
    m.miter_outer = "MITER_ARC"
    return m


def box_into(bm, center, size, rot=(0, 0, 0), mat_index=0):
    """Quader in GIANTS-Koordinaten (rot in Grad, Reihenfolge X, Y, Z wie im Generator)."""
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    rx, ry, rz = (math.radians(a) for a in rot)
    # Rotation in GIANTS-Koordinaten aufbauen, dann in Blender umrechnen
    rg = Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")
    for v in verts:
        g = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        g = rg @ g
        v.co = g2b((g.x + center[0], g.y + center[1], g.z + center[2]))
    faces = {f for v in verts for f in v.link_faces}
    for f in faces:
        f.material_index = mat_index
    return verts


def rbox(part, name, matname, center, size, bevel, segments=3, rot=(0, 0, 0)):
    bm = bmesh.new()
    box_into(bm, center, size, rot)
    ob = new_obj(part, name, bm, [matname])
    add_bevel(ob, bevel, segments)
    return ob


def lathe(part, name, matname, profile, steps=64, sharp_angle=35):
    """Drehkoerper um die X-Achse. profile: geschlossene Liste (x, r) in GIANTS-Koordinaten."""
    bm = bmesh.new()
    vs = [bm.verts.new(g2b((x, r, 0))) for x, r in profile]
    edges = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.spin(bm, geom=vs + edges, axis=(1, 0, 0), cent=(0, 0, 0), angle=2 * math.pi,
                   steps=steps, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(part, name, bm, [matname])
    ob.data.set_sharp_from_angle(angle=math.radians(sharp_angle))
    return ob


# ================================================================== RAD (links; rechts = gespiegelt)
# Masse aus build_mbtrac.py: WHEEL_R 0.76, WHEEL_W 0.45. Aussenseite links = +X.
TREAD_R = 0.722
LUG_H = 0.76 - TREAD_R
tire_profile = [(0.200, 0.505), (0.222, 0.575), (0.228, 0.640), (0.214, 0.692), (0.180, 0.716),
                (0.120, TREAD_R), (-0.120, TREAD_R), (-0.180, 0.716), (-0.214, 0.692),
                (-0.228, 0.640), (-0.222, 0.575), (-0.200, 0.505)]
lathe("wheel", "tire", "tire", tire_profile, steps=72, sharp_angle=50)

# Stollen: Forstreifen mit Winkelprofil, je Seite 20, versetzt
bm = bmesh.new()
N_LUG = 20
for side in (1, -1):
    for i in range(N_LUG):
        a = 2 * math.pi * (i + (0.5 if side < 0 else 0)) / N_LUG
        r = TREAD_R + LUG_H / 2 - 0.004
        # Stollen erst im lokalen Raum (x quer, y radial, z tangential), dann um die Radachse drehen
        loc = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        tilt = math.radians(28) * side
        for v in loc:
            x, y, z = v.co.x * 0.215, v.co.y * (LUG_H + 0.008), v.co.z * 0.085
            # Winkel (Chevron): Drehung um die radiale Achse
            x, z = x * math.cos(tilt) - z * math.sin(tilt), x * math.sin(tilt) + z * math.cos(tilt)
            x += side * 0.105
            y += r
            # Drehung um X (Radachse)
            gy, gz = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
            v.co = g2b((x, gy, gz))
lugs = new_obj("wheel", "lugs", bm, ["tire"])
add_bevel(lugs, 0.010, 2)

# Felge rot: Felgenbett mit Hoernern + nach aussen gewoelbte Schuessel
lathe("wheel", "rimBarrel", "red",
      [(0.218, 0.538), (0.204, 0.538), (0.192, 0.497), (-0.192, 0.497), (-0.204, 0.538), (-0.218, 0.538),
       (-0.218, 0.472), (0.218, 0.472)], steps=64, sharp_angle=40)
lathe("wheel", "rimDisc", "red",
      [(0.045, 0.476), (0.072, 0.476), (0.112, 0.300), (0.122, 0.150), (0.097, 0.150), (0.087, 0.300),
       (0.047, 0.476)], steps=64, sharp_angle=40)
# Nabe schwarz, Radmuttern verzinkt
lathe("wheel", "hub", "black",
      [(-0.12, 0.152), (0.128, 0.152), (0.135, 0.13), (0.135, 0.095), (0.175, 0.085), (0.18, 0.0),
       (-0.12, 0.0)], steps=32, sharp_angle=35)
bm = bmesh.new()
for i in range(8):
    a = 2 * math.pi * i / 8
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.016, radius2=0.016, depth=0.035)
    for v in res["verts"]:
        # Kegel liegt entlang Blender-Z; umlegen auf X (Radachse) und auf Lochkreis setzen
        x, y, z = v.co.z + 0.15, v.co.x, v.co.y
        y += 0.115
        gy, gz = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        v.co = g2b((x, gy, gz))
nuts = new_obj("wheel", "nuts", bm, ["galv"])
add_bevel(nuts, 0.003, 1)

# ================================================================== KAROSSERIE AUSSEN
# Motorhaube oliv mit runden Kanten (ersetzt den Haubenquader + Deckel aus dem Generator)
rbox("body", "hood", "olive", (0, 1.43, 1.45), (1.10, 0.66, 1.70), bevel=0.075, segments=4)
rbox("body", "hoodSeam", "oliveDark", (0, 1.735, 1.45), (1.02, 0.012, 1.60), bevel=0.004, segments=1)
# Kotfluegel: Deckblech + Seitenschuerze, Kanten gerundet
for s in (1, -1):
    rbox("body", f"fenderFrontTop{s}", "olive", (s * 0.98, 1.64, 1.30), (0.62, 0.045, 1.35), bevel=0.02)
    rbox("body", f"fenderFrontSide{s}", "olive", (s * 1.275, 1.48, 1.30), (0.045, 0.34, 1.35), bevel=0.02)
    rbox("body", f"fenderRearTop{s}", "olive", (s * 0.98, 1.56, -1.30), (0.62, 0.045, 1.45), bevel=0.02)
    rbox("body", f"fenderRearSide{s}", "olive", (s * 1.275, 1.42, -1.30), (0.045, 0.30, 1.45), bevel=0.02)
# Dach: weisse Schale mit runden Kanten + gelber Dachrahmen
rbox("body", "roofShell", "roof", (0, 2.83, -0.18), (1.78, 0.10, 1.52), bevel=0.045, segments=4)
rbox("body", "roofFrame", "yellow", (0, 2.76, -0.18), (1.72, 0.06, 1.46), bevel=0.02)
# Front-Stossfaenger
rbox("body", "bumper", "black", (0, 0.78, 2.32), (0.95, 0.36, 0.28), bevel=0.03)


# ================================================================== KABINE
# Masse wie in build_mbtrac.py: X +-0.85, Z 0.50 .. -0.90, Boden 1.10, Bruestung 1.90.
CAB_X, CAB_ZF, CAB_ZR, CAB_FLOOR, CAB_BELT = 0.85, 0.50, -0.90, 1.10, 1.90
CAB_R = 0.07          # Eckradius (geschaetzt nach Fotos: deutlich gerundete senkrechte Kanten)


def round_rect(hx, zf, zr, r, seg=6):
    """Umriss in GIANTS-XZ, gegen den Uhrzeigersinn von oben gesehen (X links, Z vorne)."""
    pts = []
    zc = (zf + zr) / 2
    hz = (zf - zr) / 2
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            # Ecke vorne-links zuerst: Winkel von +X Richtung +Z
            pts.append((cx + r * math.cos(a), zc + cz + r * math.sin(a)))
    return pts


def shell(part, name, matname, outline, y0, y1, thickness):
    """Senkrechte Wand entlang eines geschlossenen Umrisses, nach innen aufgedickt."""
    bm = bmesh.new()
    lo = [bm.verts.new(g2b((x, y0, z))) for x, z in outline]
    hi = [bm.verts.new(g2b((x, y1, z))) for x, z in outline]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.normal_update()
    # Normale der Wand auf der +X-Seite muss nach +X (Blender +X) zeigen, sonst alle umdrehen
    side = max(bm.faces, key=lambda f: f.calc_center_median().x)
    if side.normal.x < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = new_obj(part, name, bm, [matname])
    ob.data.set_sharp_from_angle(angle=math.radians(30))
    sol = ob.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = thickness
    sol.offset = -1.0
    sol.use_even_offset = True
    return ob


cab_outline = round_rect(CAB_X, CAB_ZF, CAB_ZR, CAB_R)
shell("body", "cabLower", "yellow", cab_outline, CAB_FLOOR - 0.06, CAB_BELT, 0.03)
# Bruestungsleiste (Regenleiste) rundum, etwas groesser
shell("body", "cabBelt", "yellow", round_rect(CAB_X + 0.015, CAB_ZF + 0.015, CAB_ZR - 0.015, CAB_R + 0.015),
      CAB_BELT - 0.025, CAB_BELT + 0.025, 0.025)
# Eckpfosten oben, gerundet
for s in (1, -1):
    for z in (0.45, -0.85):
        rbox("body", f"pillar{s}{z}", "yellow", (s * 0.80, (2.76 + CAB_BELT) / 2, z), (0.10, 2.76 - CAB_BELT, 0.10),
             bevel=0.035, segments=3)


# ================================================================== UEBERROLLBUEGEL (Rohr mit Biegungen)
def fillet_path(points, radius, seg=6):
    """Polylinie mit runden Ecken (Radius) in GIANTS-Koordinaten."""
    P = [Vector(p) for p in points]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        d1, d2 = (a - b).normalized(), (c - b).normalized()
        ang = d1.angle(d2)
        t = radius / math.tan(ang / 2)
        p1, p2 = b + d1 * t, b + d2 * t
        # Kreisbogen ueber quadratische Bezier-Naeherung (reicht optisch)
        for k in range(seg + 1):
            u = k / seg
            out.append((1 - u) ** 2 * p1 + 2 * (1 - u) * u * b + u ** 2 * p2)
    out.append(P[-1])
    return out


def tube(part, name, matname, points, r, radius_bend=0.16):
    pts = fillet_path(points, radius_bend)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        b = g2b(q)
        p.co = (b.x, b.y, b.z, 1.0)
    sp.use_smooth = True
    cu.materials.append(mat(matname))
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    PARTS.setdefault(part, []).append(ob)
    return ob


RB_X, RB_TOP, RB_ZF, RB_ZR = 0.97, 3.02, 0.68, -1.08
tube("body", "rollbarFront", "galv", [(RB_X, 1.60, RB_ZF), (RB_X, RB_TOP, RB_ZF), (-RB_X, RB_TOP, RB_ZF),
                                      (-RB_X, 1.60, RB_ZF)], 0.05)
tube("body", "rollbarRear", "galv", [(RB_X, 1.45, RB_ZR), (RB_X, RB_TOP, RB_ZR), (-RB_X, RB_TOP, RB_ZR),
                                     (-RB_X, 1.45, RB_ZR)], 0.05)
for s in (1, -1):
    tube("body", f"rollbarSide{s}", "galv", [(s * RB_X, RB_TOP, RB_ZF - 0.16), (s * RB_X, RB_TOP, RB_ZR + 0.16)], 0.05)
    # Fussplatten der Buegel
    rbox("body", f"rollbarFootF{s}", "black", (s * RB_X, 1.60, RB_ZF), (0.16, 0.03, 0.16), bevel=0.008, segments=1)
    rbox("body", f"rollbarFootR{s}", "black", (s * RB_X, 1.45, RB_ZR), (0.16, 0.03, 0.16), bevel=0.008, segments=1)


# ================================================================== EXPORT
def export_part(objs):
    deps = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in objs:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        cn = me.corner_normals
        uv = me.uv_layers.active.data if me.uv_layers.active else None
        mw = ob.matrix_world
        nw = mw.to_3x3()
        for lt in me.loop_triangles:
            mname = me.materials[lt.material_index].name
            part = out.setdefault(mname, {"v": [], "t": [], "_idx": {}})
            tri = []
            for li in lt.loops:
                vi = me.loops[li].vertex_index
                p = b2g(mw @ me.vertices[vi].co)
                n = b2g((nw @ cn[li].vector).normalized())
                t = tuple(uv[li].uv) if uv else (0.0, 0.0)
                key = (ob.name, vi, round(n[0], 3), round(n[1], 3), round(n[2], 3), round(t[0], 4), round(t[1], 4))
                idx = part["_idx"].get(key)
                if idx is None:
                    idx = len(part["v"])
                    part["_idx"][key] = idx
                    part["v"].append([[round(c, 5) for c in p], [round(c, 4) for c in n],
                                      [round(t[0], 4), round(t[1], 4)]])
                tri.append(idx)
            part["t"].append(tri)
        ev.to_mesh_clear()
    for p in out.values():
        del p["_idx"]
    return out


result = {name: export_part(objs) for name, objs in PARTS.items()}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, separators=(",", ":"))
stats = {k: sum(len(m["t"]) for m in v.values()) for k, v in result.items()}
print("BLENDER_PARTS_OK", OUT, stats)
