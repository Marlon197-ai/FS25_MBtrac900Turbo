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
CAB_FLOOR, CAB_BELT, CAB_ROOF = 1.20, 1.90, 2.89    # Boden, Bruestung, Dachrahmen-Mitte
CAGE_X, CAGE_ZF, CAGE_ZR, CAGE_TOP = 0.95, 0.80, -0.80, 3.12
DECK_Y = 1.50                                        # Oberkante Heckplattform (ueber den Hinterraedern, Fotos)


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


def plate(part, name, matname, outline_yz, x0, x1, bevel=0.0):
    """Ebenes Blech: Umriss in der YZ-Ebene, in X von x0 bis x1 aufgedickt."""
    bm = bmesh.new()
    a = [bm.verts.new(g2b((x0, y, z))) for y, z in outline_yz]
    b = [bm.verts.new(g2b((x1, y, z))) for y, z in outline_yz]
    n = len(a)
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(part, name, bm, [matname])
    ob.data.set_sharp_from_angle(angle=math.radians(30))
    if bevel > 0:
        add_bevel(ob, bevel, 2)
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
HOOD_X, HOOD_Y0, HOOD_Y1, HOOD_Z0, HOOD_Z1 = 0.45, 1.00, 1.85, CAB_ZF, 1.92   # Oberkante = Scheibenunterkante (Fotos)   # Laenge 4,15 m (Wikibooks)
rbox("body", "hood", "yellow", (0, (HOOD_Y0 + HOOD_Y1) / 2, (HOOD_Z0 + HOOD_Z1) / 2),
     (2 * HOOD_X, HOOD_Y1 - HOOD_Y0, HOOD_Z1 - HOOD_Z0), bevel=0.06, segments=4)
for s_ in (1, -1):        # Fugen der Haubenklappe (duenne Linien oben)
    rbox("body", f"hoodSeam{s_}", "black", (s_ * (HOOD_X - 0.09), HOOD_Y1 + 0.001, 1.38), (0.008, 0.006, 1.12))
rbox("body", "hoodSeamFront", "black", (0, HOOD_Y1 + 0.001, 1.94), (2 * HOOD_X - 0.18, 0.006, 0.008))
for s in (1, -1):                                   # Lueftungsschlitze seitlich
    for i in range(5):
        if i < 3:
            rbox("body", f"louver{s}{i}", "black", (s * (HOOD_X + 0.002), 1.60, 1.66 + i * 0.06), (0.012, 0.26, 0.03),
                 bevel=0.004, segments=1)
# Frontmaske olivgruen mit dichtem Gitter und Mercedes-Stern (Nutzerfoto 2, 2026-12-01)
STAR_Y, STAR_Z = HOOD_Y1 - 0.20, HOOD_Z1 + 0.05
rbox("body", "grilleFrame", "olive", (0, (0.72 + HOOD_Y1) / 2, HOOD_Z1 + 0.02), (0.92, HOOD_Y1 - 0.72, 0.05), bevel=0.015)
for r_ in range(15):                      # Lochblech: Lochreihen (Foto 2), Bereich um den Stern frei
    for c_ in range(13):
        hx, hy = -0.36 + c_ * 0.06, 0.80 + r_ * 0.06
        if abs(hx) < 0.10 and abs(hy - STAR_Y) < 0.10:
            continue
        rbox("body", f"grilleHole{r_}_{c_}", "black", (hx, hy, HOOD_Z1 + 0.049), (0.026, 0.026, 0.004))
gcyl("body", "starRing", "galv", (0, STAR_Y, STAR_Z - 0.01), (0, STAR_Y, STAR_Z + 0.01), 0.075, 28)
gcyl("body", "starRingIn", "oliveDark", (0, STAR_Y, STAR_Z + 0.009), (0, STAR_Y, STAR_Z + 0.012), 0.062, 28)
for k in range(3):
    a_ = math.radians(90 + 120 * k)
    rbox("body", f"starSpoke{k}", "galv", (0.031 * math.cos(a_), STAR_Y + 0.031 * math.sin(a_), STAR_Z + 0.014),
         (0.062, 0.012, 0.006), rot=(0, 0, math.degrees(a_)))
# Frontgewicht / Stossfaenger
rbox("body", "bumper", "black", (0, 0.62, HOOD_Z1 + 0.03), (0.80, 0.20, 0.16), bevel=0.02)   # flach, unter der Maske
# Rahmen und Antriebsblock (unter Haube und Kabine)
rbox("body", "frame", "black", (0, 0.95, 0.30), (0.62, 0.26, 3.70), bevel=0.02)
rbox("body", "engineBlock", "black", (0, 0.82, 0.20), (0.50, 0.30, 1.60), bevel=0.04)

# Kabine: Wand mit runden Ecken, Regenleiste, Eckpfosten, Dach
CAB_R = 0.07
shell("body", "cabLower", "yellow", round_rect(CAB_X, CAB_ZF, CAB_ZR, CAB_R), CAB_FLOOR - 0.06, CAB_BELT, 0.03)
for s in (1, -1):
    for z in (CAB_ZF - 0.05, CAB_ZR + 0.05):
        rbox("body", f"pillar{s}{z}", "yellow", (s * 0.80, (CAB_ROOF + CAB_BELT) / 2, z), (0.10, CAB_ROOF - CAB_BELT, 0.10),
             bevel=0.035)
rbox("body", "roofShell", "yellow", (0, CAB_ROOF + 0.07, 0), (1.78, 0.10, 1.52), bevel=0.045, segments=4)
rbox("body", "roofFrame", "yellow", (0, CAB_ROOF, 0), (1.72, 0.06, 1.46), bevel=0.02)
# Dachluke zum Aufklappen (Nutzerwunsch 2026-12-01): ueber dem Fahrersitz, passend zum Innenrahmen in build_mbtrac.py
# (Welt-z -0.10, 0,70 x 0,62). Gummirahmen fest am Dach; Deckel = eigener Knoten "roofHatch", Ursprung im Scharnier
# vorn (Welt y RH_Y + 0.03, z RH_Z + 0.32), klappt hinten hoch. MIT build_mbtrac.py ABGLEICHEN.
RH_Y, RH_Z = CAB_ROOF + 0.12, -0.10
HY, HZ = RH_Y + 0.03, RH_Z + 0.32           # Scharnierachse (Welt)
rbox("roofHatchBase", "hatchSeal", "rubber", (0, RH_Y + 0.008, RH_Z), (0.74, 0.016, 0.66), bevel=0.006)
for x in (-0.22, 0.22):
    rbox("roofHatchBase", f"hatchHingeBase{x}", "black", (x, RH_Y + 0.015, HZ + 0.03), (0.10, 0.03, 0.06), bevel=0.004)
rbox("roofHatch", "hatchLid", "yellow", (0, 0.0, RH_Z - HZ), (0.70, 0.03, 0.62), bevel=0.012)
rbox("roofHatch", "hatchDome", "yellow", (0, 0.02, RH_Z - HZ), (0.58, 0.02, 0.50), bevel=0.008)
for x in (-0.22, 0.22):
    gcyl("roofHatch", f"hatchHinge{x}", "black", (x - 0.05, 0, 0), (x + 0.05, 0, 0), 0.014, 10)
tube("roofHatch", "hatchHandle", "black", [(-0.08, 0.015, RH_Z - HZ - 0.28), (-0.06, 0.05, RH_Z - HZ - 0.28),
                                           (0.06, 0.05, RH_Z - HZ - 0.28), (0.08, 0.015, RH_Z - HZ - 0.28)], 0.008, 0.02)
