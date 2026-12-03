"""Pruefdurchlauf ueber den fertigen Mod (i3d + XML), unabhaengig vom Build-Skript.

Prueft: XML-Verweise, Wertebereiche der movingTools (absolute Werte!), Grundstellung = startRot/startTrans,
Bodenfreiheit aller Kollisionen und sichtbaren Teile ueber den ganzen Bewegungsbereich, Kollisionen in den
Raedern, Ueberschneidungen beweglicher Teile mit Rumpf/Raedern/Kabine, Raeder (Radius/Hoehe/Symmetrie),
Datei-Verweise. Aufruf: python verify_mod.py  -> Ausgabe OK/WARN/FEHLER je Punkt.
"""
import math
import os
import re
import xml.etree.ElementTree as ET

MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "FS25_MBtrac900Turbo")
I3D = os.path.join(MOD, "mbtrac900turbo.i3d")
XML = os.path.join(MOD, "mbtrac900turbo.xml")
RES = {"OK": 0, "WARN": 0, "FEHLER": 0}


def rep(level, msg):
    RES[level] += 1
    print(f"[{level}] {msg}")


# ---------------------------------------------------------------- i3d einlesen
root = ET.parse(I3D).getroot()
shapes = {}
for its in root.iter("IndexedTriangleSet"):
    vs = [tuple(map(float, v.get("p").split())) for v in its.iter("v")]
    shapes[its.get("shapeId")] = vs
files = {f.get("fileId"): f.get("filename") for f in root.iter("File")}


class N:
    def __init__(self, el, parent):
        self.el, self.parent, self.name = el, parent, el.get("name")
        self.t = tuple(map(float, (el.get("translation") or "0 0 0").split()))
        self.r = tuple(map(float, (el.get("rotation") or "0 0 0").split()))
        self.kids = []
        self.shape = el.get("shapeId") if el.tag == "Shape" else None
        self.visible = el.get("visibility") != "false"


nodes = {}


def walk(el, parent):
    for c in el:
        if c.tag in ("TransformGroup", "Shape", "Camera", "Light"):
            n = N(c, parent)
            nodes[n.name] = n
            if parent:
                parent.kids.append(n)
            walk(c, n)


walk(root.find("Scene"), None)


