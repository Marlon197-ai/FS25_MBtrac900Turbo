"""
Blender-Modellteile fuer den MB trac 900 turbo Forst (Blender 5.3, ohne GIANTS-Exporter).

Aufruf (macht build_mbtrac.py automatisch):
  blender --background --factory-startup --python blender_model.py -- <ausgabe.json>

Blender baut die Formen (Fasen, Drehkoerper, Rohre, gehaertete Normalen), das Skript schreibt die
fertigen Dreiecke als JSON. build_mbtrac.py setzt sie in die i3d ein.

Koordinaten: Alle Angaben hier in GIANTS-Koordinaten (X links, Y oben, Z vorne). Umrechnung nach
Blender (Z oben): B = (x, -z, y), zurueck: G = (bx, bz, -by). Beides hat Determinante +1, die
Dreiecks-Umlaufrichtung bleibt also erhalten.

Vorbild: Fotoserie "MB-trac 900 turbo (440.173) Werner Forst" (Wikimedia Commons, CC BY-SA),
angesehen am 2026-11-29. Masse: Radstand 2,40 m, Breite 2,14 m, Hoehe 2,83 m (Wikibooks). Alles
Uebrige ist aus den Fotos geschaetzt.
"""
import json
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = sys.argv[sys.argv.index("--") + 1]

# ------------------------------------------------------------------ Hauptmasse (mit build_mbtrac.py abgleichen!)
WHEEL_R, WHEEL_W = 0.66, 0.43
TRACK_X = 0.85
AXLE_F, AXLE_R = 1.20, -1.20
CAB_X, CAB_ZF, CAB_ZR = 0.85, 0.70, -0.70          # Kabine (Weltkoordinaten)
CAB_FLOOR, CAB_BELT, CAB_ROOF = 1.20, 1.90, 2.74    # Boden, Bruestung, Dachrahmen-Mitte
CAGE_X, CAGE_ZF, CAGE_ZR, CAGE_TOP = 0.95, 0.80, -0.80, 2.97
DECK_Y = 1.15                                        # Oberkante Heckplattform


def g2b(p):
    return Vector((p[0], -p[2], p[1]))


def b2g(v):
    return (v[0], v[2], -v[1])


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


def rot_g(rot):
    rx, ry, rz = (math.radians(a) for a in rot)
    return Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")


def box_into(bm, center, size, rot=(0, 0, 0)):
    verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    rg = rot_g(rot)
    for v in verts:
        g = rg @ Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        v.co = g2b((g.x + center[0], g.y + center[1], g.z + center[2]))
    return verts


def rbox(part, name, matname, center, size, bevel=0.0, segments=3, rot=(0, 0, 0)):
    bm = bmesh.new()
    box_into(bm, center, size, rot)
    ob = new_obj(part, name, bm, [matname])
    if bevel > 0:
        add_bevel(ob, bevel, segments)
    return ob


def tbox(part, name, matname, z0, z1, w0, h0, w1, h1, y0=0.0, y1=0.0, x=0.0, bevel=0.02, segments=2):
    """Verjuengter Kastenquerschnitt entlang Z (z0 > z1): Breite/Hoehe/Mitte an beiden Enden."""
    bm = bmesh.new()
    verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    for v in verts:
        sx, sy, sz = (1 if c > 0 else -1 for c in v.co)
        front = sz > 0
        w, h, yc, z = (w0, h0, y0, z0) if front else (w1, h1, y1, z1)
        v.co = g2b((x + sx * w / 2, yc + sy * h / 2, z))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(part, name, bm, [matname])
    if bevel > 0:
        add_bevel(ob, bevel, segments)
    return ob


def gcyl(part, name, matname, p0, p1, r, seg=16, bevel=0.0, r1=None):
    """Zylinder (oder Kegelstumpf mit r1) von p0 nach p1, GIANTS-Koordinaten."""
    bm = bmesh.new()
    a, b = g2b(p0), g2b(p1)
    d = b - a
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r1 is None else r1,
                                depth=d.length)
    q = d.normalized().to_track_quat("Z", "Y")
    mid = (a + b) / 2
    for v in res["verts"]:
        v.co = q @ v.co + mid
    ob = new_obj(part, name, bm, [matname])
    ob.data.set_sharp_from_angle(angle=math.radians(40))
    if bevel > 0:
        add_bevel(ob, bevel, 2, harden=False)
    return ob


def lathe(part, name, matname, profile, steps=64, sharp_angle=35, at=(0, 0, 0)):
    """Drehkoerper um die X-Achse. profile: geschlossene Liste (x, r)."""
    bm = bmesh.new()
    vs = [bm.verts.new(g2b((x + at[0], r, 0))) for x, r in profile]
    edges = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.spin(bm, geom=vs + edges, axis=(1, 0, 0), cent=g2b((0, 0, 0)), angle=2 * math.pi,
                   steps=steps, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.translate(bm, verts=bm.verts, vec=g2b((0, at[1], at[2])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(part, name, bm, [matname])
    ob.data.set_sharp_from_angle(angle=math.radians(sharp_angle))
    return ob


def sweep(part, name, matname, path_yz, x, w, t, taper=1.0, bevel=0.0):
    """Rechteckquerschnitt entlang eines Pfads in der YZ-Ebene (Breite w in X, Dicke t).
    taper: Dicke am Ende relativ zum Anfang."""
    bm = bmesh.new()
    P = [Vector((0, y, z)) for y, z in path_yz]
    rings = []
    n = len(P)
    for i, p in enumerate(P):
        tng = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        nrm = Vector((0, -tng.z, tng.y))
        th = t * (1 + (taper - 1) * i / (n - 1)) / 2
        ring = []
        for sx, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            q = p + nrm * (sn * th)
            ring.append(bm.verts.new(g2b((x + sx * w / 2, q.y, q.z))))
        rings.append(ring)
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(part, name, bm, [matname])
    ob.data.set_sharp_from_angle(angle=math.radians(30))
    if bevel > 0:
        add_bevel(ob, bevel, 2)
    return ob


def round_rect(hx, zf, zr, r, seg=6):
    pts = []
    zc, hz = (zf + zr) / 2, (zf - zr) / 2
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), zc + cz + r * math.sin(a)))
    return pts


def shell(part, name, matname, outline, y0, y1, thickness):
    bm = bmesh.new()
    lo = [bm.verts.new(g2b((x, y0, z))) for x, z in outline]
    hi = [bm.verts.new(g2b((x, y1, z))) for x, z in outline]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.normal_update()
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


def fillet_path(points, radius, seg=6):
    P = [Vector(p) for p in points]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        d1, d2 = (a - b).normalized(), (c - b).normalized()
        t = radius / math.tan(d1.angle(d2) / 2)
        p1, p2 = b + d1 * t, b + d2 * t
        for k in range(seg + 1):
            u = k / seg
            out.append((1 - u) ** 2 * p1 + 2 * (1 - u) * u * b + u ** 2 * p2)
    out.append(P[-1])
    return out