rbox("body", "sunVisor", "yellow", (0, CAB_ROOF + 0.02, CAB_ZF + 0.10), (1.70, 0.03, 0.16), rot=(8, 0, 0), bevel=0.01)
# Seitenfenster geteilt (Nutzerfotos 2026-12-01): schmale vordere Scheibe, Mittelpfosten, Tuerscheibe,
# hinter der Tuer geschlossenes Blech. Lage MIT build_mbtrac.py (Glas, Tuerfugen) ABGLEICHEN.
WIN_F = (0.36, 0.60)      # vordere Scheibe (Welt-z)
WIN_D = (-0.42, 0.18)     # Tuerscheibe
DOOR_F, DOOR_R = 0.33, -0.50
for s in (1, -1):
    xo = s * (CAB_X - 0.005)
    rbox("body", f"midPillar{s}", "yellow", (xo, (CAB_ROOF + CAB_BELT) / 2, (WIN_F[0] + WIN_D[1]) / 2),
         (0.06, CAB_ROOF - CAB_BELT, WIN_F[0] - WIN_D[1]), bevel=0.01)
    rbox("body", f"rearPanel{s}", "yellow", (xo, (CAB_ROOF + CAB_BELT) / 2, (CAB_ZR + 0.08 + WIN_D[0]) / 2),
         (0.06, CAB_ROOF - CAB_BELT, WIN_D[0] - CAB_ZR - 0.08), bevel=0.01)
    rbox("body", f"winHeader{s}", "yellow", (xo, CAB_ROOF - 0.06, 0.11), (0.06, 0.10, 1.12), bevel=0.01)
    for z0, z1 in (WIN_F, WIN_D):                 # schwarze Gummirahmen mit runden Ecken (Fotos)
        y0, y1 = CAB_BELT + 0.02, CAB_ROOF - 0.12
        xs = s * (CAB_X + 0.028)
        tube("body", f"winSeal{s}{z0}", "rubber", [(xs, y0, (z0 + z1) / 2), (xs, y0, z1), (xs, y1, z1), (xs, y1, z0),
                                                   (xs, y0, z0), (xs, y0, (z0 + z1) / 2 + 0.001)], 0.014, 0.06)

# Einstieg (Nutzerfotos 2026-12-01): Kasten unter der Tuer mit zwei eingelassenen Trittmulden, Gitterrost unten
# und Buegelstufe darunter (4 Stufen, ~0,21 m Abstand). Links schwarz, rechts verzinkt. Masse GESCHAETZT.
BOX_Z0, BOX_Z1, BOX_Y0, BOX_Y1 = -0.55, 0.35, 0.60, CAB_FLOOR - 0.075
POCK_Z0, POCK_Z1 = -0.28, 0.16
POCKETS = ((0.78, 0.92), (0.99, 1.11))     # (Trittflaeche, Oberkante Mulde)
for s in (1, -1):
    mat_ = "black" if s > 0 else "galv"
    zc = (BOX_Z0 + BOX_Z1) / 2
    rbox("body", f"sideBox{s}", mat_, (s * 0.71, (BOX_Y0 + BOX_Y1) / 2, zc), (0.18, BOX_Y1 - BOX_Y0, BOX_Z1 - BOX_Z0),
         bevel=0.02)
    xf = s * 0.825
    # Schraegstrebe vom vorderen Kaefigfuss zum Kasten (Foto 1, graues Flachprofil)
    p0, p1 = (s * 0.93, 1.28, CAGE_ZF - 0.02), (s * 0.80, BOX_Y0 + 0.12, BOX_Z1 + 0.04)
    d = (p1[1] - p0[1], p1[2] - p0[2])
    rbox("body", f"cageStrut{s}", "galv", tuple((a_ + b_) / 2 for a_, b_ in zip(p0, p1)),
         (0.03, math.hypot(*d) + 0.04, 0.08), rot=(math.degrees(math.atan2(d[1], d[0])), 0, 0), bevel=0.006)
    if s < 0:     # rechts (Foto 3): glatter verzinkter Kasten mit Deckelfeld, olivgruene Leiste oben, keine Stufen
        rbox("body", "boxFaceR", mat_, (xf, (BOX_Y0 + BOX_Y1) / 2 - 0.002, zc), (0.05, BOX_Y1 - BOX_Y0 - 0.01, BOX_Z1 - BOX_Z0),
             bevel=0.008)
        rbox("body", "boxLidR", mat_, (s * 0.853, (BOX_Y0 + BOX_Y1) / 2 + 0.03, zc + 0.05), (0.012, 0.32, 0.56), bevel=0.006)
        rbox("body", "boxStripR", "olive", (s * 0.853, BOX_Y1 - 0.03, zc), (0.012, 0.04, BOX_Z1 - BOX_Z0 - 0.04))
        continue
    for z0, z1 in ((BOX_Z0, POCK_Z0), (POCK_Z1, BOX_Z1)):            # Stirnwand links/rechts der Mulden
        rbox("body", f"boxFace{s}{z0}", mat_, (xf, (BOX_Y0 + BOX_Y1) / 2 - 0.002, (z0 + z1) / 2), (0.05, BOX_Y1 - BOX_Y0 - 0.01, z1 - z0),
             bevel=0.008)
    ys = [BOX_Y0] + [v for p_ in POCKETS for v in p_] + [BOX_Y1 - 0.007]
    for k in range(0, len(ys), 2):                                   # Stege zwischen den Mulden
        rbox("body", f"boxWeb{s}{k}", mat_, (xf, (ys[k] + ys[k + 1]) / 2, (POCK_Z0 + POCK_Z1) / 2),
             (0.05, ys[k + 1] - ys[k], POCK_Z1 - POCK_Z0), bevel=0.006)
    for i, (yt, _) in enumerate(POCKETS):                            # Trittbleche in den Mulden (Riffelblech)
        rbox("body", f"stepTread{s}{i}", "galv", (s * 0.83, yt + 0.01, (POCK_Z0 + POCK_Z1) / 2),
             (0.10, 0.02, POCK_Z1 - POCK_Z0), bevel=0.003)
    # Gitterrost unter dem Kasten (Stufe 2) und Buegelstufe (Stufe 1)
    rbox("body", f"gratingFrame{s}", "galv", (s * 0.80, BOX_Y0 - 0.02, (POCK_Z0 + POCK_Z1) / 2), (0.16, 0.03, 0.50),
         bevel=0.004)
    for k in range(6):
        rbox("body", f"gratingBar{s}{k}", "black", (s * 0.80, BOX_Y0 - 0.004, POCK_Z0 + 0.04 + k * 0.073),
             (0.14, 0.006, 0.012))
    STIR_Y = 0.39
    for z in (POCK_Z0 + 0.02, POCK_Z1 - 0.02):
        rbox("body", f"stirrupHang{s}{z}", "galv", (s * 0.83, (STIR_Y + BOX_Y0) / 2, z), (0.03, BOX_Y0 - STIR_Y, 0.03))
    rbox("body", f"stirrupTread{s}", "galv", (s * 0.83, STIR_Y, (POCK_Z0 + POCK_Z1) / 2), (0.14, 0.025, POCK_Z1 - POCK_Z0),
         bevel=0.004)