def rotm(rx, ry, rz):
    rx, ry, rz = (math.radians(a) for a in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    mx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    my = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    mz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    mul = lambda a, b: [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mul(mz, mul(my, mx))


def world(node, pose):
    """Weltmatrix (R, t) eines Knotens; pose: name -> ('rot', axis, deg) / ('trans', axis, val)."""
    chain = []
    n = node
    while n:
        chain.append(n)
        n = n.parent
    R, T = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], (0.0, 0.0, 0.0)
    for n in reversed(chain):
        t, r = list(n.t), list(n.r)
        if n.name in pose:
            kind, ax, val = pose[n.name]
            (r if kind == "rot" else t)[ax - 1] = val
        lr = rotm(*r)
        T = tuple(T[i] + sum(R[i][k] * t[k] for k in range(3)) for i in range(3))
        R = [[sum(R[i][k] * lr[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return R, T


def verts_world(node, pose):
    R, T = world(node, pose)
    return [tuple(T[i] + sum(R[i][k] * v[k] for k in range(3)) for i in range(3)) for v in shapes[node.shape]]


def bbox(pts):
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def under(node):
    out, st = [], [node]
    while st:
        n = st.pop()
        out.append(n)
        st.extend(n.kids)
    return out


# ---------------------------------------------------------------- XML einlesen
x = ET.parse(XML).getroot()
mapping = {m.get("id"): m.get("node") for m in x.iter("i3dMapping")}

# 1) alle node-Verweise in der XML aufloesbar
missing = sorted({el.get(a) for el in x.iter() for a in ("node", "repr", "driveNode", "referenceFrame", "referencePoint",
                                                          "linkNode", "rotateNode", "outputNode")
                  if el.get(a) and el.get(a) not in mapping and el.tag != "i3dMapping"})
rep("FEHLER" if missing else "OK", f"XML-Knotenverweise ohne i3dMapping: {missing or 'keine'}")
bad_map = [k for k in mapping if k not in nodes]
rep("FEHLER" if bad_map else "OK", f"i3dMapping-IDs ohne gleichnamigen i3d-Knoten: {bad_map or 'keine'}")
for el in x.iter():
    for a in ("wheelIndex1", "wheelIndex2"):
        pass
fref = [f for f in files.values() if not f.startswith("$") and not os.path.exists(os.path.join(MOD, f))]
rep("FEHLER" if fref else "OK", f"i3d-Dateiverweise fehlen: {fref or 'keine'}")
md = ET.parse(os.path.join(MOD, "modDesc.xml")).getroot()
mfiles = [md.findtext("iconFilename")] + [s.get("xmlFilename") for s in md.iter("storeItem")] + [x.findtext("storeData/image")]
mmiss = [f for f in mfiles if f and not os.path.exists(os.path.join(MOD, f))]
rep("FEHLER" if mmiss else "OK", f"modDesc/storeData-Dateien fehlen: {mmiss or 'keine'}")

# 2) movingTools: Bereiche, Grundstellung, Verweise
tools = {}
for cfg_i, cfg in enumerate([x.find("cylindered")] + list(x.iter("cylinderedConfiguration"))):
    for mt in cfg.findall("movingTools/movingTool"):
        tools[mt.get("node")] = mt
for name, mt in tools.items():
    n = nodes[name]
    rot, tr = mt.find("rotation"), mt.find("translation")
    if rot is not None:
        ax = int(rot.get("rotationAxis", 1))
        lo, hi = float(rot.get("rotMin", -1e9)), float(rot.get("rotMax", 1e9))
        st = float(rot.get("startRot", n.r[ax - 1]))
        if not lo <= st <= hi:
            rep("FEHLER", f"{name}: startRot {st} ausserhalb {lo}..{hi}")
        if abs(n.r[ax - 1] - st) > 0.01:
            rep("WARN", f"{name}: i3d-Rotation {n.r[ax - 1]} != startRot {st} (Grundstellung weicht ab)")
        tools[name] = ("rot", ax, lo, hi, st)
    elif tr is not None:
        ax = int(tr.get("translationAxis", 1))
        lo, hi = float(tr.get("transMin")), float(tr.get("transMax"))
        st = float(tr.get("startTrans", n.t[ax - 1]))
        if not lo <= st <= hi:
            rep("FEHLER", f"{name}: startTrans {st} ausserhalb {lo}..{hi}")
        if abs(n.t[ax - 1] - st) > 0.005:
            rep("WARN", f"{name}: i3d-Translation {n.t[ax - 1]} != startTrans {st}")
        if not (lo - 0.01 <= n.t[ax - 1] <= hi + 0.01):
            rep("FEHLER", f"{name}: i3d-Wert {n.t[ax - 1]} liegt nicht im Bereich {lo}..{hi} (absolut!)")
        tools[name] = ("trans", ax, lo, hi, st)
    else:
        tools[name] = None
rep("OK", f"movingTools geprueft: {len(tools)} (Bereiche, Startwerte, Grundstellung)")

START = {k: (v[0], v[1], v[4]) for k, v in tools.items() if v}


def sweep(tool):
    k, ax, lo, hi, st = tools[tool]
    lo, hi = max(lo, -180), min(hi, 180)
    steps = 12
    return [(k, ax, lo + (hi - lo) * i / steps) for i in range(steps + 1)]


# 3) Bodenfreiheit in Grundstellung
ROOT = nodes["mbtrac900_main_component1"]
coll = [n for n in under(ROOT) if n.shape and n.el.get("collision") == "true" and n.el.get("compoundChild") == "true"]
GROUND_MIN = 0.12      # Kollision darf in Grundstellung nicht tiefer haengen
for c in coll + [ROOT]:
    lo, hi = bbox(verts_world(c, START))
    lvl = "FEHLER" if lo[1] < 0.05 else ("WARN" if lo[1] < GROUND_MIN else "OK")
    if lvl != "OK":
        rep(lvl, f"Kollision {c.name}: tiefster Punkt {lo[1]:.3f} m in Grundstellung")
rep("OK", f"Bodenfreiheit Kollisionen in Grundstellung geprueft ({len(coll) + 1})")
vis_low = []
for n in under(ROOT):
    if n.shape and n.el.get("nonRenderable") != "true" and not n.name.startswith("wheel"):
        lo, _ = bbox(verts_world(n, START))
        if lo[1] < 0.10:
            vis_low.append((n.name, round(lo[1], 3)))
rep("WARN" if vis_low else "OK", f"sichtbare Teile unter 10 cm in Grundstellung: {vis_low or 'keine'}")

# 4) Raeder
wheels = []
for w in x.iter("wheel"):
    ph = w.find("physics")
    rn = nodes[ph.get("repr")]
    _, T = world(rn, {})
    r = float(ph.get("radius"))
    wheels.append((ph.get("repr"), T, r, float(ph.get("width"))))
    if abs(T[1] - r) > 0.03:
        rep("WARN", f"{ph.get('repr')}: Radmitte y={T[1]:.3f} != Radius {r} (schwebt/sinkt ein)")
    vis = nodes[ph.get("driveNode")]
    lo, hi = bbox(verts_world(vis, {}))
    vr = (hi[1] - lo[1]) / 2
    if abs(vr - r) > 0.03:
        rep("WARN", f"{ph.get('driveNode')}: sichtbarer Radius {vr:.3f} != Physik-Radius {r}")
xs = sorted(round(abs(w[1][0]), 3) for w in wheels)
rep("OK" if len(set(xs)) == 1 else "WARN", f"Raeder: {len(wheels)} Stueck, Spurweite-Haelften {xs}")


def in_wheel(p, w, margin=0.03):
    _, T, r, wd = w
    dx = abs(p[0] - T[0])
    return dx < wd / 2 + margin and math.hypot(p[1] - T[1], p[2] - T[2]) < r + margin


def box_pts(lo, hi, n=4):
    return [(lo[0] + (hi[0] - lo[0]) * i / n, lo[1] + (hi[1] - lo[1]) * j / n, lo[2] + (hi[2] - lo[2]) * k / n)
            for i in range(n + 1) for j in range(n + 1) for k in range(n + 1)]


# 5) Kollisionen im Radbereich (Grundstellung) - Rad-Raycast darf nicht im eigenen Koerper starten
for c in coll + [ROOT]:
    pts = verts_world(c, START)
    lo, hi = bbox(pts)
    hits = [w[0] for w in wheels if any(in_wheel(p, w, 0.0) for p in box_pts(lo, hi, 6))]
    if hits:
        rep("WARN", f"Kollision {c.name} reicht in Rad(er) {hits}")
rep("OK", "Kollisionen gegen Radvolumen geprueft")

# 6) bewegliche Teile ueber den ganzen Bereich: Bodenfreiheit + Eindringen in Raeder
GROUPS = {   # Werkzeug -> (Ground-Grenze fuer Kollision, ob am Ende Bodenkontakt gewollt ist)
    "frontloaderArm": True, "frontloaderTool": True, "rearBlade": True, "craneRotY": False,
    "craneArm1": False, "craneArm2": False, "roofHatch": False,
}
for tool in tools:
    if not tools[tool]:
        continue
    sub = [n for n in under(nodes[tool]) if n.shape]
    worst_ground, wheel_hits = 9, set()
    for p in sweep(tool):
        pose = dict(START)
        pose[tool] = p
        for n in sub:
            pts = verts_world(n, pose)
            worst_ground = min(worst_ground, min(q[1] for q in pts))
            for w in wheels:
                if any(in_wheel(q, w, -0.02) for q in pts[::7]):
                    wheel_hits.add((n.name, w[0], round(p[2], 1)))
    lvl = "OK"
    if worst_ground < -0.10:
        lvl = "WARN"
    rep(lvl, f"{tool}: tiefster Punkt ueber Bewegungsbereich {worst_ground:.3f} m"
             + (" (Bodenkontakt gewollt)" if GROUPS.get(tool) and worst_ground < 0.05 else ""))
    if wheel_hits:
        rep("WARN", f"{tool}: dringt in Rad ein: {sorted(wheel_hits)[:6]}")

# 7) Frontlader gesenkt gegen Haube/Rumpf (sichtbare Teile, grobe Box-Pruefung)
body = [n for n in under(ROOT) if n.shape and n.name in ("collisionHood", "collisionCab")]
for ang in (tools["frontloaderArm"][2], tools["frontloaderArm"][3]):
    pose = dict(START)
    pose["frontloaderArm"] = ("rot", 1, ang)
    pts = [q for n in under(nodes["frontloaderArm"]) if n.shape and n.el.get("nonRenderable") != "true"
           for q in verts_world(n, pose)[::5]]
    for b in body:
        lo, hi = bbox(verts_world(b, {}))
        inside = [q for q in pts if all(lo[i] + 0.02 < q[i] < hi[i] - 0.02 for i in range(3))]
        if inside:
            rep("WARN", f"Frontlader bei {ang} Grad: {len(inside)} Punkte in {b.name}")
rep("OK", "Frontlader-Endlagen gegen Haube/Kabine geprueft")

# 8) Kran ueber Drehbereich gegen Kabine (Arm 1 + 2 in Startstellung)
cab = bbox(verts_world(nodes["collisionCab"], {}))
hits = []
_, _, _slo, _shi, _ = tools["craneRotY"]
for deg in [_slo + (_shi - _slo) * i / 40 for i in range(41)]:
    pose = dict(START)
    pose["craneRotY"] = ("rot", 2, deg)
    pts = [q for n in under(nodes["craneRotY"]) if n.shape for q in verts_world(n, pose)[::9]]
    if any(all(cab[0][i] < q[i] < cab[1][i] for i in range(3)) for q in pts):
        hits.append(round(deg))
rep("WARN" if hits else "OK", f"Kran in Transportstellung schwenkt durch Kabine bei: {hits or 'keinem Winkel'}")

# 8b) Windenseil Einlauf -> Rolle (movingPart scaleZ): Seilende = Rolle in Grundstellung, Streckung ueber den Hubbereich
for side in ("Left", "Right"):
    if "ropeSpan" + side not in nodes:
        rep("WARN", f"ropeSpan{side} fehlt")
        continue
    _, o = world(nodes["ropeSpan" + side], {})
    _, e = world(nodes["ropeSpan" + side + "End"], START)
    _, r0 = world(nodes["ropeSpan" + side + "Ref"], START)
    gap = math.dist(e, r0)
    l0 = math.dist(o, e)
    k, ax, lo, hi, st = tools["rearBlade"]
    scales = []
    for i in range(7):
        pose = dict(START)
        pose["rearBlade"] = (k, ax, lo + (hi - lo) * i / 6)
        _, r = world(nodes["ropeSpan" + side + "Ref"], pose)
        scales.append(math.dist(o, r) / l0)
    rep("OK" if gap < 0.01 else "FEHLER", f"Seil {side}: Ende-Rolle {gap * 1000:.0f} mm in Grundstellung, "
        f"Laenge {l0:.2f} m, Streckung {min(scales):.2f}..{max(scales):.2f}")

# 9) Schwerpunkt / Masse plausibel
comp = x.find("base/components/component")
com = tuple(map(float, comp.get("centerOfMass").split()))
wz = [w[1][2] for w in wheels]
rep("OK" if min(wz) < com[2] < max(wz) else "WARN", f"Schwerpunkt z={com[2]} zwischen den Achsen {min(wz)}..{max(wz)}")

print("\nERGEBNIS:", RES)