def tube(part, name, matname, points, r, radius_bend=0.16, caps=True):
    pts = fillet_path(points, radius_bend) if len(points) > 2 else [Vector(p) for p in points]
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 3
    cu.use_fill_caps = caps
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


def nut_ring(part, name, matname, x, r_circle, n, r_nut=0.014, depth=0.03, axis="X", center=(0, 0, 0)):
    bm = bmesh.new()
    for i in range(n):
        a = 2 * math.pi * i / n
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r_nut, radius2=r_nut, depth=depth)
        for v in res["verts"]:
            lx, ly, lz = v.co.z + x, v.co.x, v.co.y          # zyklisch: Kegelachse -> X
            ly += r_circle
            gy, gz = ly * math.cos(a) - lz * math.sin(a), ly * math.sin(a) + lz * math.cos(a)
            v.co = g2b((lx + center[0], gy + center[1], gz + center[2]))
    ob = new_obj(part, name, bm, [matname])
    add_bevel(ob, 0.003, 1)
    return ob


# ================================================================== RAD (links; rechts gespiegelt)
# 24-Zoll-Felge (Felge ca. 55 % des Reifendurchmessers laut Foto), Industrie-/Forst-Stollen.
TREAD_R = WHEEL_R - 0.040
hw = WHEEL_W / 2
lathe("wheel", "tire", "tire",
      [(hw - 0.025, 0.348), (hw - 0.004, 0.420), (hw, 0.500), (hw - 0.014, 0.572), (hw - 0.045, 0.606),
       (hw - 0.100, TREAD_R), (-(hw - 0.100), TREAD_R), (-(hw - 0.045), 0.606), (-(hw - 0.014), 0.572),
       (-hw, 0.500), (-(hw - 0.004), 0.420), (-(hw - 0.025), 0.348)], steps=72, sharp_angle=50)
bm = bmesh.new()
N_LUG = 18
for side in (1, -1):
    for i in range(N_LUG):
        a = 2 * math.pi * (i + (0.5 if side < 0 else 0)) / N_LUG
        loc = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        tilt = -math.radians(32) * side   # V-Spitze oben in Fahrtrichtung (+Z), Nutzerhinweis
        for v in loc:
            lx, ly, lz = v.co.x * 0.23, v.co.y * 0.048, v.co.z * 0.105
            lx, lz = lx * math.cos(tilt) - lz * math.sin(tilt), lx * math.sin(tilt) + lz * math.cos(tilt)
            lx += side * (hw * 0.48)
            ly += TREAD_R + 0.016
            gy, gz = ly * math.cos(a) - lz * math.sin(a), ly * math.sin(a) + lz * math.cos(a)
            v.co = g2b((lx, gy, gz))
lugs = new_obj("wheel", "lugs", bm, ["tire"])
add_bevel(lugs, 0.012, 2)
# Felge rot (eigenes Material "rim", spaeter im Shop umfaerbbar)
lathe("wheel", "rimBarrel", "rim",
      [(0.205, 0.372), (0.190, 0.372), (0.180, 0.338), (-0.180, 0.338), (-0.190, 0.372), (-0.205, 0.372),
       (-0.205, 0.312), (0.205, 0.312)], steps=56, sharp_angle=40)
lathe("wheel", "rimDisc", "rim",
      [(0.040, 0.318), (0.064, 0.318), (0.098, 0.220), (0.105, 0.135), (0.082, 0.135), (0.075, 0.220),
       (0.042, 0.318)], steps=56, sharp_angle=40)
lathe("wheel", "hub", "black",
      [(-0.06, 0.137), (0.112, 0.137), (0.118, 0.12), (0.118, 0.08), (0.160, 0.072), (0.166, 0.0),
       (-0.06, 0.0)], steps=32, sharp_angle=35)
nut_ring("wheel", "nuts", "galv", 0.132, 0.10, 8)

# Radnabe / Planetengehaeuse innen (dreht nicht mit, lenkt vorne mit) -> eigener Knoten
lathe("hub", "hubBell", "black",
      [(-0.05, 0.0), (-0.05, 0.20), (-0.09, 0.20), (-0.12, 0.165), (-0.27, 0.13), (-0.30, 0.11),
       (-0.30, 0.0)], steps=32, sharp_angle=35)
nut_ring("hub", "hubBolts", "galv", -0.105, 0.18, 10, r_nut=0.011, depth=0.02)

# ================================================================== KAROSSERIE AUSSEN
# Motorhaube gelbgruen, schmal (Foto: deutlich schmaler als die Kabine), runde Kanten
HOOD_X, HOOD_Y0, HOOD_Y1, HOOD_Z0, HOOD_Z1 = 0.45, 1.00, 1.62, CAB_ZF, 1.92   # Laenge 4,15 m (Wikibooks)
rbox("body", "hood", "yellow", (0, (HOOD_Y0 + HOOD_Y1) / 2, (HOOD_Z0 + HOOD_Z1) / 2),
     (2 * HOOD_X, HOOD_Y1 - HOOD_Y0, HOOD_Z1 - HOOD_Z0), bevel=0.06, segments=4)
for s_ in (1, -1):        # Fugen der Haubenklappe (duenne Linien oben)
    rbox("body", f"hoodSeam{s_}", "black", (s_ * (HOOD_X - 0.09), HOOD_Y1 + 0.001, 1.38), (0.008, 0.006, 1.12))
rbox("body", "hoodSeamFront", "black", (0, HOOD_Y1 + 0.001, 1.94), (2 * HOOD_X - 0.18, 0.006, 0.008))
for s in (1, -1):                                   # Lueftungsschlitze seitlich
    for i in range(5):
        rbox("body", f"louver{s}{i}", "black", (s * (HOOD_X + 0.002), 1.42, 1.52 + i * 0.07), (0.012, 0.14, 0.03),
             bevel=0.004, segments=1)
# Kuehlergrill mit Schutzgitter (orange) vorne
rbox("body", "grilleFrame", "black", (0, 1.30, HOOD_Z1 + 0.01), (0.74, 0.50, 0.03), bevel=0.01)
for i in range(7):
    rbox("body", f"grilleBar{i}", "red", (0, 1.08 + i * 0.072, HOOD_Z1 + 0.085), (0.78, 0.022, 0.022))
for s in (1, -1):    # Halter des Schutzgitters
    rbox("body", f"guardMount{s}", "red", (s * 0.40, 1.30, HOOD_Z1 + 0.05), (0.03, 0.46, 0.08))
for i in range(6):
    rbox("body", f"grilleV{i}", "red", (-0.35 + i * 0.14, 1.30, HOOD_Z1 + 0.09), (0.022, 0.52, 0.022))