# Heckplattform (Fotos): verzinktes Blech ueber den Hinterraedern, so breit wie der Traktor, olivgruene
# Kotfluegelschuerzen. Vorn in der Mitte ausgespart fuer die Seilwinde.
DK_ZF, DK_ZR, DK_X = -0.72, -2.00, 1.02
rbox("body", "deckCenter", "galv", (0, DECK_Y - 0.04, (-1.24 + DK_ZR) / 2), (0.90, 0.08, abs(DK_ZR + 1.24)), bevel=0.01)
for s in (1, -1):
    rbox("body", f"deckSide{s}", "galv", (s * (0.45 + DK_X) / 2, DECK_Y - 0.04, (DK_ZF + DK_ZR) / 2),
         (DK_X - 0.45, 0.08, DK_ZF - DK_ZR), bevel=0.01)
    sk = [(DECK_Y - 0.08, DK_ZF), (DECK_Y - 0.08, DK_ZR)]
    for k in range(25):                      # Unterkante von hinten nach vorn, mit Abstand zum Reifen
        z = DK_ZR + (DK_ZF - DK_ZR) * k / 24
        dz = z - AXLE_R
        yb = WHEEL_R + math.sqrt(0.80 ** 2 - dz ** 2) if abs(dz) < 0.80 else 0.0
        sk.append((min(DECK_Y - 0.10, max(DECK_Y - 0.30, yb)), z))
    plate("body", f"fenderSkirt{s}", "olive", sk, s * (DK_X - 0.03), s * DK_X, bevel=0.003)
    plate("body", f"fenderInner{s}", "olive", [(DECK_Y - 0.08, DK_ZF), (DECK_Y - 0.08, DK_ZR), (DECK_Y - 0.20, DK_ZR),
                                               (DECK_Y - 0.20, DK_ZF)], s * 0.58, s * 0.60)
    rbox("body", f"rearPost{s}", "galv", (s * 0.55, (0.78 + DECK_Y - 0.08) / 2, -1.96), (0.10, DECK_Y - 0.08 - 0.78, 0.10),
         bevel=0.008)
rbox("body", "deckFrontBeam", "olive", (0, DECK_Y - 0.14, DK_ZF - 0.02), (2 * DK_X, 0.12, 0.06), bevel=0.006)
rbox("body", "deckBox", "galv", (0, (0.95 + DECK_Y - 0.08) / 2, (-1.28 + DK_ZR + 0.06) / 2),
     (0.70, DECK_Y - 0.08 - 0.95, abs(DK_ZR + 0.06 + 1.28)), bevel=0.02)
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
tube("body", "cageFront", "galv", [(CAGE_X, CAGE_FOOT_F, CAGE_ZF), (CAGE_X, CAGE_TOP, CAGE_ZF),
                                  (-CAGE_X, CAGE_TOP, CAGE_ZF), (-CAGE_X, CAGE_FOOT_F, CAGE_ZF)], CR, 0.18)
CAGE_FOOT_R = DECK_Y     # hinten auf der Plattform
tube("body", "cageRear", "galv", [(CAGE_X, CAGE_FOOT_R, CAGE_ZR), (CAGE_X, CAGE_TOP, CAGE_ZR),
                                 (-CAGE_X, CAGE_TOP, CAGE_ZR), (-CAGE_X, CAGE_FOOT_R, CAGE_ZR)], CR, 0.18)
for s in (1, -1):
    tube("body", f"cageSide{s}", "galv", [(s * CAGE_X, CAGE_TOP, CAGE_ZF - 0.02), (s * CAGE_X, CAGE_TOP, CAGE_ZR + 0.02)], CR)
    # Fussplatten + Konsole vorne zur Kabine
    rbox("body", f"cageFootF{s}", "galv", (s * CAGE_X, CAGE_FOOT_F - 0.02, CAGE_ZF), (0.14, 0.04, 0.14), bevel=0.008)
    rbox("body", f"cageArmF{s}", "galv", (s * (CAGE_X + CAB_X) / 2, CAGE_FOOT_F + 0.03, (CAGE_ZF + CAB_ZF) / 2 + 0.02),
         (CAGE_X - CAB_X + 0.06, 0.06, 0.14), bevel=0.01)
    rbox("body", f"cageFootR{s}", "galv", (s * CAGE_X, CAGE_FOOT_R - 0.02, CAGE_ZR), (0.14, 0.04, 0.14), bevel=0.008)
    # Streben Kaefig -> Kabinendach (Halter)
    gcyl("body", f"cageStay{s}", "galv", (s * CAGE_X, CAGE_TOP - 0.02, 0.0), (s * 0.86, CAB_ROOF + 0.05, 0.0), 0.02, 10)

# ================================================================== AUSPUFF, LUFTFILTER, SPIEGEL, LEUCHTEN
# Auspuff und Luftfilter mittig auf der Motorhaube. Nach Nutzerfotos (2026-12-01): Auspuff = gerades,
# senkrechtes Rohr direkt vor der Kabine, ueber Dachhoehe, oben Bogen mit Muendung nach VORN; kurzer
# Luftansaugstutzen weiter vorn auf der Haube. Alle Teile sitzen aufeinander (nichts schwebt).
EX_X, EX_Z, AF_Z = 0.28, 1.15, 1.55
EX_TOP = 3.01
gcyl("body", "exhaustFlange", "black", (EX_X, HOOD_Y1 - 0.01, EX_Z), (EX_X, HOOD_Y1 + 0.03, EX_Z), 0.09, 20, bevel=0.005)
gcyl("body", "exhaustPipe", "galv", (EX_X, HOOD_Y1, EX_Z), (EX_X, EX_TOP - 0.10, EX_Z), 0.055, 18)
gcyl("body", "exhaustShield", "black", (EX_X, 2.00, EX_Z), (EX_X, 2.50, EX_Z), 0.070, 20, bevel=0.004)   # Hitzeschutz
for y in (2.06, 2.22, 2.38):          # Lochreihe im Hitzeschutz, liegt auf der Oberflaeche
    rbox("body", f"shieldSlot{y}", "galv", (EX_X, y, EX_Z + 0.069), (0.05, 0.03, 0.006))
for y in (2.02, 2.48):                # Schellen am Hitzeschutz
    gcyl("body", f"shieldClamp{y}", "galv", (EX_X, y - 0.012, EX_Z), (EX_X, y + 0.012, EX_Z), 0.075, 20)
tube("body", "exhaustTip", "galv", [(EX_X, EX_TOP - 0.12, EX_Z), (EX_X, EX_TOP, EX_Z), (EX_X, EX_TOP, EX_Z + 0.16)], 0.055, 0.09,
     caps=False)
gcyl("body", "airFlange", "black", (0, HOOD_Y1 - 0.01, AF_Z), (0, HOOD_Y1 + 0.03, AF_Z), 0.085, 20, bevel=0.005)
gcyl("body", "airIntake", "black", (0, HOOD_Y1, AF_Z), (0, 2.12, AF_Z), 0.055, 18)
gcyl("body", "airHoseClamp", "galv", (0, 1.96, AF_Z), (0, 1.99, AF_Z), 0.06, 18)
gcyl("body", "preCleaner", "black", (0, 2.12, AF_Z), (0, 2.28, AF_Z), 0.095, 24, bevel=0.01)
gcyl("body", "preCleanerBowl", "galv", (0, 2.28, AF_Z), (0, 2.34, AF_Z), 0.07, 24, bevel=0.006)