# Frontgewicht / Stossfaenger
rbox("body", "bumper", "black", (0, 0.78, HOOD_Z1 + 0.12), (0.90, 0.34, 0.26), bevel=0.03)
# Rahmen und Antriebsblock (unter Haube und Kabine)
rbox("body", "frame", "black", (0, 0.95, 0.30), (0.62, 0.26, 3.70), bevel=0.02)
rbox("body", "engineBlock", "black", (0, 0.82, 0.20), (0.50, 0.30, 1.60), bevel=0.04)

# Kabine: Wand mit runden Ecken, Regenleiste, Eckpfosten, Dach
CAB_R = 0.07
shell("body", "cabLower", "yellow", round_rect(CAB_X, CAB_ZF, CAB_ZR, CAB_R), CAB_FLOOR - 0.06, CAB_BELT, 0.03)
shell("body", "cabBelt", "yellow", round_rect(CAB_X + 0.015, CAB_ZF + 0.015, CAB_ZR - 0.015, CAB_R + 0.015),
      CAB_BELT - 0.025, CAB_BELT + 0.025, 0.025)
for s in (1, -1):
    for z in (CAB_ZF - 0.05, CAB_ZR + 0.05):
        rbox("body", f"pillar{s}{z}", "yellow", (s * 0.80, (CAB_ROOF + CAB_BELT) / 2, z), (0.10, CAB_ROOF - CAB_BELT, 0.10),
             bevel=0.035)
rbox("body", "roofShell", "roof", (0, CAB_ROOF + 0.07, 0), (1.78, 0.10, 1.52), bevel=0.045, segments=4)
rbox("body", "roofFrame", "yellow", (0, CAB_ROOF, 0), (1.72, 0.06, 1.46), bevel=0.02)

# Kasten unter der Kabine (Tank/Batterie, orange laut Foto) + Trittstufen
for s in (1, -1):
    rbox("body", f"sideBox{s}", "red", (s * 0.73, 0.88, 0.0), (0.24, 0.52, 0.80), bevel=0.025)
    STEP_YS = (0.36, 0.57, 0.78, 0.99)   # 4 Stufen, Abstand 0,21 m bis Kabinenboden 1,20 m
    for i, y in enumerate(STEP_YS):
        rbox("body", f"step{i}_{s}", "galv", (s * 0.90, y, 0.10), (0.16, 0.025, 0.42), bevel=0.006, segments=1)
    for z in (-0.10, 0.30):
        rbox("body", f"stepHold{s}{z}", "black", (s * 0.90, (STEP_YS[0] + STEP_YS[-1]) / 2, z),
             (0.03, STEP_YS[-1] - STEP_YS[0] + 0.02, 0.03))
# Frontlader-Konsolen (orange) an der Haube
for s in (1, -1):
    rbox("body", f"loaderConsole{s}", "red", (s * (HOOD_X + 0.05), 1.20, 1.05), (0.10, 0.46, 0.60), bevel=0.02)
    rbox("body", f"loaderPinBoss{s}", "black", (s * (HOOD_X + 0.11), 1.30, 0.92), (0.04, 0.16, 0.16), bevel=0.01)

# Heckplattform (orange), schmaler als die Spur, damit die Hinterraeder frei laufen
rbox("body", "deck", "red", (0, DECK_Y - 0.05, -1.35), (1.20, 0.10, 1.25), bevel=0.015)
rbox("body", "deckBox", "red", (0, DECK_Y - 0.30, -1.35), (0.70, 0.40, 1.15), bevel=0.02)
gcyl("body", "hydTank", "red", (0.55, DECK_Y + 0.17, -0.95), (0.10, DECK_Y + 0.17, -0.95), 0.16, 20, bevel=0.01)
rbox("body", "craneBase", "red", (0, DECK_Y + 0.15, -1.55), (0.72, 0.30, 0.66), bevel=0.03)

# Achsen: Differential mittig, Achsrohre bis kurz vor die Naben, Kardanwelle, Spurstange vorne
for zc, name in ((AXLE_F, "front"), (AXLE_R, "rear")):
    gcyl("body", f"axleTube_{name}", "black", (TRACK_X - 0.32, WHEEL_R, zc), (-(TRACK_X - 0.32), WHEEL_R, zc), 0.085, 20)
    lathe("body", f"diff_{name}", "black", [(-0.20, 0.0), (-0.20, 0.13), (-0.12, 0.21), (0.12, 0.21), (0.20, 0.13),
                                             (0.20, 0.0)], steps=28, at=(0, WHEEL_R, zc))
    gcyl("body", f"diffNeck_{name}", "black", (0, WHEEL_R, zc - math.copysign(0.10, zc)),
         (0, WHEEL_R + 0.05, zc - math.copysign(0.32, zc)), 0.09, 16)
gcyl("body", "propShaft", "galv", (0, WHEEL_R + 0.06, AXLE_F - 0.32), (0, WHEEL_R + 0.06, AXLE_R + 0.32), 0.04, 12)
gcyl("body", "tieRod", "black", (TRACK_X - 0.22, WHEEL_R - 0.04, AXLE_F - 0.17),
     (-(TRACK_X - 0.22), WHEEL_R - 0.04, AXLE_F - 0.17), 0.022, 10)
gcyl("body", "steerCylinder", "black", (0.45, WHEEL_R + 0.02, AXLE_F - 0.13), (-0.05, WHEEL_R + 0.02, AXLE_F - 0.13),
     0.04, 14)
gcyl("body", "steerRod", "galv", (-0.05, WHEEL_R + 0.02, AXLE_F - 0.13), (-0.42, WHEEL_R + 0.02, AXLE_F - 0.13),
     0.018, 10)

# ================================================================== KAEFIG (orange, Rohr mit Biegungen)
# Laut Foto: vordere Pfosten vor der Kabine, hintere dahinter, oben ein Rechteckrahmen mit runden Ecken.
CR = 0.045
CAGE_FOOT_F = 1.30       # vorne auf Konsole an der Haube (Vorderrad laeuft darunter frei)
tube("body", "cageFront", "red", [(CAGE_X, CAGE_FOOT_F, CAGE_ZF), (CAGE_X, CAGE_TOP, CAGE_ZF),
                                  (-CAGE_X, CAGE_TOP, CAGE_ZF), (-CAGE_X, CAGE_FOOT_F, CAGE_ZF)], CR, 0.18)
CAGE_FOOT_R = 1.31       # hinten ueber dem Hinterrad, Ausleger zur Plattform
tube("body", "cageRear", "red", [(CAGE_X, CAGE_FOOT_R, CAGE_ZR), (CAGE_X, CAGE_TOP, CAGE_ZR),
                                 (-CAGE_X, CAGE_TOP, CAGE_ZR), (-CAGE_X, CAGE_FOOT_R, CAGE_ZR)], CR, 0.18)
for s in (1, -1):
    tube("body", f"cageSide{s}", "red", [(s * CAGE_X, CAGE_TOP, CAGE_ZF - 0.02), (s * CAGE_X, CAGE_TOP, CAGE_ZR + 0.02)], CR)
    # Fussplatten + Konsole vorne zur Kabine
    rbox("body", f"cageFootF{s}", "red", (s * CAGE_X, CAGE_FOOT_F - 0.02, CAGE_ZF), (0.14, 0.04, 0.14), bevel=0.008)
    rbox("body", f"cageArmF{s}", "red", (s * (CAGE_X + CAB_X) / 2, CAGE_FOOT_F + 0.03, (CAGE_ZF + CAB_ZF) / 2 + 0.02),
         (CAGE_X - CAB_X + 0.06, 0.06, 0.14), bevel=0.01)
    rbox("body", f"cageFootR{s}", "red", (s * CAGE_X, CAGE_FOOT_R - 0.02, CAGE_ZR), (0.14, 0.04, 0.14), bevel=0.008)
    rbox("body", f"cageArmR{s}", "red", (s * (CAGE_X + 0.58) / 2, CAGE_FOOT_R - 0.07, CAGE_ZR), (CAGE_X - 0.52, 0.08, 0.10),
         bevel=0.01)
    rbox("body", f"cageBracketR{s}", "red", (s * 0.58, (DECK_Y + CAGE_FOOT_R) / 2 - 0.05, CAGE_ZR), (0.06, 0.20, 0.10),
         bevel=0.01)
    # Streben Kaefig -> Kabinendach (Halter)
    gcyl("body", f"cageStay{s}", "red", (s * CAGE_X, CAGE_TOP - 0.02, 0.0), (s * 0.86, CAB_ROOF + 0.05, 0.0), 0.02, 10)

# ================================================================== AUSPUFF, LUFTFILTER, SPIEGEL, LEUCHTEN
# Auspuff und Luftfilter mittig auf der Motorhaube (Wunsch Nutzer, Foto 2: Auspuff senkrecht auf der Haube)
EX_Z, AF_Z = 1.62, 1.08
gcyl("body", "exhaustFlange", "black", (0, HOOD_Y1 - 0.01, EX_Z), (0, HOOD_Y1 + 0.03, EX_Z), 0.09, 20, bevel=0.005)
gcyl("body", "exhaustPipe", "galv", (0, HOOD_Y1, EX_Z), (0, 2.62, EX_Z), 0.055, 18)
gcyl("body", "exhaustShield", "black", (0, 1.85, EX_Z), (0, 2.40, EX_Z), 0.072, 20, bevel=0.004)   # Hitzeschutz
for y in (1.92, 2.10, 2.28):
    rbox("body", f"shieldSlot{y}", "galv", (0, y, EX_Z + 0.071), (0.07, 0.012, 0.006))
tube("body", "exhaustTip", "galv", [(0, 2.60, EX_Z), (0, 2.72, EX_Z), (0, 2.78, EX_Z - 0.06)], 0.055, 0.07)
rbox("body", "exhaustFlap", "black", (0, 2.80, EX_Z - 0.10), (0.13, 0.008, 0.13), rot=(-30, 0, 0))
gcyl("body", "airFlange", "black", (0, HOOD_Y1 - 0.01, AF_Z), (0, HOOD_Y1 + 0.03, AF_Z), 0.085, 20, bevel=0.005)
gcyl("body", "airIntake", "black", (0, HOOD_Y1, AF_Z), (0, 2.30, AF_Z), 0.055, 18)
gcyl("body", "airHoseClamp", "galv", (0, 1.80, AF_Z), (0, 1.83, AF_Z), 0.06, 18)
lathe("body", "preCleaner", "black", [(0.0, 0.0), (0.0, 0.06), (0.05, 0.095), (0.15, 0.095), (0.18, 0.06), (0.18, 0.0)],
      steps=24)   # liegt auf der X-Achse -> unten senkrecht gestellt
pc = PARTS["body"][-1]
pc.matrix_world = Matrix.Translation(g2b((0, 2.28, AF_Z))) @ Matrix.Rotation(math.radians(-90), 4, "Y")
lathe("body", "preCleanerBowl", "galv", [(0.0, 0.0), (0.0, 0.08), (0.06, 0.08), (0.06, 0.0)], steps=24)
pcb = PARTS["body"][-1]
pcb.matrix_world = Matrix.Translation(g2b((0, 2.46, AF_Z))) @ Matrix.Rotation(math.radians(-90), 4, "Y")

# Griffe: Tuergriffe (Hebel auf Grundplatte), Haltegriffe neben den Tueren, Griffe an Haube und Kuehler
DOOR_Z, DOOR_Y = 0.50, 1.82            # Lage wie der Tuerbeschlag in build_mbtrac.py
for s in (1, -1):
    rbox("body", f"doorHandlePlate{s}", "black", (s * (CAB_X + 0.012), DOOR_Y, DOOR_Z), (0.012, 0.07, 0.16), bevel=0.004)
    tube("body", f"doorHandle{s}", "galv", [(s * (CAB_X + 0.015), DOOR_Y, DOOR_Z + 0.06),
                                            (s * (CAB_X + 0.05), DOOR_Y, DOOR_Z + 0.04),
                                            (s * (CAB_X + 0.05), DOOR_Y, DOOR_Z - 0.09)], 0.011, 0.025)
    gcyl("body", f"doorLock{s}", "galv", (s * (CAB_X + 0.01), DOOR_Y - 0.06, DOOR_Z + 0.05),
         (s * (CAB_X + 0.025), DOOR_Y - 0.06, DOOR_Z + 0.05), 0.016, 12)
    for z in (CAB_ZF - 0.10, CAB_ZR + 0.10):   # senkrechte Haltegriffe an den Kabinenecken
        tube("body", f"grabHandle{s}{z}", "black", [(s * (CAB_X + 0.01), 1.30, z), (s * (CAB_X + 0.07), 1.33, z),
                                                    (s * (CAB_X + 0.07), 1.82, z), (s * (CAB_X + 0.01), 1.85, z)],
             0.016, 0.04)
    # Haubengriff seitlich vorne (zum Oeffnen der Haube)
    tube("body", f"hoodHandle{s}", "black", [(s * (HOOD_X + 0.005), 1.50, 1.82 - 0.08), (s * (HOOD_X + 0.05), 1.50, 1.80 - 0.08),
                                             (s * (HOOD_X + 0.05), 1.50, 1.62 - 0.08), (s * (HOOD_X + 0.005), 1.50, 1.60 - 0.08)],
         0.013, 0.03)
# Kuehlergriff oben am Grill (Buegel quer)
tube("body", "grilleHandle", "black", [(0.22, HOOD_Y1 - 0.06, HOOD_Z1 + 0.10), (0.20, HOOD_Y1 - 0.06, HOOD_Z1 + 0.17),
                                       (-0.20, HOOD_Y1 - 0.06, HOOD_Z1 + 0.17), (-0.22, HOOD_Y1 - 0.06, HOOD_Z1 + 0.10)],
     0.014, 0.04)