# Griffe: Tuergriffe (Hebel auf Grundplatte), Haltegriffe neben den Tueren, Griffe an Haube und Kuehler
DOOR_Z, DOOR_Y = -0.38, 1.80           # Griff hinten an der Tuer unter der Scheibe (Fotos), MIT build_mbtrac.py
for s in (1, -1):
    rbox("body", f"doorHandlePlate{s}", "black", (s * (CAB_X + 0.012), DOOR_Y, DOOR_Z), (0.012, 0.07, 0.16), bevel=0.004)
    tube("body", f"doorHandle{s}", "galv", [(s * (CAB_X + 0.015), DOOR_Y, DOOR_Z + 0.06),
                                            (s * (CAB_X + 0.05), DOOR_Y, DOOR_Z + 0.04),
                                            (s * (CAB_X + 0.05), DOOR_Y, DOOR_Z - 0.09)], 0.011, 0.025)
    gcyl("body", f"doorLock{s}", "galv", (s * (CAB_X + 0.01), DOOR_Y - 0.06, DOOR_Z + 0.05),
         (s * (CAB_X + 0.025), DOOR_Y - 0.06, DOOR_Z + 0.05), 0.016, 12)
    for z in (CAB_ZR + 0.10,):   # senkrechter Haltegriff an der hinteren Kabinenecke (Foto: vorn keiner)
        tube("body", f"grabHandle{s}{z}", "black", [(s * (CAB_X + 0.01), 1.30, z), (s * (CAB_X + 0.07), 1.33, z),
                                                    (s * (CAB_X + 0.07), 1.82, z), (s * (CAB_X + 0.01), 1.85, z)],
             0.016, 0.04)
    # Haubengriff seitlich vorne (zum Oeffnen der Haube)
    tube("body", f"hoodHandle{s}", "black", [(s * (HOOD_X + 0.005), 1.70, 1.82 - 0.08), (s * (HOOD_X + 0.05), 1.70, 1.80 - 0.08),
                                             (s * (HOOD_X + 0.05), 1.70, 1.62 - 0.08), (s * (HOOD_X + 0.005), 1.70, 1.60 - 0.08)],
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
    # Rueckleuchten an der Plattform hinten
    # Rueckleuchten hoch an den hinteren Kaefigpfosten (Heck ist durch die Seilwinde verdeckt)
    RL = (s * CAGE_X, 1.80, CAGE_ZR - CR - 0.035)
    rbox("body", f"rearLampHousing{s}", "black", RL, (0.12, 0.24, 0.05), bevel=0.01)
    rbox("body", f"rearLampRed{s}", "lightRed", (RL[0], RL[1] - 0.05, RL[2] - 0.026), (0.09, 0.10, 0.006))
    rbox("body", f"rearLampOrange{s}", "lightOrange", (RL[0], RL[1] + 0.07, RL[2] - 0.026), (0.09, 0.07, 0.006))
    rbox("body", f"rearLampClamp{s}", "galv", (RL[0], RL[1], CAGE_ZR), (0.11, 0.03, 0.11))
# Arbeitsscheinwerfer: je zwei runde Lampen oben an den Dachecken vorn und hinten (Nutzerfoto 2),
# Buegel auf dem Dachrahmen. MIT build_mbtrac.py (workLightFront/Back) ABGLEICHEN.
WL_X, WL_Y = 0.66, CAB_ROOF + 0.20
for zf, d in ((CAB_ZF - 0.02, 1), (CAB_ZR + 0.02, -1)):
    for s in (1, -1):
        p0 = (s * WL_X, WL_Y, zf)
        gcyl("body", f"workLamp{s}{d}", "black", (p0[0], p0[1], zf - d * 0.07), (p0[0], p0[1], zf + d * 0.04), 0.075, 20,
             bevel=0.008)
        gcyl("body", f"workLampLens{s}{d}", "galv", (p0[0], p0[1], zf + d * 0.04), (p0[0], p0[1], zf + d * 0.047), 0.064, 20)
        rbox("body", f"workLampBracket{s}{d}", "black", (p0[0], (WL_Y + CAB_ROOF + 0.12) / 2 - 0.04, zf - d * 0.02),
             (0.025, WL_Y - CAB_ROOF - 0.10, 0.05))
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
        gcyl("body", f"doorHinge{s}{y}", "black", (s * (CAB_X + 0.018), y - 0.05, DOOR_F - 0.03),
             (s * (CAB_X + 0.018), y + 0.05, DOOR_F - 0.03), 0.016, 10)
    # Abschlepphaken vorn am Stossfaenger
    tube("body", f"towHook{s}", "black", [(s * 0.30, 0.66, HOOD_Z1 + 0.10), (s * 0.30, 0.66, HOOD_Z1 + 0.18),
                                          (s * 0.30, 0.56, HOOD_Z1 + 0.20), (s * 0.30, 0.50, HOOD_Z1 + 0.15)], 0.022, 0.04)
    # Haubenverschluss (Spannverschluss) vorn seitlich
    rbox("body", f"hoodLatch{s}", "galv", (s * (HOOD_X + 0.008), HOOD_Y1 - 0.10, HOOD_Z1 - 0.10), (0.012, 0.08, 0.03),
         bevel=0.003)
# Tankdeckel aussen am linken Kasten (oben liegt der Kabinenboden auf), Verschluesse am rechten Kasten
gcyl("body", "fuelNeck", "black", (0.85, 1.00, -0.42), (0.89, 1.00, -0.42), 0.04, 16)
gcyl("body", "fuelCap", "black", (0.89, 1.00, -0.42), (0.915, 1.00, -0.42), 0.055, 16, bevel=0.004)
for z in (-0.18, 0.28):
    rbox("body", f"boxLatch{z}", "black", (-0.862, 1.04, z), (0.012, 0.05, 0.04), bevel=0.003)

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

for s in (1, -1):        # verzinkte Stahlleitungen seitlich am Hauptarm (Nutzerfotos 2026-12-01)
    for k, yy in enumerate((0.03, -0.03)):
        tube("craneArm1", f"pipe1{s}{k}", "galv", [(s * 0.14, yy, -0.30), (s * (0.125 + 0.015 * k), yy, -2.05)], 0.011, 0.1)
    for z in (-0.6, -1.2, -1.8):
        rbox("craneArm1", f"pipeClamp1{s}{z}", "black", (s * 0.135, 0, z), (0.03, 0.10, 0.03))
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
for s in (1, -1):        # Stahlleitungen am Knickarm
    for k, yy in enumerate((0.025, -0.025)):
        tube("craneArm2", f"pipe2{s}{k}", "galv", [(s * 0.115, yy, -0.25), (s * 0.115, yy, -1.38)], 0.010, 0.1)
    for z in (-0.5, -1.0):
        rbox("craneArm2", f"pipeClamp2{s}{z}", "black", (s * 0.11, 0, z), (0.03, 0.09, 0.03))
# Rotator: Gelenkstueck, Drehmotor, Greiferkopf (Zinken hangen bei y = +-0.06, z = -0.46)
rbox("craneRotator", "link", "red", (0, 0, -0.07), (0.10, 0.12, 0.16), bevel=0.012)
gcyl("craneRotator", "linkPin", "galv", (-0.08, 0, 0), (0.08, 0, 0), 0.03, 12)
gcyl("craneRotator", "rotatorBody", "black", (0, 0, -0.14), (0, 0, -0.30), 0.10, 20, bevel=0.008)
gcyl("craneRotator", "rotatorRing", "galv", (0, 0, -0.30), (0, 0, -0.32), 0.115, 20)
# Rueckezange nach Nutzerfoto (MB-trac 900 turbo Forst mit rotem Kran, 2026-12-01): Rahmen unter dem Rotator,
# Querbalken mit Zahnleiste unten, zwei grosse gebogene Zangenarme an den Balkenenden, Schliesszylinder
# oben auf dem Balken, gelbe Spiral-Schlauchschutze. Masse aus dem Foto geschaetzt (Stamm ~0,45 m).
TONG_Y, TONG_Z = 0.38, -0.53      # Drehpunkte der Zangenarme (y = +-TONG_Y), MIT build_mbtrac.py ABGLEICHEN
for s in (1, -1):                  # Trapez-Rahmen (zwei Seitenbleche) vom Rotator zum Balken
    plate("craneRotator", f"frame{s}", "red", [(-0.12, -0.31), (0.12, -0.31), (0.34, -0.50), (-0.34, -0.50)],
          s * 0.085, s * 0.105, bevel=0.006)
rbox("craneRotator", "frameTop", "red", (0, 0, -0.33), (0.21, 0.26, 0.04), bevel=0.008)
rbox("craneRotator", "beam", "red", (0, 0, TONG_Z), (0.22, 2 * TONG_Y + 0.02, 0.09), bevel=0.012)
for s in (1, -1):                  # Zahnleiste (zwei gesaegte Bleche unter dem Balken)
    n_t, dy = 11, 0.68 / 11
    teeth = [(-0.34, -0.575), (0.34, -0.575)]            # Oberkante, dann Saegezahn von rechts nach links
    for k in range(n_t):
        y = 0.34 - k * dy
        teeth += [(y, -0.60), (y - dy / 2, -0.64)]
    teeth.append((-0.34, -0.60))
    plate("craneRotator", f"teeth{s}", "red", teeth, min(s * 0.06, s * 0.08), max(s * 0.06, s * 0.08))
    gcyl("craneRotator", f"pivotBoss{s}", "red", (-0.12, s * TONG_Y, TONG_Z), (0.12, s * TONG_Y, TONG_Z), 0.055, 18)
    for x in (-0.13, 0.13):
        gcyl("craneRotator", f"pivotNut{s}{x}", "galv", (x, s * TONG_Y, TONG_Z),
             (x + math.copysign(0.02, x), s * TONG_Y, TONG_Z), 0.03, 6)
# Schliesszylinder liegt oben auf dem Balken (Gehaeuse rot, Stange blank)
gcyl("craneRotator", "grappleCylBody", "red", (0, -0.30, -0.44), (0, 0.04, -0.44), 0.042, 16, bevel=0.004)
gcyl("craneRotator", "grappleCylRod", "galv", (0, 0.04, -0.44), (0, 0.27, -0.44), 0.02, 12)
for y in (-0.31, 0.28):
    gcyl("craneRotator", f"grappleCylEye{y}", "galv", (-0.05, y, -0.44), (0.05, y, -0.44), 0.03, 12)
    rbox("craneRotator", f"grappleCylLug{y}", "red", (0, y, -0.47), (0.12, 0.05, 0.06), bevel=0.005)
# Gelbe Schlauchschutz-Spiralen: grosse Schlaufe vom Knickarm-Ende ueber den Rotator zum Zylinder
for s in (1, -1):
    tube("craneRotator", f"hoseGuard{s}", "hoseYellow",
         [(s * 0.05, s * 0.05, 0.02), (s * 0.07, s * 0.26, -0.06), (s * 0.07, s * 0.34, -0.22),
          (s * 0.05, s * 0.22, -0.36), (s * 0.03, 0.0 if s > 0 else -0.26, -0.40)], 0.024, 0.08)


def tong(part, sign, x):
    """Breiter, stark gekruemmter Zangenarm: Hebelstueck ueber dem Drehpunkt, aussen herum nach unten
    und mit der Spitze unter die Balkenmitte (geschlossen bei Drehung 0)."""
    path = [(-0.03, 0.09), (0.0, 0.0), (0.06, -0.12), (0.08, -0.28), (0.05, -0.44), (-0.04, -0.57),
            (-0.17, -0.65), (-0.31, -0.67)]
    sweep(part, "tong", "red", [(sign * y, z) for y, z in path], x, 0.08, 0.13, taper=0.35, bevel=0.008)
    sweep(part, "tongRib", "red", [(sign * y, z) for y, z in path[1:-2]], x, 0.14, 0.035, bevel=0.004)
    gcyl(part, "tongBoss", "red", (x - 0.06, 0, 0), (x + 0.06, 0, 0), 0.05, 16)
    gcyl(part, "tongPin", "galv", (-0.15, 0, 0), (0.15, 0, 0), 0.026, 12)


tong("craneClawLeft", 1, 0.04)      # Arme in X versetzt, damit sie beim Schliessen aneinander vorbeigehen
tong("craneClawRight", -1, -0.04)


# Hydraulikzylinder (eigene Knoten fuer cylindered/movingParts). Gehaeuse: Ursprung = Anlenkauge, laeuft
# entlang +Z (Z zeigt im Spiel auf den Referenzpunkt). Kolbenstange: Ursprung = Stangenauge am Referenzpunkt,
# Stange laeuft nach -Z zurueck ins Gehaeuse. Laengen: MIT build_mbtrac.py (CYLINDERS) ABGLEICHEN.
def hyd_cylinder(name, body_len, rod_len, r_body, r_rod, color="red"):
    body, rod = name + "Body", name + "Rod"
    gcyl(body, "eye", color, (-0.045, 0, 0), (0.045, 0, 0), r_body * 0.75, 16)
    gcyl(body, "tube", color, (0, 0, 0.04), (0, 0, body_len - 0.03), r_body, 20, bevel=0.004)
    gcyl(body, "head", "black", (0, 0, body_len - 0.03), (0, 0, body_len), r_body * 0.85, 20)
    for s in (1, -1):    # Leitungsanschluesse
        gcyl(body, f"port{s}", "galv", (0, r_body * 0.6, 0.10 if s > 0 else body_len - 0.10),
             (0, r_body + 0.025, 0.10 if s > 0 else body_len - 0.10), 0.014, 8)
    gcyl(rod, "rod", "galv", (0, 0, -rod_len), (0, 0, -0.03), r_rod, 14)
    gcyl(rod, "rodEye", "galv", (-0.04, 0, 0), (0.04, 0, 0), r_rod * 1.2, 14)


hyd_cylinder("liftCyl", 0.72, 0.55, 0.065, 0.032)
hyd_cylinder("knuckleCyl", 1.18, 0.95, 0.060, 0.030)
hyd_cylinder("loaderCyl", 0.64, 0.56, 0.050, 0.025, "black")    # MIT build_mbtrac.py ABGLEICHEN
hyd_cylinder("tiltCyl", 1.05, 0.60, 0.045, 0.022, "black")

# Rueckeschild (Knoten rearBlade, Ursprung = Mitte der Platte auf Hoehe Drehpunkt-Knoten). Wird senkrecht
# gehoben (Translation), bleibt also in jeder Hoehe senkrecht -> zum Poltern. Kantig nach Fotos 1 und 3:
# senkrechte Platte mit Rahmen, flache Bodenplatte nach hinten, Schneide; Versteifungen zur Traktorseite. Grau verzinkt (Fotos 2026-12-01).
# MIT build_mbtrac.py ABGLEICHEN: BLADE_Z, BLADE_GUIDE_X, BLADE_GUIDE_Z.
BL_W, BL_Y0, BL_Y1, SHELF_D = 2.05, -0.90, -0.12, 0.40
BLADE_Z, BLADE_GUIDE_X, BLADE_GUIDE_Z = -2.25, 0.30, -2.06      # Welt-Z Platte, Fuehrungsrohre
GZ = BLADE_GUIDE_Z - BLADE_Z                                     # Fuehrung im Schild-Koordinatensystem
rbox("rearBlade", "plate", "galv", (0, (BL_Y0 + BL_Y1) / 2, 0), (BL_W, BL_Y1 - BL_Y0, 0.035), bevel=0.004)
rbox("rearBlade", "topTube", "galv", (0, BL_Y1 - 0.04, 0.06), (BL_W, 0.08, 0.10), bevel=0.008)
rbox("rearBlade", "bottomTube", "galv", (0, BL_Y0 + 0.07, 0.05), (BL_W, 0.08, 0.08), bevel=0.008)
for s in (1, -1):
    rbox("rearBlade", f"sideTube{s}", "galv", (s * (BL_W / 2 - 0.04), (BL_Y0 + BL_Y1) / 2, 0.05),
         (0.08, BL_Y1 - BL_Y0, 0.08), bevel=0.008)
# Bodenplatte nach hinten (Referenzfoto Seitenansicht): setzt auf dem Boden auf und stuetzt den Traktor ab
# (Bergstuetze), hinten mit leicht hochgezogener Schneide; Knotenbleche zwischen Wand und Bodenplatte.
rbox("rearBlade", "shelf", "galv", (0, BL_Y0 + 0.015, -SHELF_D / 2), (BL_W, 0.03, SHELF_D), bevel=0.004)
rbox("rearBlade", "cuttingEdge", "steel", (0, BL_Y0 + 0.025, -SHELF_D - 0.05), (BL_W, 0.025, 0.12), rot=(10, 0, 0),
     bevel=0.003)
for x in (-0.98, -0.65, 0.0, 0.65, 0.98):
    rbox("rearBlade", f"gusset{x}", "galv", (x, BL_Y0 + 0.11, -0.11), (0.02, 0.06, 0.26), rot=(-45, 0, 0), bevel=0.003)
for x in (-0.65, 0.0, 0.65):   # senkrechte Versteifungen (Flachstahl hochkant)
    rbox("rearBlade", f"rib{x}", "galv", (x, (BL_Y0 + BL_Y1) / 2, 0.07), (0.025, BL_Y1 - BL_Y0 - 0.08, 0.12),
         bevel=0.004)
for s in (1, -1):
    # Hubrahmen: Innenrohr gleitet im festen Fuehrungsrohr (body), Konsole zur Platte
    rbox("rearBlade", f"liftInner{s}", "galv", (s * BLADE_GUIDE_X, -0.425, GZ), (0.07, 0.55, 0.07), bevel=0.006)
    rbox("rearBlade", f"liftBracket{s}", "galv", (s * BLADE_GUIDE_X, -0.45, GZ / 2), (0.06, 0.24, GZ + 0.04),
         bevel=0.006)

# Feste Fuehrungsrohre am Heck (Karosserie), unten offen; Halter an den Plattformkasten
for s in (1, -1):
    # Unterkante 0,50 m = Plattenunterkante bei ganz gehobenem Schild: Rohre schauen nie unter dem Schild raus
    rbox("body", f"bladeGuide{s}", "galv", (s * BLADE_GUIDE_X, 0.65, BLADE_GUIDE_Z), (0.10, 0.30, 0.10), bevel=0.01)
    rbox("body", f"bladeGuideCap{s}", "black", (s * BLADE_GUIDE_X, 0.805, BLADE_GUIDE_Z), (0.11, 0.01, 0.11))

rbox("body", "bladeGuideBeam", "galv", (0, 0.80, -1.98), (1.20, 0.10, 0.12), bevel=0.008)

# ================================================================== SEILWINDE (fest auf der Plattform direkt hinter der
# Kabine, Nutzerfotos 2026-12-01: rotes rundes Trommelgehaeuse, Achse quer). Masse aus den Fotos GESCHAETZT
# (Trommel ca. 0,45 m Durchmesser). Seil laeuft ueber eine Rolle am Plattformende zum Haken am Heck.
WI_Z, WI_Y, WI_R, WI_X = -0.99, 1.60, 0.23, 0.40
for s in (1, -1):
    gcyl("body", f"winchFlange{s}", "red", (s * (WI_X - 0.02), WI_Y, WI_Z), (s * (WI_X + 0.02), WI_Y, WI_Z), WI_R, 32,
         bevel=0.006)
    rbox("body", f"winchFoot{s}", "red", (s * WI_X, (1.10 + WI_Y - 0.12) / 2, WI_Z), (0.05, WI_Y - 0.12 - 1.10, 0.30),
         bevel=0.008)
    gcyl("body", f"winchHub{s}", "black", (s * (WI_X + 0.02), WI_Y, WI_Z), (s * (WI_X + 0.07), WI_Y, WI_Z), 0.07, 18)
    for k in range(6):                       # Schrauben am Lagerdeckel
        a_ = 2 * math.pi * k / 6
        gcyl("body", f"winchBolt{s}{k}", "galv", (s * (WI_X + 0.02), WI_Y + 0.15 * math.sin(a_), WI_Z + 0.15 * math.cos(a_)),
             (s * (WI_X + 0.035), WI_Y + 0.15 * math.sin(a_), WI_Z + 0.15 * math.cos(a_)), 0.012, 6)
rbox("body", "winchCrossBeam", "red", (0, 1.08, WI_Z), (2 * WI_X + 0.06, 0.06, 0.30), bevel=0.008)
gcyl("body", "winchDrumCore", "black", (-WI_X, WI_Y, WI_Z), (WI_X, WI_Y, WI_Z), 0.08, 20)
gcyl("body", "winchRope", "galv", (-WI_X + 0.03, WI_Y, WI_Z), (WI_X - 0.03, WI_Y, WI_Z), 0.15, 28)
for r in range(9):
    xr = -WI_X + 0.03 + (2 * WI_X - 0.06) * (r + 0.5) / 9
    gcyl("body", f"winchTurn{r}", "black", (xr - 0.004, WI_Y, WI_Z), (xr + 0.004, WI_Y, WI_Z), 0.152, 28)
# Halbrunde Haube oben (rot) aus Segmentplatten ueber der Trommel
for k in range(8):
    a0 = math.radians(-20 + k * 25)
    rbox("body", f"winchCover{k}", "red", (0, WI_Y + (WI_R - 0.01) * math.sin(a0 + math.radians(12.5)),
                                           WI_Z + (WI_R - 0.01) * math.cos(a0 + math.radians(12.5))),
         (2 * WI_X - 0.04, 0.012, 2 * (WI_R - 0.01) * math.sin(math.radians(12.5)) + 0.01),
         rot=(90 - math.degrees(a0 + math.radians(12.5)), 0, 0))   # Blechnormale radial
gcyl("body", "winchMotor", "black", (WI_X + 0.07, WI_Y, WI_Z), (WI_X + 0.20, WI_Y, WI_Z), 0.075, 18, bevel=0.006)
for dy in (-0.035, 0.035):
    gcyl("body", f"winchPort{dy}", "galv", (WI_X + 0.13, WI_Y + dy, WI_Z + 0.06), (WI_X + 0.13, WI_Y + dy, WI_Z + 0.11),
         0.012, 8)
rbox("body", "winchControl", "black", (-(WI_X + 0.09), WI_Y + 0.05, WI_Z), (0.10, 0.18, 0.14), bevel=0.01)
gcyl("body", "winchAntenna", "black", (-(WI_X + 0.09), WI_Y + 0.14, WI_Z), (-(WI_X + 0.09), WI_Y + 0.34, WI_Z), 0.006, 6)
# Seilrollen (Nutzerfotos + Rueckfrage 2026-12-01): zwei rote runde Rollen OBEN AM RUECKESCHILD, fahren mit dem Schild.
# Die Seile laufen von der Trommel ueber die Plattform zu roten Seileinlaeufen an der Plattform-Hinterkante und von dort
# zu den Rollen. Das Stueck Einlauf -> Rolle ist ein eigener Knoten, der beim Heben/Senken mitgestreckt wird.
PX0, GY, GZ_ = 0.58, DECK_Y - 0.02, -1.99
for s in (1, -1):
    PX = s * PX0
    gcyl("body", f"ropeInlet{s}", "red", (PX, GY, GZ_ + 0.06), (PX, GY, GZ_ - 0.06), 0.045, 16, bevel=0.004)
    rbox("body", f"ropeInletBracket{s}", "red", (PX, GY + 0.04, GZ_ + 0.02), (0.10, 0.04, 0.14), bevel=0.004)
    tube("body", f"winchRopeRun{s}", "black", [(s * 0.25, WI_Y + 0.15, WI_Z), (s * 0.25, WI_Y + 0.15, WI_Z - 0.05),
                                              (PX, DECK_Y + 0.03, -1.40), (PX, DECK_Y + 0.03, GZ_ + 0.15),
                                              (PX, GY, GZ_ - 0.04)], 0.009, 0.06)
# Rollen am Schild (Schild-Koordinaten: Platte z = 0, Oberkante BL_Y1, Traktorseite +z)
RLY, RLZ, RLR = BL_Y1 + 0.16, 0.10, 0.13
for s in (1, -1):
    PX = s * PX0
    for fx in (PX - 0.065, PX + 0.065):
        gcyl("rearBlade", f"pulleyCheek{s}{fx}", "red", (fx - 0.01, RLY, RLZ), (fx + 0.01, RLY, RLZ), RLR, 28, bevel=0.004)
        rbox("rearBlade", f"pulleyPost{s}{fx}", "red", (fx, (BL_Y1 + RLY) / 2, RLZ), (0.02, RLY - BL_Y1 + 0.04, 0.12))
    rbox("rearBlade", f"pulleyBase{s}", "red", (PX, BL_Y1 + 0.01, RLZ - 0.02), (0.18, 0.04, 0.24), bevel=0.004)
    gcyl("rearBlade", f"pulleyRoll{s}", "black", (PX - 0.05, RLY, RLZ), (PX + 0.05, RLY, RLZ), 0.09, 24)
    gcyl("rearBlade", f"pulleyAxle{s}", "galv", (PX - 0.09, RLY, RLZ), (PX + 0.09, RLY, RLZ), 0.025, 12)
    # Seil: vom Einlauf (bei angehobenem Schild) ueber die Rolle, hinter der Platte herunter zum Haken
    # beginnt oben vorn an der Rolle; das Stueck Einlauf -> Rolle ist ein eigener, mitgestreckter Knoten (build_mbtrac.py ropeSpan)
    tube("rearBlade", f"ropeOverPulley{s}", "black", [(PX, RLY + 0.10, RLZ + 0.02), (PX, RLY + 0.10, RLZ - 0.01),
                                                     (PX, RLY + 0.02, RLZ - 0.12), (PX, RLY - 0.40, RLZ - 0.14)],
         0.009, 0.06)
    ry = RLY - 0.40
    gcyl("rearBlade", f"ropeSlider{s}", "galv", (PX, ry, RLZ - 0.14), (PX, ry - 0.10, RLZ - 0.14), 0.022, 12)
    tube("rearBlade", f"chokerHook{s}", "galv", [(PX, ry - 0.10, RLZ - 0.14), (PX, ry - 0.20, RLZ - 0.14),
                                                 (PX, ry - 0.22, RLZ - 0.20), (PX, ry - 0.16, RLZ - 0.24)], 0.014, 0.03)

# ================================================================== WERKZEUGKISTE (seitlich aussen auf der Plattform,
# Wunsch Nutzer 2026-12-01; rechts, weil links das Windenseil laeuft). Stahlkiste mit Deckel, Scharnieren, Griff.
TB = (-0.80, DECK_Y + 0.15, -1.45)       # Mitte; aussen auf der Plattform, innen vor der rechten Seilbahn
rbox("body", "toolBox", "galv", TB, (0.22, 0.28, 0.62), bevel=0.012)
rbox("body", "toolBoxLid", "galv", (TB[0], TB[1] + 0.15, TB[2]), (0.24, 0.03, 0.64), bevel=0.008)
for z in (-0.20, 0.20):
    rbox("body", f"toolBoxLatch{z}", "black", (TB[0] - 0.115, TB[1] + 0.10, TB[2] + z), (0.012, 0.06, 0.04), bevel=0.003)
    gcyl("body", f"toolBoxHinge{z}", "black", (TB[0] + 0.12, TB[1] + 0.15, TB[2] + z - 0.05),
         (TB[0] + 0.12, TB[1] + 0.15, TB[2] + z + 0.05), 0.012, 8)
tube("body", "toolBoxHandle", "black", [(TB[0] - 0.115, TB[1] + 0.02, TB[2] - 0.08), (TB[0] - 0.15, TB[1] + 0.02, TB[2] - 0.06),
                                        (TB[0] - 0.15, TB[1] + 0.02, TB[2] + 0.06), (TB[0] - 0.115, TB[1] + 0.02, TB[2] + 0.08)],
     0.01, 0.02)


# ================================================================== FRONTLADER mit POLTERSCHILD (Nutzerfotos 2026-12-01:
# schwarzer Lader, hohe Konsolen direkt vor der Kabine, Polterschild verzinkt mit hochgezogenen Seitenhoernern).
# Masse GESCHAETZT. MIT build_mbtrac.py ABGLEICHEN: FL_PIV, FL_X, FL_TOOL, LOADER_*/TILT_* Anlenkpunkte.
FL_PIV = (1.85, 0.85)            # Drehpunkt Schwinge (y, z) Welt
FL_X = 0.60                      # Schwingen-Mitte in X
FL_TOOL = (-1.10, 1.50)          # Werkzeug-Drehpunkt im Schwingen-System (y, z)
LOADER_BASE, LOADER_REF = (1.15, 1.00), (-0.40, 0.75)    # Hubzylinder: Basis Welt (Konsole), Ref in Schwinge
TILT_BASE, TILT_REF = (-0.08, 0.62), (0.30, -0.08)       # Kippzylinder: Basis in Schwinge, Ref im Werkzeug
CON_X0, CON_X1 = 0.455, 0.475
for s in (1, -1):
    # Konsole: Seitenblech an der Haube, oben bis zum Schwingenlager, unten auf dem Rahmen
    plate("loaderConsole", f"loaderConsole{s}", "black", [(0.95, 0.74), (0.95, 1.30), (1.20, 1.22), (1.97, 0.97), (1.97, 0.74)],
          s * CON_X0, s * CON_X1, bevel=0.006)
    rbox("loaderConsole", f"loaderConsoleFoot{s}", "black", (s * 0.40, 0.98, 1.00), (0.14, 0.08, 0.50), bevel=0.008)
    gcyl("loaderConsole", f"loaderPivotBoss{s}", "black", (s * CON_X0, *FL_PIV), (s * (CON_X1 + 0.02), *FL_PIV), 0.065, 20)
    gcyl("loaderConsole", f"loaderCylBoss{s}", "black", (s * CON_X0, *LOADER_BASE), (s * (CON_X1 + 0.01), *LOADER_BASE), 0.05, 16)
    # Schwinge (Knoten frontloaderArm, Ursprung = Drehpunkt): Kastenprofil mit Knick, Laschen fuer die Zylinder
    path = [(0.0, 0.0), (-0.20, 0.55), (FL_TOOL[0], FL_TOOL[1])]
    sweep("frontloaderArm", f"arm{s}", "black", path, s * FL_X, 0.07, 0.17, taper=0.75, bevel=0.01)
    gcyl("frontloaderArm", f"armBoss{s}", "black", (s * (FL_X - 0.05), 0, 0), (s * (FL_X + 0.05), 0, 0), 0.07, 20)
    gcyl("frontloaderArm", f"armPin{s}", "galv", (s * (CON_X0 - 0.01), 0, 0), (s * (FL_X + 0.06), 0, 0), 0.03, 12)
    gcyl("frontloaderArm", f"toolBoss{s}", "black", (s * (FL_X - 0.05), *FL_TOOL), (s * (FL_X + 0.05), *FL_TOOL), 0.06, 18)
    plate("frontloaderArm", f"liftLug{s}", "black", [(-0.30, 0.66), (LOADER_REF[0] - 0.05, LOADER_REF[1] - 0.05),
                                                     (LOADER_REF[0] - 0.05, LOADER_REF[1] + 0.06), (-0.33, 0.82)],
          s * (FL_X - 0.075), s * (FL_X - 0.035))
    gcyl("frontloaderArm", f"liftPin{s}", "galv", (s * 0.50, *LOADER_REF), (s * (FL_X - 0.03), *LOADER_REF), 0.022, 10)
    plate("frontloaderArm", f"tiltLug{s}", "black", [(-0.17, 0.50), (TILT_BASE[0] - 0.05, TILT_BASE[1] - 0.05),
                                                     (TILT_BASE[0] + 0.05, TILT_BASE[1] + 0.03), (-0.26, 0.75)],
          s * (FL_X - 0.02), s * (FL_X + 0.02))
    gcyl("frontloaderArm", f"tiltPin{s}", "galv", (s * (FL_X - 0.08), *TILT_BASE), (s * (FL_X + 0.08), *TILT_BASE), 0.02, 10)
    tube("frontloaderArm", f"loaderHose{s}", "hose", [(s * (FL_X - 0.05), 0.05, 0.10), (s * (FL_X - 0.05), -0.10, 0.55),
                                                     (s * (FL_X - 0.05), -0.80, 1.22)], 0.012, 0.2)
# Querrohr zwischen den Schwingen (vor dem Grill)
gcyl("frontloaderArm", "crossTube", "black", (-FL_X, -0.86, 1.25), (FL_X, -0.86, 1.25), 0.06, 20)
for s in (1, -1):
    gcyl("frontloaderArm", f"crossTubeEnd{s}", "black", (s * (FL_X - 0.04), -0.86, 1.25), (s * (FL_X + 0.04), -0.86, 1.25),
         0.075, 20)

# Polterschild (Teil polterschild = Kind von frontloaderTool ohne Versatz, Ursprung = Werkzeug-Drehpunkt;
# eigenes Teil fuer die Shop-Variante "Frontlader ohne Schild"). Platte vorn, Seitenhoerner, Bodenlippe.
PS_W, PS_Z, PS_Y0, PS_Y1 = 1.55, 0.22, -0.70, 0.0


def plate_xy(part, name, matname, outline_xy, z0, z1, bevel=0.0):
    """Ebenes Blech: Umriss in der XY-Ebene, in Z von z0 bis z1."""
    bm = bmesh.new()
    a = [bm.verts.new(g2b((x, y, z0))) for x, y in outline_xy]
    b = [bm.verts.new(g2b((x, y, z1))) for x, y in outline_xy]
    n = len(a)
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(part, name, bm, [matname])
    ob.data.set_sharp_from_angle(angle=math.radians(30))
    if bevel > 0:
        add_bevel(ob, bevel, 2)
    return ob


hw_ = PS_W / 2
plate_xy("polterschild", "shieldPlate", "galv",
         [(-hw_, PS_Y0), (hw_, PS_Y0), (hw_, PS_Y1 + 0.30), (hw_ - 0.10, PS_Y1 + 0.30), (hw_ - 0.22, PS_Y1),
          (-(hw_ - 0.22), PS_Y1), (-(hw_ - 0.10), PS_Y1 + 0.30), (-hw_, PS_Y1 + 0.30)], PS_Z, PS_Z + 0.025, bevel=0.004)
rbox("polterschild", "shieldTopEdge", "galv", (0, PS_Y1 - 0.015, PS_Z - 0.03), (2 * (hw_ - 0.22), 0.04, 0.08), bevel=0.006)
for s in (1, -1):        # Seitenhoerner mit Umkantung nach hinten
    rbox("polterschild", f"hornEdge{s}", "galv", (s * (hw_ - 0.012), (PS_Y0 + PS_Y1 + 0.30) / 2, PS_Z - 0.06),
         (0.025, PS_Y1 + 0.30 - PS_Y0, 0.14), bevel=0.004)
rbox("polterschild", "lip", "galv", (0, PS_Y0 + 0.012, PS_Z + 0.10), (PS_W, 0.025, 0.20), bevel=0.004)
rbox("polterschild", "lipEdge", "black", (0, PS_Y0 + 0.010, PS_Z + 0.22), (PS_W, 0.02, 0.05), bevel=0.003)
rbox("polterschild", "bottomTube", "galv", (0, PS_Y0 + 0.05, PS_Z - 0.04), (PS_W, 0.08, 0.08), bevel=0.006)
for x in (-0.45, 0.0, 0.45):
    rbox("polterschild", f"shieldRib{x}", "galv", (x, (PS_Y0 + PS_Y1) / 2, PS_Z - 0.06), (0.025, PS_Y1 - PS_Y0, 0.12),
         bevel=0.004)
# Aufnahmerahmen hinten (schwarz): zwei Wangen mit Lagern fuer Schwinge und Kippzylinder, Quertraeger
for s in (1, -1):
    plate("frontloaderTool", f"mountCheek{s}", "black", [(-0.62, PS_Z - 0.10), (-0.62, PS_Z), (0.10, PS_Z), (0.40, -0.02),
                                                          (0.40, -0.14), (0.0, -0.12), (-0.20, -0.02)],
          s * (FL_X - 0.10), s * (FL_X - 0.06), bevel=0.004)
    gcyl("frontloaderTool", f"mountPin{s}", "galv", (s * (FL_X - 0.11), 0, 0), (s * (FL_X + 0.06), 0, 0), 0.028, 12)
    gcyl("frontloaderTool", f"mountTiltPin{s}", "galv", (s * (FL_X - 0.11), *TILT_REF), (s * (FL_X + 0.03), *TILT_REF),
         0.022, 10)
rbox("frontloaderTool", "mountBeam", "black", (0, -0.40, PS_Z - 0.08), (2 * FL_X - 0.16, 0.10, 0.08), bevel=0.008)
rbox("frontloaderTool", "mountBeamTop", "black", (0, 0.10, PS_Z - 0.10), (2 * FL_X - 0.16, 0.08, 0.08), bevel=0.008)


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