# Spiegel: Rohrausleger von der vorderen Kabinenecke, schwarzes Gehaeuse, Glas
for s in (1, -1):
    tube("body", f"mirrorArm{s}", "black", [(s * 0.86, 2.30, CAB_ZF - 0.05), (s * 1.02, 2.40, CAB_ZF - 0.02),
                                            (s * 1.08, 2.42, CAB_ZF - 0.02)], 0.014, 0.05)
    rbox("body", f"mirrorHead{s}", "black", (s * 1.10, 2.42, CAB_ZF - 0.04), (0.05, 0.30, 0.20), bevel=0.012)
    rbox("body", f"mirrorGlass{s}", "galv", (s * 1.10, 2.42, CAB_ZF - 0.066), (0.04, 0.27, 0.005))
    # Blinker vorne an den Kabinenecken (Dachhoehe) + Positionsleuchte
    rbox("body", f"indicatorF{s}", "lightOrange", (s * 0.80, CAB_ROOF + 0.03, CAB_ZF + 0.03), (0.10, 0.06, 0.04), bevel=0.01)
    rbox("body", f"indicatorFHousing{s}", "black", (s * 0.80, CAB_ROOF + 0.03, CAB_ZF + 0.005), (0.12, 0.08, 0.03), bevel=0.008)
    # Scheinwerfer im Grill (Gehaeuse; die Lichtquelle kommt aus dem Basisspiel)
    rbox("body", f"headlightHousing{s}", "black", (s * 0.30, 1.45, HOOD_Z1 + 0.035), (0.20, 0.13, 0.05), bevel=0.015)
    rbox("body", f"headlightLens{s}", "galv", (s * 0.30, 1.45, HOOD_Z1 + 0.062), (0.17, 0.10, 0.006))
    # Rueckleuchten an der Plattform hinten
    # Rueckleuchten hoch an den hinteren Kaefigpfosten (Heck ist durch die Seilwinde verdeckt)
    RL = (s * CAGE_X, 1.60, CAGE_ZR - CR - 0.035)
    rbox("body", f"rearLampHousing{s}", "black", RL, (0.12, 0.24, 0.05), bevel=0.01)
    rbox("body", f"rearLampRed{s}", "lightRed", (RL[0], RL[1] - 0.05, RL[2] - 0.026), (0.09, 0.10, 0.006))
    rbox("body", f"rearLampOrange{s}", "lightOrange", (RL[0], RL[1] + 0.07, RL[2] - 0.026), (0.09, 0.07, 0.006))
    rbox("body", f"rearLampClamp{s}", "galv", (RL[0], RL[1], CAGE_ZR), (0.11, 0.03, 0.11))
# Arbeitsscheinwerfer auf dem Dach vorne und hinten (Foto: Dach vorne mittig)
for z, rot in ((CAB_ZF - 0.12, 0), (CAB_ZR + 0.12, 180)):
    rbox("body", f"workLamp{z}", "black", (0, CAB_ROOF + 0.18, z), (0.18, 0.12, 0.10), bevel=0.015)
    rbox("body", f"workLampLens{z}", "galv", (0, CAB_ROOF + 0.18, z + (0.051 if rot == 0 else -0.051)),
         (0.15, 0.09, 0.006))
# Rundumleuchte-Sockel
gcyl("body", "beaconBase", "black", (0.55, CAB_ROOF + 0.12, -0.30), (0.55, CAB_ROOF + 0.16, -0.30), 0.06, 16)

# ================================================================== FEINDETAILS
# Scheibenwischer vorn (Arm + Blatt auf der Frontscheibe, Lager unten), GESCHAETZT
WIPE_Z = CAB_ZF - 0.01
for x0, ang in ((0.32, 25), (-0.28, 25)):
    a = math.radians(ang)
    top = (x0 - 0.40 * math.sin(a), CAB_BELT + 0.06 + 0.40 * math.cos(a))
    gcyl("body", f"wiperPivot{x0}", "black", (x0, CAB_BELT + 0.06, WIPE_Z + 0.005), (x0, CAB_BELT + 0.06, WIPE_Z + 0.04),
         0.018, 10)
    tube("body", f"wiperArm{x0}", "black", [(x0, CAB_BELT + 0.06, WIPE_Z + 0.03), (top[0], top[1], WIPE_Z + 0.03)],
         0.007, 0.02)
    tube("body", f"wiperBlade{x0}", "rubber", [(top[0] + 0.20 * math.sin(a), top[1] - 0.20 * math.cos(a), WIPE_Z + 0.015),
                                              (top[0] - 0.20 * math.sin(a), top[1] + 0.20 * math.cos(a), WIPE_Z + 0.015)],
         0.008, 0.02)
for s in (1, -1):
    # Tuerscharniere an der hinteren Tuerkante
    for y in (CAB_FLOOR + 0.25, CAB_BELT - 0.05, CAB_ROOF - 0.20):
        gcyl("body", f"doorHinge{s}{y}", "black", (s * (CAB_X + 0.018), y - 0.05, -0.42),
             (s * (CAB_X + 0.018), y + 0.05, -0.42), 0.016, 10)
    # Abschlepphaken vorn am Stossfaenger
    tube("body", f"towHook{s}", "black", [(s * 0.32, 0.86, HOOD_Z1 + 0.25), (s * 0.32, 0.86, HOOD_Z1 + 0.33),
                                          (s * 0.32, 0.76, HOOD_Z1 + 0.35), (s * 0.32, 0.70, HOOD_Z1 + 0.30)], 0.022, 0.04)
    # Haubenverschluss (Spannverschluss) vorn seitlich
    rbox("body", f"hoodLatch{s}", "galv", (s * (HOOD_X + 0.008), HOOD_Y1 - 0.10, HOOD_Z1 - 0.10), (0.012, 0.08, 0.03),
         bevel=0.003)
# Tankdeckel aussen am linken Kasten (oben liegt der Kabinenboden auf), Verschluesse am rechten Kasten
gcyl("body", "fuelNeck", "black", (0.85, 1.00, -0.25), (0.89, 1.00, -0.25), 0.04, 16)
gcyl("body", "fuelCap", "black", (0.89, 1.00, -0.25), (0.915, 1.00, -0.25), 0.055, 16, bevel=0.004)
for z in (-0.25, 0.25):
    rbox("body", f"boxLatch{z}", "galv", (-0.855, 0.98, z), (0.012, 0.05, 0.04), bevel=0.003)

# ================================================================== KRAN (je Teil im eigenen Knoten-Koordinatensystem)
# Saeule (Knoten craneRotY, Ursprung = Oberkante Kranbock); Arm1 dreht bei y = 0.68 um X.
lathe("craneColumn", "slewRing", "black", [(-0.0, 0.0), (0.0, 0.34), (0.10, 0.34), (0.10, 0.0)], steps=40)
cc = PARTS["craneColumn"][-1]
cc.matrix_world = Matrix.Rotation(math.radians(-90), 4, "Y")   # Drehachse X -> senkrecht nach oben
nut_ring("craneColumn", "slewBolts", "galv", 0.0, 0.30, 18, r_nut=0.012, depth=0.02)
cb = PARTS["craneColumn"][-1]
cb.matrix_world = Matrix.Translation(g2b((0, 0.11, 0))) @ Matrix.Rotation(math.radians(-90), 4, "Y")
rbox("craneColumn", "columnBody", "red", (0, 0.40, 0.0), (0.40, 0.58, 0.40), bevel=0.04)
for s in (1, -1):
    rbox("craneColumn", f"cheek{s}", "red", (s * 0.17, 0.70, 0.0), (0.05, 0.30, 0.36), bevel=0.02)
gcyl("craneColumn", "pin1", "galv", (-0.22, 0.68, 0), (0.22, 0.68, 0), 0.05, 16)
# Anlenkbock vorne unten fuer die beiden Hubzylinder (Zylinder selbst: eigene Knoten, siehe unten)
LIFT_X, LIFT_BASE, LIFT_REF = 0.29, (0.14, 0.28), (-0.17, -0.55)   # MIT build_mbtrac.py ABGLEICHEN
KNUCKLE_BASE, KNUCKLE_REF = (0.30, -0.50), (0.20, 0.30)              # (y, z) in Arm1 bzw. Arm2
rbox("craneColumn", "liftBracket", "red", (0, LIFT_BASE[0], 0.25), (0.40, 0.14, 0.12), bevel=0.015)
for s in (1, -1):
    rbox("craneColumn", f"liftLug{s}", "red", (s * 0.215, LIFT_BASE[0], LIFT_BASE[1] - 0.02), (0.03, 0.14, 0.16),
         bevel=0.008)
gcyl("craneColumn", "liftPinBase", "galv", (-0.36, *LIFT_BASE), (0.36, *LIFT_BASE), 0.03, 12)

# Arm 1 (Hauptarm), dreht um X am Ursprung, zeigt nach -Z bis Arm2-Gelenk bei z = -2.22
tbox("craneArm1", "boom1", "red", 0.12, -2.32, 0.24, 0.34, 0.20, 0.24, y0=0.0, y1=0.0, bevel=0.025)
gcyl("craneArm1", "boom1Boss", "red", (-0.15, 0, 0), (0.15, 0, 0), 0.10, 20)
gcyl("craneArm1", "boom1Pin", "galv", (-0.18, 0, 0), (0.18, 0, 0), 0.05, 14)
for s in (1, -1):
    rbox("craneArm1", f"boom1Fork{s}", "red", (s * 0.12, 0, -2.22), (0.04, 0.26, 0.28), bevel=0.02)
gcyl("craneArm1", "tipPin", "galv", (-0.15, 0, -2.22), (0.15, 0, -2.22), 0.045, 14)
# Anlenkung Hubzylinder unten am Arm (Querbolzen mit Laschen) und Knickzylinder oben (Bock)
gcyl("craneArm1", "liftPinArm", "galv", (-0.36, *LIFT_REF), (0.36, *LIFT_REF), 0.03, 12)
for s in (1, -1):
    rbox("craneArm1", f"liftArmLug{s}", "red", (s * 0.19, LIFT_REF[0] + 0.03, LIFT_REF[1]), (0.17, 0.12, 0.14),
         bevel=0.01)
for s in (1, -1):
    rbox("craneArm1", f"knuckleLug{s}", "red", (s * 0.05, (0.14 + KNUCKLE_BASE[0]) / 2 + 0.03, KNUCKLE_BASE[1]),
         (0.025, KNUCKLE_BASE[0] - 0.08, 0.16), bevel=0.006)
gcyl("craneArm1", "knucklePinBase", "galv", (-0.08, *KNUCKLE_BASE), (0.08, *KNUCKLE_BASE), 0.025, 12)
for s in (1, -1):        # Hydraulikschlaeuche schwarz am Arm entlang
    tube("craneArm1", f"hose1{s}", "hose", [(s * 0.07, 0.20, 0.10), (s * 0.07, 0.19, -1.0), (s * 0.07, 0.15, -2.15)],
         0.016, 0.3)

# Arm 2 (Knickarm) mit Teleskop (fest ausgefahren), Ursprung = Gelenk, zeigt nach -Z, Rotator bei z = -2.05
tbox("craneArm2", "boom2", "red", 0.10, -1.45, 0.20, 0.28, 0.17, 0.20, bevel=0.02)
gcyl("craneArm2", "boom2Boss", "red", (-0.10, 0, 0), (0.10, 0, 0), 0.09, 18)
# Hebel fuer den Knickzylinder (zeigt nach oben-hinten, ueber den Drehpunkt hinaus)
_kl = math.hypot(*KNUCKLE_REF)
for s in (1, -1):
    rbox("craneArm2", f"knuckleLever{s}", "red", (s * 0.05, KNUCKLE_REF[0] / 2, KNUCKLE_REF[1] / 2),
         (0.025, 0.12, _kl + 0.06), rot=(math.degrees(math.atan2(-KNUCKLE_REF[0], KNUCKLE_REF[1])), 0, 0),
         bevel=0.008)
gcyl("craneArm2", "knucklePinRef", "galv", (-0.08, *KNUCKLE_REF), (0.08, *KNUCKLE_REF), 0.025, 12)
tbox("craneArm2", "telescope", "black", -1.40, -2.02, 0.13, 0.15, 0.13, 0.15, bevel=0.012)
rbox("craneArm2", "telescopeEnd", "red", (0, 0, -2.02), (0.15, 0.17, 0.08), bevel=0.012)
for s in (1, -1):
    tube("craneArm2", f"hose2{s}", "hose", [(s * 0.07, 0.17, 0.05), (s * 0.07, 0.16, -1.30), (s * 0.06, 0.14, -1.90),
                                            (s * 0.04, 0.05, -2.10)], 0.015, 0.15)
# Rotator: Gelenkstueck, Drehmotor, Greiferkopf (Zinken hangen bei y = +-0.06, z = -0.46)
rbox("craneRotator", "link", "red", (0, 0, -0.07), (0.10, 0.12, 0.16), bevel=0.012)
gcyl("craneRotator", "linkPin", "galv", (-0.08, 0, 0), (0.08, 0, 0), 0.03, 12)
gcyl("craneRotator", "rotatorBody", "black", (0, 0, -0.14), (0, 0, -0.30), 0.10, 20, bevel=0.008)
gcyl("craneRotator", "rotatorRing", "galv", (0, 0, -0.30), (0, 0, -0.32), 0.115, 20)
rbox("craneRotator", "grappleHead", "red", (0, 0, -0.40), (0.30, 0.22, 0.16), bevel=0.02)
for s in (1, -1):
    rbox("craneRotator", f"headPlate{s}", "red", (s * 0.13, 0, -0.44), (0.025, 0.30, 0.14), bevel=0.01)
gcyl("craneRotator", "grappleCyl", "red", (0, 0.10, -0.36), (0, -0.10, -0.36), 0.035, 12)


def claw(part, sign, xs):
    """Grosse gebogene Zinke (Foto: zwei breite, stark gekruemmte Zinken)."""
    path = [(0.00, 0.0), (0.09, -0.08), (0.17, -0.24), (0.20, -0.44), (0.17, -0.64), (0.09, -0.80), (0.00, -0.88)]
    for i, x in enumerate(xs):
        sweep(part, f"tine{i}", "red", [(sign * y, z) for y, z in path], x, 0.09, 0.06, taper=0.45, bevel=0.008)
    gcyl(part, "clawTube", "red", (-0.15, sign * 0.05, -0.05), (0.15, sign * 0.05, -0.05), 0.04, 14)
    gcyl(part, "clawPin", "galv", (-0.16, 0, 0), (0.16, 0, 0), 0.028, 12)


claw("craneClawLeft", 1, (0.075, -0.075))
claw("craneClawRight", -1, (0.0,))


# Hydraulikzylinder (eigene Knoten fuer cylindered/movingParts). Gehaeuse: Ursprung = Anlenkauge, laeuft
# entlang +Z (Z zeigt im Spiel auf den Referenzpunkt). Kolbenstange: Ursprung = Stangenauge am Referenzpunkt,
# Stange laeuft nach -Z zurueck ins Gehaeuse. Laengen: MIT build_mbtrac.py (CYLINDERS) ABGLEICHEN.
def hyd_cylinder(name, body_len, rod_len, r_body, r_rod):
    body, rod = name + "Body", name + "Rod"
    gcyl(body, "eye", "red", (-0.045, 0, 0), (0.045, 0, 0), r_body * 0.75, 16)
    gcyl(body, "tube", "red", (0, 0, 0.04), (0, 0, body_len - 0.03), r_body, 20, bevel=0.004)
    gcyl(body, "head", "black", (0, 0, body_len - 0.03), (0, 0, body_len), r_body * 0.85, 20)
    for s in (1, -1):    # Leitungsanschluesse
        gcyl(body, f"port{s}", "galv", (0, r_body * 0.6, 0.10 if s > 0 else body_len - 0.10),
             (0, r_body + 0.025, 0.10 if s > 0 else body_len - 0.10), 0.014, 8)
    gcyl(rod, "rod", "galv", (0, 0, -rod_len), (0, 0, -0.03), r_rod, 14)
    gcyl(rod, "rodEye", "galv", (-0.04, 0, 0), (0.04, 0, 0), r_rod * 1.2, 14)


hyd_cylinder("liftCyl", 0.72, 0.55, 0.065, 0.032)
hyd_cylinder("knuckleCyl", 1.18, 0.95, 0.060, 0.030)

# Rueckeschild (Knoten rearBlade, Ursprung = Mitte der Platte auf Hoehe Drehpunkt-Knoten). Wird senkrecht
# gehoben (Translation), bleibt also in jeder Hoehe senkrecht -> zum Poltern. Kantig nach Fotos 1 und 3:
# senkrechte Platte mit Rahmen, flache Bodenplatte nach hinten, Schneide; Versteifungen zur Traktorseite. Rot.
# MIT build_mbtrac.py ABGLEICHEN: BLADE_Z, BLADE_GUIDE_X, BLADE_GUIDE_Z.
BL_W, BL_Y0, BL_Y1, SHELF_D = 2.05, -0.90, -0.12, 0.40
BLADE_Z, BLADE_GUIDE_X, BLADE_GUIDE_Z = -2.25, 0.30, -2.06      # Welt-Z Platte, Fuehrungsrohre
GZ = BLADE_GUIDE_Z - BLADE_Z                                     # Fuehrung im Schild-Koordinatensystem
rbox("rearBlade", "plate", "red", (0, (BL_Y0 + BL_Y1) / 2, 0), (BL_W, BL_Y1 - BL_Y0, 0.035), bevel=0.004)
rbox("rearBlade", "shelf", "red", (0, BL_Y0 + 0.015, -SHELF_D / 2), (BL_W, 0.03, SHELF_D), bevel=0.004)
rbox("rearBlade", "cuttingEdge", "black", (0, BL_Y0 + 0.012, -SHELF_D - 0.06), (BL_W, 0.025, 0.12), bevel=0.003)
rbox("rearBlade", "topTube", "red", (0, BL_Y1 - 0.04, 0.06), (BL_W, 0.08, 0.10), bevel=0.008)
rbox("rearBlade", "bottomTube", "red", (0, BL_Y0 + 0.07, 0.05), (BL_W, 0.08, 0.08), bevel=0.008)
for s in (1, -1):
    rbox("rearBlade", f"sideTube{s}", "red", (s * (BL_W / 2 - 0.04), (BL_Y0 + BL_Y1) / 2, 0.05),
         (0.08, BL_Y1 - BL_Y0, 0.08), bevel=0.008)
for x in (-0.65, 0.0, 0.65):   # senkrechte Versteifungen (Flachstahl hochkant)
    rbox("rearBlade", f"rib{x}", "red", (x, (BL_Y0 + BL_Y1) / 2, 0.07), (0.025, BL_Y1 - BL_Y0 - 0.08, 0.12),
         bevel=0.004)
for s in (1, -1):
    for x in (s * 0.30, s * 0.85):   # Knotenbleche Platte/Boden auf der Rueckseite
        rbox("rearBlade", f"gusset{x}", "red", (x, BL_Y0 + 0.10, -0.10), (0.02, 0.17, 0.17), rot=(45, 0, 0),
             bevel=0.003)
    # Hubrahmen: Innenrohr gleitet im festen Fuehrungsrohr (body), Konsole zur Platte
    rbox("rearBlade", f"liftInner{s}", "galv", (s * BLADE_GUIDE_X, -0.425, GZ), (0.07, 0.55, 0.07), bevel=0.006)
    rbox("rearBlade", f"liftBracket{s}", "red", (s * BLADE_GUIDE_X, -0.45, GZ / 2), (0.06, 0.24, GZ + 0.04),
         bevel=0.006)

# Feste Fuehrungsrohre am Heck (Karosserie), unten offen; Halter an den Plattformkasten
for s in (1, -1):
    rbox("body", f"bladeGuide{s}", "red", (s * BLADE_GUIDE_X, 0.51, BLADE_GUIDE_Z), (0.10, 0.58, 0.10), bevel=0.01)
    rbox("body", f"bladeGuideMount{s}", "red", (s * BLADE_GUIDE_X, 0.74, (BLADE_GUIDE_Z - 1.925) / 2),
         (0.10, 0.10, abs(BLADE_GUIDE_Z + 1.925) + 0.02), bevel=0.008)
    rbox("body", f"bladeGuideCap{s}", "black", (s * BLADE_GUIDE_X, 0.805, BLADE_GUIDE_Z), (0.11, 0.01, 0.11))

# ================================================================== SEILWINDE (Doppeltrommel im Kasten ueber dem
# Rueckeschild, hebt sich mit). Bauform nach Referenzbild Nutzer ("Werner-Forstumbau mit Doppeltrommelwinde") und
# ueblichen Dreipunkt-Forstwinden; Masse GESCHAETZT. Schild-Koordinaten: Platte bei z = 0, Kasten nach vorn (+z).
WH_Y0, WH_Y1, WH_D, WH_X = -0.12, 0.40, 0.27, 0.86
DRUM_Y, DRUM_Z = 0.13, 0.135
rbox("rearBlade", "winchBack", "red", (0, (WH_Y0 + WH_Y1) / 2, 0), (2 * WH_X, WH_Y1 - WH_Y0, 0.035), bevel=0.004)
for s in (1, -1):
    rbox("rearBlade", f"winchSide{s}", "red", (s * WH_X, (WH_Y0 + WH_Y1) / 2, WH_D / 2), (0.025, WH_Y1 - WH_Y0, WH_D),
         bevel=0.005)
rbox("rearBlade", "winchBase", "red", (0, WH_Y0 + 0.02, WH_D / 2), (2 * WH_X, 0.04, WH_D), bevel=0.004)
rbox("rearBlade", "winchCenter", "red", (0, (WH_Y0 + WH_Y1) / 2, WH_D / 2), (0.025, WH_Y1 - WH_Y0, WH_D), bevel=0.004)
rbox("rearBlade", "winchTopRail", "red", (0, WH_Y1 - 0.03, WH_D - 0.03), (2 * WH_X, 0.06, 0.06), bevel=0.006)
for s in (1, -1):
    x0, x1 = s * 0.06, s * (WH_X - 0.05)
    gcyl("rearBlade", f"drumCore{s}", "black", (x0, DRUM_Y, DRUM_Z), (x1, DRUM_Y, DRUM_Z), 0.06, 20)
    gcyl("rearBlade", f"drumRope{s}", "galv", (x0 + s * 0.02, DRUM_Y, DRUM_Z), (x1 - s * 0.02, DRUM_Y, DRUM_Z), 0.095, 24)
    for k, x in enumerate((x0, x1)):
        gcyl("rearBlade", f"drumFlange{s}{k}", "red", (x - 0.008, DRUM_Y, DRUM_Z), (x + 0.008, DRUM_Y, DRUM_Z), 0.12, 24)
    for r in range(5):   # Seilwindungen andeuten (Ringe)
        xr = x0 + (x1 - x0) * (r + 0.5) / 5
        gcyl("rearBlade", f"ropeTurn{s}{r}", "black", (xr - 0.004, DRUM_Y, DRUM_Z), (xr + 0.004, DRUM_Y, DRUM_Z), 0.097,
             24)
    # Hydraulikmotor + Bremse aussen am Seitenschild
    gcyl("rearBlade", f"winchMotor{s}", "black", (s * WH_X, DRUM_Y, DRUM_Z), (s * (WH_X + 0.11), DRUM_Y, DRUM_Z), 0.07, 18,
         bevel=0.006)
    gcyl("rearBlade", f"winchBrake{s}", "galv", (s * (WH_X + 0.11), DRUM_Y, DRUM_Z), (s * (WH_X + 0.14), DRUM_Y, DRUM_Z),
         0.05, 16)
    for dy in (-0.035, 0.035):
        gcyl("rearBlade", f"motorPort{s}{dy}", "galv", (s * (WH_X + 0.06), DRUM_Y + dy, DRUM_Z + 0.06),
             (s * (WH_X + 0.06), DRUM_Y + dy, DRUM_Z + 0.10), 0.012, 8)
    # Seileinlaufrolle oben am Kasten (Gabel + Rolle), Seil ueber die Rolle nach hinten zum Haken
    PX = s * 0.45
    for fx in (PX - 0.06, PX + 0.06):
        rbox("rearBlade", f"pulleyFork{s}{fx}", "red", (fx, WH_Y1 + 0.06, 0.02), (0.02, 0.18, 0.16), bevel=0.005)
    gcyl("rearBlade", f"pulley{s}", "black", (PX - 0.04, WH_Y1 + 0.10, 0.02), (PX + 0.04, WH_Y1 + 0.10, 0.02), 0.085, 24)
    gcyl("rearBlade", f"pulleyAxle{s}", "galv", (PX - 0.075, WH_Y1 + 0.10, 0.02), (PX + 0.075, WH_Y1 + 0.10, 0.02),
         0.02, 10)
    tube("rearBlade", f"rope{s}", "black", [(PX, DRUM_Y + 0.09, DRUM_Z), (PX, WH_Y1 + 0.18, 0.04),
                                            (PX, WH_Y1 + 0.12, -0.08), (PX, WH_Y1 - 0.30, -0.10)], 0.008, 0.06)
    # Seilgleiter und Choker-Haken am Seilende
    gcyl("rearBlade", f"ropeSlider{s}", "galv", (PX, WH_Y1 - 0.30, -0.10), (PX, WH_Y1 - 0.40, -0.10), 0.022, 12)
    tube("rearBlade", f"chokerHook{s}", "galv", [(PX, WH_Y1 - 0.40, -0.10), (PX, WH_Y1 - 0.50, -0.10),
                                                 (PX, WH_Y1 - 0.52, -0.16), (PX, WH_Y1 - 0.46, -0.20)], 0.014, 0.03)
# Getriebe in der Mitte, Schutzgitter oben (Rahmen + Staebe), Steuerkasten mit Funkantenne
rbox("rearBlade", "winchGearbox", "black", (0, DRUM_Y, DRUM_Z), (0.10, 0.24, 0.22), bevel=0.012)
rbox("rearBlade", "guardFrameF", "red", (0, WH_Y1 + 0.01, WH_D - 0.01), (2 * WH_X, 0.03, 0.03))
rbox("rearBlade", "guardFrameB", "red", (0, WH_Y1 + 0.01, 0.03), (2 * WH_X, 0.03, 0.03))
for i in range(15):
    x = -WH_X + 0.06 + i * (2 * WH_X - 0.12) / 14
    if min(abs(x - 0.45), abs(x + 0.45)) < 0.10:
        continue
    rbox("rearBlade", f"guardBar{i}", "black", (x, WH_Y1 + 0.015, WH_D / 2 + 0.01), (0.012, 0.012, WH_D - 0.04))
rbox("rearBlade", "controlBox", "black", (-(WH_X + 0.06), WH_Y1 - 0.08, 0.20), (0.10, 0.18, 0.12), bevel=0.01)
gcyl("rearBlade", "controlAntenna", "black", (-(WH_X + 0.06), WH_Y1 + 0.01, 0.22), (-(WH_X + 0.06), WH_Y1 + 0.20, 0.22),
     0.006, 6)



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
        nw = mw.to_3x3().inverted().transposed()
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
