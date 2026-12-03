"""
Generator fuer den LS25-Mod "MB trac 900 turbo Forst".

Erzeugt aus einfachen Grundformen:
  - mbtrac900turbo.i3d      (Modell, Geometrie inline)
  - mbtrac900turbo.xml      (Fahrzeug-XML)
  - modDesc.xml
  - preview_mesh.json       (fuer das Blender-Render-Skript -> Shop-Bild)

Koordinaten (GIANTS): Y oben, Z nach vorne, X nach links. Einheit Meter.
Ursprung: Boden, Mitte zwischen den Achsen.
"""
import json
import math
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "FS25_MBtrac900Turbo")
OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)

BASENAME = "mbtrac900turbo"

# ---------------------------------------------------------------- Materialien
# name: (diffuse rgb, specularColor)  specularColor = "Glanz Metall 0"
MATERIALS = {
    # Farben nach Fotos "MB-trac 900 turbo (440.173) Werner Forst" (Wikimedia Commons), geschaetzt
    "yellow":   ((0.60, 0.72, 0.05), (0.45, 0.0, 0.0)),      # leuchtend Gelbgruen (Kabine, Haube; Nutzerfotos 2026-12-01)
    "olive":    ((0.17, 0.21, 0.08), (0.35, 0.0, 0.0)),      # Frontmaske/Plattform olivgruen
    "oliveDark": ((0.16, 0.19, 0.11), (0.25, 0.0, 0.0)),
    "red":      ((0.60, 0.04, 0.03), (0.45, 0.0, 0.0)),      # Rot (Kran, Kaefig, Plattform, Schild; Nutzerwunsch)
    "rim":      ((0.60, 0.04, 0.03), (0.45, 0.0, 0.0)),      # Felgen, Standard rot (spaeter Shop-Farbwahl)
    "steel":    ((0.24, 0.19, 0.15), (0.30, 0.3, 0.0)),      # dunkler, angerosteter Stahl (Rueckeschild)
    "black":    ((0.05, 0.05, 0.05), (0.30, 0.0, 0.0)),
    "tire":     ((0.025, 0.025, 0.025), (0.15, 0.0, 0.0)),
    "galv":     ((0.56, 0.58, 0.59), (0.55, 0.8, 0.0)),
    "glass":    ((0.10, 0.13, 0.15), (0.90, 0.0, 0.0)),
    # Innenraum: Farbton "Brasil" (DB 8316) laut de.wikipedia (MB-trac, Kap. Farb- und Formgebung),
    # RGB-Wert geschaetzt (Braunton), nicht offiziell
    # Fotos 2026-12-03 (Fahrerplatz MB-trac 900/1000): Armaturentafel und Konsolen dunkel schokobraun
    "brasil":   ((0.15, 0.10, 0.08), (0.30, 0.0, 0.0)),
    "seat":     ((0.08, 0.08, 0.085), (0.15, 0.0, 0.0)),      # Sitzbezug dunkelgrauer Stoff (Fotos)
    "floorMat": ((0.22, 0.22, 0.21), (0.20, 0.0, 0.0)),      # graue Noppen-Gummimatte (Fotos)
    "headliner": ((0.55, 0.50, 0.42), (0.20, 0.0, 0.0)),
    "rubber":   ((0.04, 0.04, 0.04), (0.10, 0.0, 0.0)),
    "gauge":    ((0.85, 0.85, 0.82), (0.50, 0.0, 0.0)),
    "lightGreen": ((0.10, 0.70, 0.15), (0.70, 0.0, 0.0)),
    "roof":     ((0.86, 0.86, 0.72), (0.40, 0.0, 0.0)),
    "lightRed": ((0.75, 0.05, 0.03), (0.70, 0.0, 0.0)),
    "lightOrange": ((0.95, 0.45, 0.05), (0.70, 0.0, 0.0)),
    "hose":     ((0.05, 0.05, 0.05), (0.35, 0.0, 0.0)),      # Hydraulikschlaeuche schwarz
    "hoseYellow": ((0.90, 0.68, 0.04), (0.35, 0.0, 0.0)),    # gelbe Spiral-Schlauchschutze am Greifer (Nutzerfoto)
    "decal":    ((1.0, 1.0, 1.0), (0.45, 0.0, 0.0)),        # Beschriftung: Farbe + Alpha aus decals_diffuse.dds
    "collision": ((1.0, 0.0, 1.0), (0.0, 0.0, 0.0)),
}
MAT_IDS = {name: i + 1 for i, name in enumerate(MATERIALS)}
# Transparente Materialien: Alpha im diffuseColor + alphaBlending="true" (im Editor mit
# getMaterialIsAlphaBlended geprueft, siehe make_check.py)
ALPHA = {"glass": 0.28}


# ---------------------------------------------------------------- Blender-Teile
# blender_model.py baut Raeder, Haube, Kotfluegel, Dach in Blender; Ergebnis: blender_parts.json.
# Neu erzeugt, wenn die JSON fehlt oder aelter als blender_model.py ist.
BUILD_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_EXE = os.environ.get("BLENDER_EXE", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
PARTS_JSON = os.path.join(BUILD_DIR, "blender_parts.json")
PARTS_SRC = os.path.join(BUILD_DIR, "blender_model.py")
if not os.path.exists(PARTS_JSON) or os.path.getmtime(PARTS_JSON) < os.path.getmtime(PARTS_SRC):
    import subprocess
    r = subprocess.run([BLENDER_EXE, "--background", "--factory-startup", "--python", PARTS_SRC, "--", PARTS_JSON],
                       capture_output=True, text=True)
    if "BLENDER_PARTS_OK" not in r.stdout:
        sys.exit("Blender-Teile fehlgeschlagen:\n" + r.stdout[-3000:] + r.stderr[-3000:])
with open(PARTS_JSON, encoding="utf-8") as f:
    BLENDER = json.load(f)


# ---------------------------------------------------------------- Mathe
def rot_matrix(rx, ry, rz):
    """Rotation in Grad, Reihenfolge X dann Y dann Z (nur fuer Mesh-Aufbau)."""
    rx, ry, rz = (math.radians(a) for a in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    mx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    my = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    mz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]

    def mul(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mul(mz, mul(my, mx))


def apply(m, v):
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    l = math.sqrt(sum(c * c for c in a)) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


# ---------------------------------------------------------------- Mesh
class Mesh:
    """Sammelt Dreiecke pro Material. Vorderseite = gegen den Uhrzeigersinn."""

    def __init__(self):
        self.parts = {}  # mat -> {"v": [(p,n,uv)], "t": [(a,b,c)]}

    def _part(self, mat):
        return self.parts.setdefault(mat, {"v": [], "t": []})

    def quad(self, mat, p0, p1, p2, p3, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
        n = norm(cross(sub(p1, p0), sub(p3, p0)))
        part = self._part(mat)
        base = len(part["v"])
        for p, uv in zip((p0, p1, p2, p3), uvs):
            part["v"].append((p, n, uv))
        part["t"].append((base, base + 1, base + 2))
        part["t"].append((base, base + 2, base + 3))

    def box(self, mat, center, size, rot=(0, 0, 0)):
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        m = rot_matrix(*rot)

        def P(x, y, z):
            return add(center, apply(m, (x * hx, y * hy, z * hz)))
        # jede Flaeche CCW von aussen gesehen (wird geprueft und notfalls gedreht)
        faces = [((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1), (0, 0, 1)),
                 ((1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1), (0, 0, -1)),
                 ((1, -1, 1), (1, -1, -1), (1, 1, -1), (1, 1, 1), (1, 0, 0)),
                 ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1), (-1, 0, 0)),
                 ((-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1), (0, 1, 0)),
                 ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1), (0, -1, 0))]
        for a, b, c, d, out in faces:
            pts = [P(*a), P(*b), P(*c), P(*d)]
            n = cross(sub(pts[1], pts[0]), sub(pts[3], pts[0]))
            o = apply(m, out)
            if sum(n[i] * o[i] for i in range(3)) < 0:
                pts = [pts[0], pts[3], pts[2], pts[1]]
            self.quad(mat, *pts)

    def cyl(self, mat, p0, p1, r, seg=16, caps=True):
        axis = sub(p1, p0)
        a = norm(axis)
        helper = (0, 1, 0) if abs(a[1]) < 0.9 else (1, 0, 0)
        u = norm(cross(a, helper))
        v = cross(a, u)
        ring = []
        for i in range(seg):
            ang = 2 * math.pi * i / seg
            ring.append(add(scale(u, math.cos(ang) * r), scale(v, math.sin(ang) * r)))
        part = self._part(mat)
        # Mantel mit weichen Normalen
        for i in range(seg):
            j = (i + 1) % seg
            b = len(part["v"])
            for off, base_p, uvx in ((ring[i], p0, i / seg), (ring[j], p0, (i + 1) / seg),
                                     (ring[j], p1, (i + 1) / seg), (ring[i], p1, i / seg)):
                part["v"].append((add(base_p, off), norm(off), (uvx, 0 if base_p is p0 else 1)))
            # Reihenfolge so, dass die Normale nach aussen zeigt
            part["t"].append((b, b + 2, b + 1))
            part["t"].append((b, b + 3, b + 2))
        if caps:
            for base_p, sign in ((p0, -1), (p1, 1)):
                n = scale(a, sign)
                b = len(part["v"])
                part["v"].append((base_p, n, (0.5, 0.5)))
                for i in range(seg):
                    part["v"].append((add(base_p, ring[i]), n, (0.5 + 0.5 * math.cos(2 * math.pi * i / seg),
                                                              0.5 + 0.5 * math.sin(2 * math.pi * i / seg))))
                for i in range(seg):
                    i1, i2 = b + 1 + i, b + 1 + (i + 1) % seg
                    if sign > 0:
                        part["t"].append((b, i1, i2))
                    else:
                        part["t"].append((b, i2, i1))

    def fix_winding(self):
        """Dreht Dreiecke um, deren Flaechennormale gegen die Vertexnormale zeigt."""
        for part in self.parts.values():
            fixed = []
            for (a, b, c) in part["t"]:
                pa, pb, pc = part["v"][a][0], part["v"][b][0], part["v"][c][0]
                fn = cross(sub(pb, pa), sub(pc, pa))
                vn = add(add(part["v"][a][1], part["v"][b][1]), part["v"][c][1])
                if sum(fn[i] * vn[i] for i in range(3)) < 0:
                    fixed.append((a, c, b))
                else:
                    fixed.append((a, b, c))
            part["t"] = fixed

    def add_part(self, data, mirror_x=False):
        """Fertige Dreiecke aus blender_model.py anhaengen (Normalen kommen aus Blender)."""
        for mat, src in data.items():
            part = self._part(mat)
            base = len(part["v"])
            for p, n, uv in src["v"]:
                if mirror_x:
                    p, n = (-p[0], p[1], p[2]), (-n[0], n[1], n[2])
                part["v"].append((tuple(p), tuple(n), tuple(uv)))
            for a, b, c in src["t"]:
                # Spiegeln dreht die Umlaufrichtung um
                part["t"].append((base + a, base + c, base + b) if mirror_x else (base + a, base + b, base + c))

    def translate(self, d):
        for part in self.parts.values():
            part["v"] = [(add(p, d), n, uv) for p, n, uv in part["v"]]

    def merge(self, other):
        for mat, src in other.parts.items():
            part = self._part(mat)
            base = len(part["v"])
            part["v"].extend(src["v"])
            part["t"].extend((a + base, b + base, c + base) for a, b, c in src["t"])

    def empty(self):
        return not self.parts


# ---------------------------------------------------------------- Szenegraph
class Node:
    def __init__(self, name, kind="TG", t=(0, 0, 0), r=(0, 0, 0), mesh=None, attrs=None, mapping=True):
        self.name = name
        self.kind = kind          # TG | Shape | Camera
        self.t = t
        self.r = r
        self.mesh = mesh
        self.attrs = attrs or {}
        self.children = []
        self.mapping = mapping

    def add(self, child):
        self.children.append(child)
        return child


def fmt(v):
    return " ".join(f"{x:.4f}".rstrip("0").rstrip(".") if abs(x) > 1e-9 else "0" for x in v)


COLLISION_VEHICLE = {"collisionFilterGroup": "0x10004", "collisionFilterMask": "0xfe3ffb83"}


def collision_node(name, center, size, root=False, t=(0, 0, 0)):
    m = Mesh()
    m.box("collision", center, size)
    attrs = {"collision": "true", "nonRenderable": "true", "castsShadows": "false", "receiveShadows": "false",
             "density": "1"}
    attrs.update(COLLISION_VEHICLE)
    if root:
        attrs.update({"dynamic": "true", "compound": "true", "solverIterationCount": "20"})
    else:
        attrs["compoundChild"] = "true"
    return Node(name, "Shape", t=t, mesh=m, attrs=attrs)


# ================================================================ MODELL
# Masse: Radstand 2,40 m, Breite 2,14 m, Hoehe 2,83 m (Wikibooks), Rest aus Fotos geschaetzt.
# MIT blender_model.py ABGLEICHEN (dort stehen dieselben Werte).
WHEEL_R = 0.66
WHEEL_W = 0.43
TRACK_X = 0.85
AXLE_F = 1.20
AXLE_R = -1.20
# Kabine + Innenraum werden in alten Koordinaten gebaut und dann verschoben (mittig zwischen die Achsen,
# Boden ueber die Raeder). Das Dach liegt 0,12 m tiefer als im ersten Stand.
CAB_SHIFT = (0.0, 0.10, 0.20)
ROOF_IN = 2.79           # Dachrahmen-Mitte vor dem Verschieben (Welt: 2.89, wie in blender_model.py; +15 cm 2026-12-01)
DECK_Y = 1.50          # MIT blender_model.py ABGLEICHEN

root = collision_node("mbtrac900_main_component1", (0, 1.10, 0.35), (0.95, 0.90, 3.70), root=True)

# ---------------- Sichtbarer Rahmen + Haube + Kabine (statisch)
body = Mesh()
# Rahmen, Haube, Grill, Achsen, Kaefig, Auspuff, Luftfilter, Spiegel, Leuchten, Plattform: blender_model.py
body_world = body
body = Mesh()            # ab hier: Kabine + Innenraum (alte Koordinaten, wird unten verschoben)
# ---------------- Kabine (hohl, damit die Innenkamera etwas sieht)
# Aussenmasse wie vorher: X +-0.85, Z 0.50 .. -0.90, Boden 1.10, Dach 2.73.
CAB_FLOOR = 1.10
CAB_BELT = 1.80          # Bruestung: darueber Glas (Foto: grosse Scheiben)
CAB_ZF, CAB_ZR = 0.50, -0.90
CAB_X = 0.85
WALL = 0.03
cab_zc = (CAB_ZF + CAB_ZR) / 2
cab_len = CAB_ZF - CAB_ZR
lower_h = CAB_BELT - CAB_FLOOR
lower_yc = (CAB_BELT + CAB_FLOOR) / 2
# Wandbleche, Bruestungsleiste, Eckpfosten und Ueberrollbuegel kommen aus Blender (gerundete Ecken).
body.box("yellow", (0, CAB_FLOOR - 0.03, cab_zc), (2 * CAB_X - 0.05, 0.06, cab_len - 0.05))   # Kabinenboden
# Tuerfugen (Tueren beidseitig, einteilig mit Kurbelscheibe), Griffe aussen
for s in (1, -1):
    for z in (0.33 - 0.20, -0.50 - 0.20):      # Tuerfugen (Welt 0.33 / -0.50), ueber die ganze Hoehe
        body.box("black", (s * (CAB_X + 0.004), (CAB_FLOOR + ROOF_IN) / 2, z), (0.008, ROOF_IN - CAB_FLOOR - 0.10, 0.012))
# Kabine oben: Pfosten, Dach, Scheiben
up_h = ROOF_IN - CAB_BELT
up_yc = (ROOF_IN + CAB_BELT) / 2
body.box("glass", (0, up_yc, 0.47), (1.50, up_h, 0.02))
body.box("glass", (0, up_yc, -0.87), (1.50, up_h, 0.02))
for s in (1, -1):     # geteilt wie Fotos, MIT blender_model.py WIN_F/WIN_D ABGLEICHEN (dort Welt-z)
    body.box("glass", (s * 0.84, up_yc, 0.48 - 0.20), (0.02, up_h, 0.26))
    body.box("glass", (s * 0.84, up_yc, -0.12 - 0.20), (0.02, up_h, 0.62))
# Schutzgitter vor der Heckscheibe (Foto: Drahtgitter mit quadratischen Maschen im Rahmen)
GRID_Z = CAB_ZR - 0.05
gx0, gx1, gy0, gy1 = -0.74, 0.74, CAB_BELT + 0.04, ROOF_IN - 0.06
for x in (gx0, gx1):
    body.box("galv", (x, (gy0 + gy1) / 2, GRID_Z), (0.035, gy1 - gy0 + 0.035, 0.035))
for y in (gy0, gy1):
    body.box("galv", (0, y, GRID_Z), (gx1 - gx0 + 0.035, 0.035, 0.035))
for i in range(1, 22):                                                   # senkrechte Draehte
    x = gx0 + (gx1 - gx0) * i / 22
    body.box("black", (x, (gy0 + gy1) / 2, GRID_Z - 0.006), (0.007, gy1 - gy0, 0.007))
for i in range(1, 11):                                                   # waagrechte Draehte
    y = gy0 + (gy1 - gy0) * i / 11
    body.box("black", (0, y, GRID_Z + 0.002), (gx1 - gx0, 0.007, 0.007))
for x in (gx0, gx1):                                                     # Halter zur Kabine
    for y in (gy0 + 0.05, gy1 - 0.05):
        body.box("galv", (x, y, (GRID_Z + CAB_ZR) / 2), (0.03, 0.03, 0.06))
# ================================================================ INNENRAUM
# Quellen (Recherche 2026-11-29, siehe README "Innenraum"):
#  - de.wikipedia "MB-trac", Kap. Kabine: Seitenschalterkabine (440 ab 1982): Seitenkonsole rechts
#    hochgesetzt mit Hydraulik-Steuergeraeten, Handbrems- und Allradventil; lange, nach rechts
#    versetzte Schalthebel fuers Fahrgetriebe; links neben dem Fahrersitz kurze Zapfwellenhebel;
#    Tueren einteilig mit Kurbelscheibe; breite Heckscheibe. Innenfarbe "Brasil" (DB 8316).
#  - southernstar.ie (MB-trac 800): Beifahrersitz links, grosses Lenkrad dominiert das Armaturenbrett,
#    drei steile Stufen.
#  - Foren (trac-technik.de): Armaturenbrett mit Kombiinstrument, Kippschaltern, Blinkerhebel an der
#    Lenksaeule, Zapfwellenventil im Armaturenbrett.
# NICHT belegt (geschaetzt): genaue Form des Armaturenbretts, Anzahl/Lage der Instrumente, Sitzform,
# Pedalanordnung, Masse im Innenraum.
FL = CAB_FLOOR + 0.02                      # Oberkante Bodenmatte
body.box("floorMat", (0, CAB_FLOOR + 0.01, cab_zc), (1.62, 0.02, 1.32))        # Bodenmatte grau
for i in range(13):                                                             # Noppen als flache Rippen
    body.box("floorMat", (0, FL + 0.003, cab_zc - 0.60 + i * 0.10), (1.56, 0.006, 0.02))
# Waende innen in Wagenfarbe lackiert (Fotos: kein brauner Bezug), Rueckwand unten dunkel
for s in (1, -1):
    body.box("yellow", (s * 0.815, lower_yc + 0.01, cab_zc), (0.01, lower_h - 0.04, 1.30))
    body.box("galv", (s * 0.80, 1.70, -0.58), (0.02, 0.03, 0.12))               # Tuergriff innen (hinten)
    body.box("black", (s * 0.80, 1.55, 0.05), (0.03, 0.05, 0.05))               # Fensterkurbel-Nabe
    body.box("black", (s * 0.79, 1.53, 0.10), (0.02, 0.02, 0.10))               # Kurbelarm
body.box("rubber", (0, lower_yc + 0.01, CAB_ZR + WALL + 0.01), (1.62, lower_h - 0.04, 0.01))
body.box("headliner", (0, ROOF_IN - 0.045, -0.20), (1.62, 0.01, 1.32))
body.box("galv", (0, ROOF_IN - 0.05, -0.30), (0.70, 0.01, 0.62))                          # Rahmen Dachluke
body.box("black", (0.45, ROOF_IN - 0.07, 0.30), (0.25, 0.04, 0.10))                       # Innenleuchte
# Bruestung vorne unter der Frontscheibe (Wagenfarbe) mit schwarzem Haltegriff links (Foto MB-trac 1000)
body.box("yellow", (0, CAB_BELT - 0.01, 0.44), (1.62, 0.04, 0.08))
body.cyl("black", (0.62, CAB_BELT + 0.035, 0.40), (0.30, CAB_BELT + 0.035, 0.40), 0.014, 8)
for x in (0.62, 0.30):
    body.box("black", (x, CAB_BELT + 0.015, 0.40), (0.025, 0.04, 0.025))

# --- Armaturentafel (Fotos 2026-12-03: Werksfoto Mercedes-Benz MB-trac, Fahrerplatz MB-trac 900 turbo und 1000):
# schmale, schokobraune Tafel MITTIG auf der Lenksaeulen-Konsole, zum Fahrer geneigt (kein Brett ueber die ganze
# Breite). Oben schwarzer Kontrollleuchten-Streifen, rechts grosser Drehzahlmesser mit Tacho-Skala, links daneben
# Kombiinstrument (Tank/Temperatur), ganz links km/h-Tabelle, unten Wippschalter + rote Warnblinktaste,
# rechts unten Zuendschloss, links aussen Handgas mit gruenem Knauf. Masse GESCHAETZT.
DASH_Z = 0.375                                                                  # (Pedale, Lenksaeule)
PANEL_C, PANEL_TILT, PANEL_W, PANEL_H = (0.0, 1.88, 0.29), 38, 0.74, 0.34
panel_m = rot_matrix(PANEL_TILT, 0, 0)


def on_panel(x, y, dz=0.0):
    """Punkt auf der Fahrerseite der Armaturentafel (lokal x links, y oben, dz = Abstand davor)."""
    return add(PANEL_C, apply(panel_m, (x, y, -0.045 - dz)))


body.box("brasil", PANEL_C, (PANEL_W, PANEL_H, 0.09), rot=(PANEL_TILT, 0, 0))
body.box("brasil", on_panel(0, PANEL_H / 2 - 0.01, 0.02), (PANEL_W + 0.02, 0.025, 0.05), rot=(PANEL_TILT, 0, 0))  # Wulst oben
body.box("brasil", on_panel(0, -PANEL_H / 2 + 0.01, 0.025), (PANEL_W + 0.02, 0.03, 0.06), rot=(PANEL_TILT, 0, 0))  # Kante unten
# Konsole unter der Tafel bis zum Boden (Lenksaeule, Pedallager), vorne schmaler
body.box("brasil", (0, (FL + 1.76) / 2, 0.31), (0.36, 1.76 - FL, 0.24))
body.box("brasil", (0, FL + 0.06, 0.25), (0.46, 0.12, 0.40))                    # Fuss der Konsole
# Kontrollleuchten-Streifen
body.box("black", on_panel(0.02, 0.13, 0.002), (0.64, 0.05, 0.006), rot=(PANEL_TILT, 0, 0))
for i in range(13):
    mat = {4: "lightGreen", 8: "lightOrange", 10: "lightRed"}.get(i, "rubber")
    body.box(mat, on_panel(0.30 - i * 0.048, 0.13, 0.006), (0.022, 0.016, 0.004), rot=(PANEL_TILT, 0, 0))


def gauge(x, y, r, ticks, needle_deg):
    body.cyl("black", on_panel(x, y, 0.0), on_panel(x, y, 0.014), r + 0.012, 24)       # Ring
    body.cyl("gauge", on_panel(x, y, 0.004), on_panel(x, y, 0.016), r, 24)             # Skala hell
    body.cyl("black", on_panel(x, y, 0.010), on_panel(x, y, 0.018), r - 0.016, 24)     # Zifferblatt schwarz
    for k in range(ticks):                                                             # Teilstriche
        a = math.radians(225 - k * 270 / (ticks - 1))
        p0 = on_panel(x + math.cos(a) * (r - 0.030), y + math.sin(a) * (r - 0.030), 0.019)
        p1 = on_panel(x + math.cos(a) * (r - 0.019), y + math.sin(a) * (r - 0.019), 0.019)
        body.cyl("gauge", p0, p1, 0.0022, 4, caps=False)
    a = math.radians(needle_deg)
    body.cyl("lightOrange", on_panel(x, y, 0.021), on_panel(x + math.cos(a) * (r - 0.02), y + math.sin(a) * (r - 0.02), 0.021),
             0.0028, 4)
    body.cyl("black", on_panel(x, y, 0.019), on_panel(x, y, 0.026), 0.008, 8)          # Zeigernabe


gauge(-0.17, 0.005, 0.088, 11, 120)      # Drehzahlmesser mit Tacho-Skala (rechts)
gauge(0.035, 0.005, 0.072, 9, 70)        # Kombiinstrument Tank/Temperatur
# km/h-Tabelle (heller Aufkleber mit Linien) links
body.box("gauge", on_panel(0.235, 0.0, 0.003), (0.15, 0.17, 0.004), rot=(PANEL_TILT, 0, 0))
for k in range(6):
    body.box("black", on_panel(0.235, -0.06 + k * 0.026, 0.0055), (0.13, 0.003, 0.002), rot=(PANEL_TILT, 0, 0))
for dx in (-0.02, 0.025):
    body.box("black", on_panel(0.235 + dx, -0.005, 0.0055), (0.003, 0.15, 0.002), rot=(PANEL_TILT, 0, 0))
# Wippschalter unten links, rote Warnblinktaste
for k in range(4):
    x = 0.30 - k * 0.05
    body.box("black", on_panel(x, -0.122, 0.004), (0.042, 0.058, 0.008), rot=(PANEL_TILT, 0, 0))
    body.box("rubber", on_panel(x, -0.115, 0.012), (0.03, 0.03, 0.012), rot=(PANEL_TILT + 12, 0, 0))
    body.box("lightGreen", on_panel(x, -0.138, 0.009), (0.012, 0.005, 0.003), rot=(PANEL_TILT, 0, 0))
body.box("lightRed", on_panel(0.06, -0.12, 0.010), (0.04, 0.04, 0.02), rot=(PANEL_TILT, 0, 0))
# Zuendschloss mit Schluessel rechts unten
body.cyl("galv", on_panel(-0.29, -0.11, 0.0), on_panel(-0.29, -0.11, 0.012), 0.020, 12)
body.cyl("black", on_panel(-0.29, -0.11, 0.012), on_panel(-0.29, -0.11, 0.045), 0.006, 6)
body.box("black", on_panel(-0.29, -0.11, 0.05), (0.03, 0.012, 0.012), rot=(PANEL_TILT, 0, 0))
# Handgas links aussen an der Tafel: Konsole mit Hebel und gruenem Knauf
body.box("brasil", on_panel(0.42, -0.04, -0.02), (0.10, 0.22, 0.10), rot=(PANEL_TILT, 0, 0))
hg = on_panel(0.42, -0.06, 0.03)
body.cyl("black", hg, add(hg, (0.0, 0.10, -0.05)), 0.009, 6)
body.cyl("lightGreen", add(hg, (0.0, 0.10, -0.05)), add(hg, (0.0, 0.14, -0.065)), 0.020, 10)
# Zapfwellenventil (roter Knopf) und Wendeschalthebel rechts neben der Tafel
body.cyl("red", on_panel(-0.42, 0.0, -0.03), on_panel(-0.42, 0.0, 0.03), 0.022, 10)
wl = on_panel(-0.40, 0.08, 0.0)
body.cyl("black", wl, add(wl, (-0.06, 0.16, -0.05)), 0.010, 6)
body.cyl("black", add(wl, (-0.06, 0.16, -0.05)), add(wl, (-0.075, 0.22, -0.07)), 0.022, 10)

# --- Lenksaeule (fest) mit Faltenbalg und Hebeln; das Lenkrad selbst ist ein eigener Knoten -------------
STEER_C = (0, 1.92, 0.04)
STEER_R = -32
steer_axis = apply(rot_matrix(STEER_R, 0, 0), (0, 1, 0))
body.cyl("black", add(STEER_C, scale(steer_axis, -0.55)), add(STEER_C, scale(steer_axis, -0.06)), 0.045, 12)
body.cyl("rubber", add(STEER_C, scale(steer_axis, -0.30)), add(STEER_C, scale(steer_axis, -0.10)), 0.06, 12)  # Faltenbalg
blinker_base = add(STEER_C, scale(steer_axis, -0.12))
body.cyl("black", blinker_base, add(blinker_base, (0.17, 0.0, -0.02)), 0.008, 6)    # Blinkerhebel links
body.cyl("black", add(blinker_base, (0.17, 0.0, -0.02)), add(blinker_base, (0.20, 0.0, -0.025)), 0.014, 8)
body.cyl("black", blinker_base, add(blinker_base, (-0.15, 0.03, -0.02)), 0.008, 6)  # Lichthebel rechts
body.cyl("black", add(blinker_base, (-0.15, 0.03, -0.02)), add(blinker_base, (-0.18, 0.035, -0.025)), 0.014, 8)

# --- Pedale: Kupplung links, Bremse + Gaspedal rechts der Konsole (Fotos), Riffelblech-Auflagen ---------
for x, w, mat in ((0.25, 0.10, "rubber"), (-0.24, 0.08, "rubber"), (-0.36, 0.07, "galv")):
    body.cyl("black", (x, FL + 0.38, 0.27), (x, FL + 0.10, 0.16), 0.012, 6)
    body.box(mat, (x, FL + 0.10, 0.15), (w, 0.02, 0.12), rot=(-55, 0, 0))
    if mat == "rubber":
        for k in range(4):
            body.box("black", add((x, FL + 0.10, 0.15), apply(rot_matrix(-55, 0, 0), (0, 0.012, -0.045 + k * 0.03))),
                     (w - 0.01, 0.006, 0.008), rot=(-55, 0, 0))
# --- Fahrersitz (mittig) auf Schwingsitz-Unterbau ---------------------------------------------
SEAT_Z = -0.40
body.box("black", (0, FL + 0.17, SEAT_Z), (0.36, 0.34, 0.36))                   # Unterbau/Federung
body.box("galv", (0, FL + 0.17, SEAT_Z + 0.185), (0.30, 0.20, 0.01))            # Faltenbalg (vereinfacht)
body.box("seat", (0, FL + 0.40, SEAT_Z), (0.50, 0.12, 0.48))                    # Sitzkissen
body.box("seat", (0, FL + 0.74, SEAT_Z - 0.25), (0.48, 0.58, 0.10), rot=(-10, 0, 0))   # Lehne
body.box("seat", (0, FL + 1.10, SEAT_Z - 0.30), (0.26, 0.14, 0.08), rot=(-10, 0, 0))   # Kopfstuetze
for s_ in (1, -1):                                                              # Seitenwangen (Fotos)
    body.box("seat", (s_ * 0.22, FL + 0.47, SEAT_Z + 0.02), (0.07, 0.06, 0.44))
    body.box("seat", (s_ * 0.21, FL + 0.74, SEAT_Z - 0.21), (0.07, 0.50, 0.09), rot=(-10, 0, 0))
body.box("black", (0, FL + 0.33, SEAT_Z), (0.46, 0.04, 0.44))                    # Sitzschale
for s in (1, -1):
    body.box("seat", (s * 0.27, FL + 0.52, SEAT_Z - 0.10), (0.05, 0.05, 0.30))  # Armlehnen

# --- Beifahrersitz links (laut southernstar.ie) -----------------------------------------------
PS_X = 0.58
body.box("black", (PS_X, FL + 0.18, -0.45), (0.30, 0.36, 0.34))
body.box("seat", (PS_X, FL + 0.41, -0.45), (0.36, 0.10, 0.38))
body.box("seat", (PS_X, FL + 0.72, -0.68), (0.36, 0.52, 0.08), rot=(-8, 0, 0))

# --- Links neben dem Fahrersitz: kurze Zapfwellenhebel ---------------------------------------
for i, z in enumerate((-0.25, -0.38)):
    body.cyl("galv", (0.29, FL + 0.05, z), (0.30, FL + 0.38, z - 0.04), 0.011, 6)
    body.cyl("red" if i == 0 else "yellow", (0.30, FL + 0.38, z - 0.04), (0.30, FL + 0.43, z - 0.045), 0.022, 10)
body.box("brasil", (0.29, FL + 0.03, -0.32), (0.14, 0.06, 0.30))                # Kulisse

# --- Rechts: Getriebeabdeckung + lange, nach rechts versetzte Schalthebel ---------------------
body.box("brasil", (-0.32, FL + 0.06, -0.10), (0.30, 0.12, 0.44))
for x, z, top in ((-0.30, -0.02, 0.78), (-0.38, -0.12, 0.70)):                  # Gang + Gruppe/Wende
    tip = (x - 0.03, FL + top, z - 0.12)
    body.cyl("galv", (x, FL + 0.12, z), tip, 0.012, 6)
    body.cyl("black", tip, add(tip, (0, 0.05, 0)), 0.03, 10)

# --- Seitenkonsole rechts, hochgesetzt: Hydraulik-Steuergeraete, Handbremse, Allradventil -----
CON_X, CON_Z = -0.64, -0.35
body.box("brasil", (CON_X, (FL + 1.68) / 2, CON_Z), (0.30, 1.68 - FL, 0.85))
body.box("black", (CON_X, 1.69, CON_Z), (0.30, 0.02, 0.85))
for i in range(4):                                                              # Steuergeraete
    z = CON_Z + 0.25 - i * 0.09
    body.cyl("galv", (CON_X + 0.04, 1.70, z), (CON_X + 0.06, 1.92, z - 0.03), 0.010, 6)
    body.cyl("black" if i < 2 else "red", (CON_X + 0.06, 1.92, z - 0.03), (CON_X + 0.06, 1.96, z - 0.03), 0.022, 10)
body.cyl("galv", (CON_X + 0.02, 1.70, CON_Z - 0.20), (CON_X + 0.05, 1.86, CON_Z - 0.14), 0.014, 6)  # Handbremse
body.box("red", (CON_X + 0.05, 1.875, CON_Z - 0.135), (0.035, 0.03, 0.08))
body.cyl("lightGreen", (CON_X - 0.06, 1.70, CON_Z - 0.30), (CON_X - 0.06, 1.74, CON_Z - 0.30), 0.025, 10)  # Allradventil

# --- Innenspiegel / Heizungsgeblaese unterm Dach vorne --------------------------------------
body.box("brasil", (0, ROOF_IN - 0.12, 0.34), (1.00, 0.14, 0.18))
for x in (-0.3, 0, 0.3):
    body.box("rubber", (x, ROOF_IN - 0.185, 0.30), (0.20, 0.01, 0.06))
body.fix_winding()
body.translate(CAB_SHIFT)
cab_mesh = body
body = body_world
body.fix_winding()
body.merge(cab_mesh)
body.add_part(BLENDER["body"])

visual = root.add(Node("mbtrac900_vis", "Shape", mesh=body, attrs={"castsShadows": "true", "receiveShadows": "true",
                                                                    "clipDistance": "300"}))

# ---------------- Kollisionen (Compound-Kinder)
root.add(collision_node("collisionCab", (0, 2.05, 0.0), (1.75, 1.70, 1.45)))
root.add(collision_node("collisionHood", (0, 1.42, 1.31), (0.90, 0.86, 1.22)))   # Haube bis 1,85 m
# Deck geteilt: unten nur zwischen den Hinterraedern (Innenkante x = 0,635), aussen erst ueber dem Reifen (Oberkante 1,32 m)
root.add(collision_node("collisionDeck", (0, DECK_Y - 0.15, -1.36), (1.22, 0.30, 1.28)))
root.add(collision_node("collisionDeckTop", (0, DECK_Y - 0.06, -1.36), (2.04, 0.12, 1.28)))
root.add(collision_node("collisionCage", (0, 3.12, 0.0), (2.0, 0.10, 1.70)))
root.add(collision_node("collisionWinch", (0, 1.60, -0.99), (0.90, 0.50, 0.48)))

# ---------------- Tankpunkt (exactFillRootNode)
fm = Mesh()
fm.box("collision", (0, 0, 0), (0.4, 0.4, 0.6))
root.add(Node("exactFillRootNodeFuel", "Shape", t=(0.73, 0.88, 0.0), mesh=fm, attrs={
    "collision": "true", "compoundChild": "true", "nonRenderable": "true", "castsShadows": "false",
    "receiveShadows": "false", "collisionFilterGroup": "0x40000000", "collisionFilterMask": "0x20000000",
    "density": "0.0001"}))


# ---------------- Raeder
def wheel_mesh(is_left):
    """Rad aus Blender (links modelliert, rechts gespiegelt)."""
    m = Mesh()
    m.add_part(BLENDER["wheel"], mirror_x=not is_left)
    return m


def wheel_mesh_primitive(is_left):
    """Alter Stand aus Grundformen (nur noch als Referenz)."""
    m = Mesh()
    hw = WHEEL_W / 2
    m.cyl("tire", (hw, 0, 0), (-hw, 0, 0), WHEEL_R - 0.03, 28)
    # Stollen (Forstreifen)
    n = 22
    for i in range(n):
        ang = 360.0 * i / n
        rad = math.radians(ang)
        c = (0, math.sin(rad) * (WHEEL_R - 0.015), math.cos(rad) * (WHEEL_R - 0.015))
        off = hw * 0.45 * (1 if i % 2 else -1)
        m.box("tire", (off, c[1], c[2]), (WHEEL_W * 0.5, 0.05, 0.11), rot=(-ang, 0, 25 if i % 2 else -25))
    # Felge rot (beidseitig sichtbar), Nabe schwarz
    out = 1 if is_left else -1
    m.cyl("red", (out * (hw + 0.005), 0, 0), (-out * (hw - 0.05), 0, 0), 0.50, 24)
    m.cyl("black", (out * (hw + 0.02), 0, 0), (out * (hw - 0.05), 0, 0), 0.20, 16)
    m.cyl("black", (-out * (hw + 0.005), 0, 0), (-out * (hw - 0.05), 0, 0), 0.30, 16)
    m.fix_winding()
    return m


WHEELS = [("wheelFrontLeft", TRACK_X, AXLE_F, True), ("wheelFrontRight", -TRACK_X, AXLE_F, False),
          ("wheelBackLeft", TRACK_X, AXLE_R, True), ("wheelBackRight", -TRACK_X, AXLE_R, False)]
for name, x, z, left in WHEELS:
    repr_node = root.add(Node(name, t=(x, WHEEL_R, z)))
    repr_node.add(Node(name + "Vis", "Shape", mesh=wheel_mesh(left), attrs={"castsShadows": "true",
                                                                              "receiveShadows": "true"}))
    hub_m = Mesh()
    hub_m.add_part(BLENDER["hub"], mirror_x=not left)
    repr_node.add(Node(name + "Hub", "Shape", mesh=hub_m, attrs={"castsShadows": "true", "receiveShadows": "true"},
                       mapping=False))

# ---------------- Lenkrad
# Grosses Lenkrad (r 0.22): Kranz aus Segmenten, 3 Speichen, Nabe. Drehachse = lokale Y-Achse
# (wie im ersten Stand; im Spiel pruefen, ob es sich um die richtige Achse dreht).
sw = Mesh()
RIM_R, RIM_T, NSEG = 0.225, 0.019, 32
for i in range(NSEG):
    a0, a1 = 2 * math.pi * i / NSEG, 2 * math.pi * (i + 1) / NSEG
    sw.cyl("black", (math.cos(a0) * RIM_R, 0, math.sin(a0) * RIM_R),
           (math.cos(a1) * RIM_R, 0, math.sin(a1) * RIM_R), RIM_T, 10)
# 3 schwarze Speichen: zwei schraeg nach oben, eine nach unten (Fotos); Nabe mit Mercedes-Stern
for ang in (28, 152, 270):
    a = math.radians(ang)
    sw.cyl("black", (math.cos(a) * 0.05, 0.02, math.sin(a) * 0.05), (math.cos(a) * (RIM_R - 0.01), 0, math.sin(a) * (RIM_R - 0.01)),
           0.014, 8)
sw.cyl("black", (0, -0.03, 0), (0, 0.035, 0), 0.062, 20)
sw.cyl("galv", (0, 0.035, 0), (0, 0.040, 0), 0.042, 20)
sw.cyl("black", (0, 0.040, 0), (0, 0.043, 0), 0.036, 20)
for ang in (90, 210, 330):                                                     # Stern
    a = math.radians(ang)
    sw.cyl("galv", (0, 0.044, 0), (math.cos(a) * 0.034, 0.044, math.sin(a) * 0.034), 0.004, 4)
sw.cyl("black", (0.16, 0.0, 0.12), (0.16, 0.07, 0.12), 0.018, 10)                # Lenkknauf
sw.fix_winding()
steer_base = root.add(Node("steeringBase", t=add(STEER_C, CAB_SHIFT), r=(STEER_R, 0, 0)))
steer_base.add(Node("steeringWheel", "Shape", mesh=sw, attrs={"castsShadows": "true", "receiveShadows": "true"}))

# ---------------- Fahrer, Kameras, Ausstieg
# playerSkin auf Hoehe Sitzflaeche (Annahme, im Spiel pruefen)
root.add(Node("playerSkin", t=add((0, FL + 0.44, SEAT_Z - 0.02), CAB_SHIFT)))
root.add(Node("exitPoint", t=(1.60, 0.10, 0.10)))
root.add(Node("indoorCamera", "Camera", t=add((0, FL + 1.22, SEAT_Z - 0.06), CAB_SHIFT), r=(0, 180, 0),
              attrs={"fov": "60", "nearClip": "0.1", "farClip": "5000"}))
oct_ = root.add(Node("outdoorCameraTarget", t=(0, 1.8, 0.0)))
oct_.add(Node("outdoorCamera", "Camera", t=(0, 0, 9.0), r=(-19, 180, 0),
              attrs={"fov": "60", "nearClip": "0.3", "farClip": "5000"}))
for i, p in enumerate([(0, 3.20, 0.0), (0, 1.8, 2.1), (0, 1.8, -2.1)]):
    root.add(Node(f"cameraRaycastNode{i + 1}", t=p))

# ---------------- Licht-Anbaupunkte (Basisspiel-Leuchten)
for s, side in ((1, "left"), (-1, "right")):
    root.add(Node(f"frontLight_{side}", t=(s * 0.66, 3.09, 0.76)))   # Fotos: keine Grill-Scheinwerfer, Licht aus den Dachlampen
    root.add(Node(f"rearLight_{side}", t=(s * 0.95, 1.80, -0.90), r=(0, 180, 0)))   # hintere Kaefigpfosten
    root.add(Node(f"workLightFront_{side}", t=(s * 0.66, 3.09, 0.73)))   # runde Lampen Dachecken
    root.add(Node(f"workLightBack_{side}", t=(s * 0.66, 3.09, -0.73), r=(0, 180, 0)))
root.add(Node("beaconLight", t=(0.55, 3.05, -0.30)))

# ---------------- Abgas
root.add(Node("exhaustParticle", t=(0.28, 3.01, 1.32), r=(90, 0, 0)))   # Muendung nach vorn (+Z), MIT blender_model.py EX_*

# ---------------- Anbaupunkte
ajb_rot = root.add(Node("attacherJointBackRot", t=(0, 0.78, -2.10)))
ajb_rot.add(Node("attacherJointBack", t=(0, -0.12, -0.45), r=(0, 180, 0)))
root.add(Node("trailerAttacherJointBack", t=(0, 0.72, -2.26), r=(0, 180, 0)))
root.add(Node("ptoBack", t=(0, 0.62, -2.15), r=(0, 180, 0)))

# ---------------- Rueckeschild hinten (beweglich)
blade_m = Mesh()
blade_m.add_part(BLENDER["rearBlade"])
BLADE_Z = -2.25          # Platte des Rueckeschilds (Welt-Z), MIT blender_model.py ABGLEICHEN
# Rueckeschild: Hoehe des Knotens 0,95 = Schild auf dem Boden, 1,40 = ganz oben. transMin/transMax/startTrans in der
# XML sind ABSOLUTE Knoten-Translationen (Cylindered: curTrans[axis] = startTrans), kein Versatz!
BLADE_Y0, BLADE_LIFT, BLADE_START = 0.95, 0.45, 0.40
blade = root.add(Node("rearBlade", t=(0, BLADE_Y0 + BLADE_START, BLADE_Z)))   # Grundstellung = Transportstellung
blade.add(Node("rearBladeVis", "Shape", mesh=blade_m, attrs={"castsShadows": "true", "receiveShadows": "true"}))
blade.add(collision_node("collisionRearBlade", (0, -0.50, 0.02), (2.05, 0.80, 0.12)))
blade.add(collision_node("collisionRearBladeShelf", (0, -0.88, -0.25), (2.05, 0.04, 0.50)))   # Bodenplatte (blender_model.py SHELF_D)

# Windenseil Einlauf (fest, Plattform-Hinterkante) -> Seilrolle am Schild: eigenes Seilstueck, das per movingPart
# (scaleZ) auf die Rolle ausgerichtet und in der Laenge gestreckt wird, damit das Seil beim Heben/Senken nicht abreisst.
# MIT blender_model.py ABGLEICHEN: PX0, GY, GZ_ (Einlauf) und RLY/RLZ (Rolle, Seil beginnt oben vorn an der Rolle).
ROPE_X, ROPE_IN = 0.58, (DECK_Y - 0.02, -1.99 - 0.04)          # Einlauf-Austritt (Welt y, z)
ROPE_REF = (-0.12 + 0.16 + 0.10, 0.10 + 0.02)                    # Seilanfang an der Rolle (Schild y, z)
ROPE_SPANS = []
for _s, _side in ((1, "Left"), (-1, "Right")):
    _dy = BLADE_Y0 + BLADE_START + ROPE_REF[0] - ROPE_IN[0]
    _dz = BLADE_Z + ROPE_REF[1] - ROPE_IN[1]
    _len = math.hypot(_dy, _dz)
    _rm = Mesh()
    _rm.cyl("black", (0, 0, 0), (0, 0, _len), 0.009, 8)
    _span = root.add(Node(f"ropeSpan{_side}", t=(_s * ROPE_X, *ROPE_IN), r=(math.degrees(math.atan2(-_dy, _dz)), 0, 0)))
    _span.add(Node(f"ropeSpan{_side}Vis", "Shape", mesh=_rm, attrs={"castsShadows": "true", "receiveShadows": "true"}))
    _span.add(Node(f"ropeSpan{_side}End", t=(0, 0, _len)))
    blade.add(Node(f"ropeSpan{_side}Ref", t=(_s * ROPE_X, *ROPE_REF)))
    ROPE_SPANS.append(_side)

# ---------------- Forstkran hinten (beweglich)
# Grundstellung = Transportstellung (startRot in der XML) direkt in der i3d: auch ohne geladene movingTools
# (z. B. alter Spielstand) haengt das Polterschild ~0,4 m ueber dem Boden und der Kran liegt eingeklappt.
START_POSE = {"frontloaderArm": -12, "frontloaderTool": 12, "craneArm1": 40, "craneArm2": -130}
crane_rot = root.add(Node("craneRotY", t=(0, DECK_Y + 0.30, -1.55)))
def bl(name):
    m = Mesh()
    m.add_part(BLENDER[name])
    return m


SH = {"castsShadows": "true", "receiveShadows": "true"}
crane_rot.add(Node("craneColumnVis", "Shape", mesh=bl("craneColumn"), attrs=SH))
arm1 = crane_rot.add(Node("craneArm1", t=(0, 0.68, 0), r=(START_POSE["craneArm1"], 0, 0)))
arm1.add(Node("craneArm1Vis", "Shape", mesh=bl("craneArm1"), attrs=SH))
arm2 = arm1.add(Node("craneArm2", t=(0, 0, -2.22), r=(START_POSE["craneArm2"], 0, 0)))
arm2.add(Node("craneArm2Vis", "Shape", mesh=bl("craneArm2"), attrs=SH))
rotator = arm2.add(Node("craneRotator", t=(0, 0, -2.05)))
rotator.add(Node("craneRotatorVis", "Shape", mesh=bl("craneRotator"), attrs=SH))
claw_l = rotator.add(Node("craneClawLeft", t=(0, 0.38, -0.53)))
claw_l.add(Node("craneClawLeftVis", "Shape", mesh=bl("craneClawLeft"), attrs=SH))
claw_r = rotator.add(Node("craneClawRight", t=(0, -0.38, -0.53)))
claw_r.add(Node("craneClawRightVis", "Shape", mesh=bl("craneClawRight"), attrs=SH))

# ---------------- Beschriftung (Decals): Schrift als Alpha-Textur auf flachen Quads knapp vor der Oberflaeche.
# Lage nach Referenzfoto (Seitenansicht, Kabinenhoehe 1,69 m als Massstab). MIT blender_model.py ABGLEICHEN:
# rearPanel aussen x = CAB_X - 0.005 + 0.03 = 0.875, z -0.62..-0.42, y 1.90..2.89; Haube flach x = HOOD_X = 0.45.
# Schrift: Inter Bold (SIL OFL 1.1, liegt Blender bei); in die Textur gerastert, die Schriftdatei kommt nicht in den Mod.
DECAL_FONT = r"C:\Program Files\Blender Foundation\Blender 5.3\5.3\datafiles\fonts\Inter.woff2"
DECAL_INK = (22, 26, 14)                 # fast schwarz, leicht gruenlich wie auf dem Foto
# name: (Zeilen, Hoehe einer Zeile in m, kursiv)
DECAL_TEXTS = {
    "cabMB":  (["MERCEDES-BENZ"], 0.062, False),
    "hoodMB": (["MB trac", "900 turbo"], 0.066, True),
}


def make_decal_atlas():
    """Rendert alle Schriftzuege untereinander in ein RGBA-Bild (1024 breit) -> {name: (uv-Rechteck, Seitenverhaeltnis)}."""
    from PIL import Image, ImageDraw, ImageFont
    px = 96                                   # Pixel je Zeilenhoehe
    font = ImageFont.truetype(DECAL_FONT, px)
    font.set_variation_by_name("Bold")
    blocks = []
    for name, (lines, _, italic) in DECAL_TEXTS.items():
        w = max(int(font.getlength(t)) for t in lines) + 60
        im = Image.new("L", (w, px * len(lines) + 20), 0)
        d = ImageDraw.Draw(im)
        for i, t in enumerate(lines):
            d.text((30, 10 + i * px), t, font=font, fill=255)
        if italic:                            # Scherung ~12 Grad nach rechts
            sh = 0.21
            im = im.transform((w + int(sh * im.height), im.height), Image.AFFINE,
                              (1, sh, -sh * im.height, 0, 1, 0), Image.BICUBIC)
        im = im.crop(im.getbbox())
        blocks.append((name, im))
    W = 1024
    scale_ = min(1.0, (W - 8) / max(im.width for _, im in blocks))
    blocks = [(n, im.resize((int(im.width * scale_), int(im.height * scale_)), Image.LANCZOS)) for n, im in blocks]
    H = 1
    while H < sum(im.height + 8 for _, im in blocks):
        H *= 2
    atlas = Image.new("RGBA", (W, H), DECAL_INK + (0,))
    uv, y = {}, 4
    for name, im in blocks:
        layer = Image.new("RGBA", im.size, DECAL_INK + (255,))
        layer.putalpha(im)
        atlas.paste(layer, (4, y))
        # UV: v=1 ist die oberste Bildzeile (im Editor geprueft, wie Blender)
        uv[name] = ((4 / W, 1 - (y + im.height) / H, (4 + im.width) / W, 1 - y / H), im.width / im.height)
        y += im.height + 8
    return atlas, uv


DECAL_ATLAS, DECAL_UV = make_decal_atlas()
decal_m = Mesh()


def decal(name, center, u, n, length=None):
    """Schriftzug name mittig auf center; u = Leserichtung, n = Flaechennormale nach aussen."""
    (u0, v0, u1, v1), aspect = DECAL_UV[name]
    lines, line_h, _ = DECAL_TEXTS[name]
    h = line_h * len(lines) * 1.05
    L = length or h * aspect
    v = cross(n, u)                            # Buchstaben-"oben"; so zeigt die Quad-Normale nach aussen
    a, b = scale(u, L / 2), scale(v, h / 2)
    c = center
    decal_m.quad("decal", sub(sub(c, a), b), sub(add(c, a), b), add(add(c, a), b), add(sub(c, a), b),
                 uvs=((u0, v0), (u1, v0), (u1, v1), (u0, v1)))


for s in (1, -1):
    # "MERCEDES-BENZ" senkrecht am hinteren Seitenblech, von unten nach oben lesbar (Foto: y 1,95..2,73)
    decal("cabMB", (s * 0.879, 2.34, -0.52), (0, 1, 0), (s, 0, 0))
    # "MB trac / 900 turbo" an der Haubenseite, hinter dem Haubengriff (z 1,52..1,74 frei gelassen)
    decal("hoodMB", (s * 0.454, 1.68, 1.25), (0, 0, -s), (s, 0, 0))
root.add(Node("decalsVis", "Shape", mesh=decal_m, attrs={"castsShadows": "false", "receiveShadows": "true"}))

# ---------------- Dachluke zum Aufklappen (Scharnier vorn), MIT blender_model.py RH_*/HY/HZ ABGLEICHEN
roof_hatch = root.add(Node("roofHatch", t=(0, 2.89 + 0.12 + 0.03, -0.10 + 0.32)))
roof_hatch.add(Node("roofHatchVis", "Shape", mesh=bl("roofHatch"), attrs=SH))
# Gummirahmen + Scharnierboecke fest auf dem Dach; eigener Knoten fuer die Shop-Variante "ohne Dachluke"
root.add(Node("roofHatchBase", "Shape", mesh=bl("roofHatchBase"), attrs=SH))

# ---------------- Frontlader mit Polterschild (fest verbaut). MIT blender_model.py ABGLEICHEN.
FL_PIV, FL_X, FL_TOOL = (1.85, 0.85), 0.60, (-1.10, 1.50)
LOADER_X, LOADER_BASE, LOADER_REF = 0.525, (1.15, 1.00), (-0.40, 0.75)
TILT_BASE, TILT_REF = (-0.08, 0.62), (0.30, -0.08)
fl_arm = root.add(Node("frontloaderArm", t=(0, *FL_PIV), r=(START_POSE["frontloaderArm"], 0, 0)))
fl_arm.add(Node("frontloaderArmVis", "Shape", mesh=bl("frontloaderArm"), attrs=SH))
fl_tool = fl_arm.add(Node("frontloaderTool", t=(0, *FL_TOOL), r=(START_POSE["frontloaderTool"], 0, 0)))
fl_tool.add(Node("frontloaderToolVis", "Shape", mesh=bl("frontloaderTool"), attrs=SH))   # Aufnahmerahmen
fl_tool.add(Node("polterschildVis", "Shape", mesh=bl("polterschild"), attrs=SH))           # Schild (Shop-Variante)
# Frontlader-Konsole an der Haube (Shop-Variante "ohne Frontlader" blendet sie aus)
root.add(Node("loaderConsole", "Shape", mesh=bl("loaderConsole"), attrs=SH))
fl_tool.add(collision_node("collisionPolterschild", (0, -0.35, 0.235), (1.55, 0.70, 0.06)))
fl_tool.add(collision_node("collisionPolterschildLip", (0, -0.69, 0.32), (1.55, 0.03, 0.20)))

# ---------------- Hydraulikzylinder (cylindered/movingParts): Gehaeuse-Z zeigt auf den Referenzpunkt,
# die Kolbenstange (translatingPart) faehrt entlang Z. Anlenkpunkte (y, z) MIT blender_model.py ABGLEICHEN.
# Geometrie vorab durchgerechnet: Hub 0,79..1,22 m (Hubzylinder), 1,42..2,09 m (Knickzylinder, Arm2 bis -140 Grad).
LIFT_X, LIFT_BASE, LIFT_REF = 0.29, (0.14, 0.28), (-0.17, -0.55)   # Basis in craneRotY, Ref in craneArm1
KNUCKLE_BASE, KNUCKLE_REF = (0.30, -0.50), (0.20, 0.30)              # Basis in craneArm1, Ref in craneArm2
ARM1_PIVOT, ARM2_PIVOT = (0.68, 0.0), (0.0, -2.22)                    # (y, z) im jeweiligen Elternknoten
CYLINDERS = {}   # Name -> (Gehaeuseknoten, Stangenknoten, Basis, Ref, Drehpunkt, Arm-Knotenname)


def rot_yz(p, deg):
    a = math.radians(deg)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def cyl_aim(base, ref, pivot, arm_deg):
    """Drehung um X (Grad) und Abstand, damit Z vom Anlenkauge auf den Referenzpunkt zeigt."""
    ry, rz = rot_yz(ref, arm_deg)
    dy, dz = pivot[0] + ry - base[0], pivot[1] + rz - base[1]
    return math.degrees(math.atan2(-dy, dz)), math.hypot(dy, dz)


def add_cylinder(parent, name, x, base, ref, pivot, arm):
    ang, dist = cyl_aim(base, ref, pivot, START_POSE.get(arm, 0))
    body_n = parent.add(Node(name + "Body", t=(x, base[0], base[1]), r=(ang, 0, 0)))
    body_n.add(Node(name + "BodyVis", "Shape", mesh=bl(BL_NAME[name] + "Body"), attrs=SH))
    rod_n = body_n.add(Node(name + "Rod", t=(0, 0, dist)))
    rod_n.add(Node(name + "RodVis", "Shape", mesh=bl(BL_NAME[name] + "Rod"), attrs=SH))
    CYLINDERS[name] = (body_n, rod_n, base, ref, pivot, arm)


BL_NAME = {"liftCylLeft": "liftCyl", "liftCylRight": "liftCyl", "knuckleCyl": "knuckleCyl",
           "loaderCylLeft": "loaderCyl", "loaderCylRight": "loaderCyl", "tiltCylLeft": "tiltCyl", "tiltCylRight": "tiltCyl"}
# Gehaeuse-/Stangenlaenge und Bewegungsbereich (Grad) je Arm, MIT blender_model.py / XML ABGLEICHEN
CYL_LEN = {"liftCyl": (0.72, 0.55), "knuckleCyl": (1.18, 0.95), "loaderCyl": (0.64, 0.56), "tiltCyl": (1.05, 0.60)}
# Kran-Schwenkbereich: ab ca. 112 Grad trifft der eingeklappte Kran das Hinterrad, ab 132 Grad die Kabine
CRANE_SLEW = 105
ARM_RANGE = {"craneArm1": (10, 75), "craneArm2": (-140, 0), "frontloaderArm": (-45, 0), "frontloaderTool": (-40, 60)}
add_cylinder(crane_rot, "liftCylLeft", LIFT_X, LIFT_BASE, LIFT_REF, ARM1_PIVOT, "craneArm1")
add_cylinder(crane_rot, "liftCylRight", -LIFT_X, LIFT_BASE, LIFT_REF, ARM1_PIVOT, "craneArm1")
arm1.add(Node("liftCylLeftRef", t=(LIFT_X, *LIFT_REF)))
arm1.add(Node("liftCylRightRef", t=(-LIFT_X, *LIFT_REF)))
add_cylinder(arm1, "knuckleCyl", 0.0, KNUCKLE_BASE, KNUCKLE_REF, ARM2_PIVOT, "craneArm2")
arm2.add(Node("knuckleCylRef", t=(0.0, *KNUCKLE_REF)))
for _s, _side in ((1, "Left"), (-1, "Right")):
    add_cylinder(root, f"loaderCyl{_side}", _s * LOADER_X, LOADER_BASE, LOADER_REF, FL_PIV, "frontloaderArm")
    fl_arm.add(Node(f"loaderCyl{_side}Ref", t=(_s * LOADER_X, *LOADER_REF)))
    add_cylinder(fl_arm, f"tiltCyl{_side}", _s * FL_X, TILT_BASE, TILT_REF, FL_TOOL, "frontloaderTool")
    fl_tool.add(Node(f"tiltCyl{_side}Ref", t=(_s * FL_X, *TILT_REF)))


# ================================================================ i3d schreiben
def collect(node, path, out):
    out.append((node, path))
    for i, c in enumerate(node.children):
        child_path = f"{path}{i}" if path.endswith(">") else f"{path}|{i}"
        collect(c, child_path, out)


nodes = []
collect(root, "0>", nodes)

# Startstellung der beweglichen Teile (= startRot in der XML), nur fuer das Shop-Bild
PREVIEW_POSE = {}   # Grundstellung aller Arme steht schon in der i3d (START_POSE)
# Zylinder fuer das Vorschaubild auf die Startstellung ausrichten (im Spiel macht das cylindered selbst)
PREVIEW_ABS = {}   # Rueckeschild: Transportstellung steht schon in der i3d
for _name, (_b, _r, _base, _ref, _piv, _arm) in CYLINDERS.items():
    _ang, _dist = cyl_aim(_base, _ref, _piv, START_POSE.get(_arm, 0) + PREVIEW_POSE.get(_arm, (0,))[0])
    PREVIEW_ABS[_b.name] = (_b.t, (_ang, 0, 0))
    PREVIEW_ABS[_r.name] = ((0, 0, _dist), (0, 0, 0))
    for _deg in range(ARM_RANGE[_arm][0], ARM_RANGE[_arm][1] + 1):
        _d = cyl_aim(_base, _ref, _piv, _deg)[1]
        _bl, _rl = CYL_LEN[BL_NAME[_name]]
        assert _d - _rl > 0.05 and _d - _rl < _bl - 0.02 and _d > _bl * 0.98, (_name, _deg, _d)

# ================================================================ Texturen backen (bake_textures.py)
# Jedes sichtbare Teil bekommt UVs und eine eigene Farbtextur (Materialfarbe x Ambient Occlusion + Schmutz).
# Cache-Schluessel = Hash aus Geometrie, Farben und Back-Skript: nur Geaendertes wird neu gebacken.
# Glas bleibt eigenes Material ohne Textur. Glanz/Metall bleiben je Material (specularColor).
import hashlib
import shutil
import subprocess

BAKE_SRC = os.path.join(BUILD_DIR, "bake_textures.py")
BAKE_CACHE = os.path.join(BUILD_DIR, "bake_cache")
TEXTURE_TOOL = os.environ.get("GIANTS_TEXTURE_TOOL",
                              r"C:\Program Files\GIANTS Software\GIANTS_Editor_10.0.14\tools\textureTool.exe")
NO_BAKE = {"glass", "decal"}
_bake_salt = open(BAKE_SRC, "rb").read() + json.dumps({k: v for k, v in MATERIALS.items() if k != "decal"}, sort_keys=True).encode()  # Decal backt nicht


def shape_key(mesh):
    blob = json.dumps({m: mesh.parts[m] for m in sorted(mesh.parts)}, sort_keys=True).encode()
    return hashlib.sha1(blob + _bake_salt).hexdigest()[:16]


BAKE_KEY = {}        # Knotenname -> Schluessel
_todo = {}
for _n, _p in nodes:
    if _n.kind != "Shape" or _n.attrs.get("nonRenderable") == "true" or _n.name == "decalsVis":
        continue
    _k = shape_key(_n.mesh)
    BAKE_KEY[_n.name] = _k
    if not (os.path.exists(os.path.join(BAKE_CACHE, _k + ".json"))
            and os.path.exists(os.path.join(BAKE_CACHE, _k + "_diffuse.dds"))):
        _todo[_k] = {"name": _n.name, "parts": _n.mesh.parts}
if _todo:
    os.makedirs(BAKE_CACHE, exist_ok=True)
    _inp = os.path.join(BAKE_CACHE, "_bake_input.json")
    with open(_inp, "w", encoding="utf-8") as f:
        json.dump({"materials": {k: v[0] for k, v in MATERIALS.items()}, "no_bake": sorted(NO_BAKE),
                   "shapes": _todo}, f)
    print(f"Backe {len(_todo)} Teil(e) in Blender ...", flush=True)
    r = subprocess.run([BLENDER_EXE, "--background", "--factory-startup", "--python", BAKE_SRC, "--", _inp,
                        BAKE_CACHE], capture_output=True, text=True)
    if "BAKE_OK" not in r.stdout:
        sys.exit("Backen fehlgeschlagen:\n" + r.stdout[-4000:] + r.stderr[-3000:])
    os.remove(_inp)
    _pngs = [os.path.join(BAKE_CACHE, k + "_diffuse.png") for k in _todo
             if os.path.exists(os.path.join(BAKE_CACHE, k + "_diffuse.png"))]
    if _pngs:
        # textureTool beendete sich beim ersten Lauf (17 Dateien) nach getaner Arbeit nicht -> leere Eingabe
        # und Zeitlimit; entscheidend ist danach nur, ob alle DDS-Dateien da sind.
        try:
            subprocess.run([TEXTURE_TOOL] + _pngs, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                           timeout=60 + 15 * len(_pngs))
        except subprocess.TimeoutExpired:
            print("textureTool: Zeitlimit erreicht, pruefe DDS-Dateien ...", flush=True)
    for _png in _pngs:
        if not os.path.exists(_png[:-4] + ".dds"):
            sys.exit("textureTool hat keine DDS erzeugt: " + _png)

BAKED = {}           # Knotenname -> (Schluessel, Teile mit UVs, Texturgroesse)
for _name, _k in BAKE_KEY.items():
    with open(os.path.join(BAKE_CACHE, _k + ".json"), encoding="utf-8") as f:
        _d = json.load(f)
    BAKED[_name] = (_k, _d["parts"], _d["size"])

# Texturen in den Mod kopieren (nur benutzte), alte entfernen
TEX_OUT = os.path.join(OUT, "textures")
os.makedirs(TEX_OUT, exist_ok=True)
_used = {k for k, _, size in BAKED.values() if size}
for _f in os.listdir(TEX_OUT):
    if _f.split("_")[0] not in _used and not _f.startswith("decals"):
        os.remove(os.path.join(TEX_OUT, _f))
for _k in _used:
    _dst = os.path.join(TEX_OUT, _k + "_diffuse.dds")
    if not os.path.exists(_dst):
        shutil.copyfile(os.path.join(BAKE_CACHE, _k + "_diffuse.dds"), _dst)

# Beschriftungs-Atlas: PNG -> DDS (BC7 mit Alpha) per textureTool, Cache ueber den Bildinhalt
_dk = "decals" + hashlib.sha1(DECAL_ATLAS.tobytes()).hexdigest()[:10]
_dpng = os.path.join(BAKE_CACHE, _dk + "_diffuse.png")
if not os.path.exists(_dpng[:-4] + ".dds"):
    os.makedirs(BAKE_CACHE, exist_ok=True)
    DECAL_ATLAS.save(_dpng)
    try:
        subprocess.run([TEXTURE_TOOL, _dpng], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=90)
    except subprocess.TimeoutExpired:
        pass
    if not os.path.exists(_dpng[:-4] + ".dds"):
        sys.exit("textureTool hat keine DDS erzeugt: " + _dpng)
for _f in os.listdir(TEX_OUT):
    if _f.startswith("decals") and not _f.startswith(_dk):
        os.remove(os.path.join(TEX_OUT, _f))
shutil.copyfile(_dpng[:-4] + ".dds", os.path.join(TEX_OUT, _dk + "_diffuse.dds"))

# Materialien je (Textur, Grundmaterial); Datei-IDs je Textur
FILE_IDS = {k: i + 1 for i, k in enumerate(sorted(_used))}
FILE_IDS[_dk] = len(FILE_IDS) + 1
TEX_MAT_IDS = {}     # (Schluessel, Grundmaterial) -> materialId
_next_mat = [len(MATERIALS) + 1]


def material_id(key, mat, size):
    if not size or mat in NO_BAKE:
        return MAT_IDS[mat]
    if (key, mat) not in TEX_MAT_IDS:
        TEX_MAT_IDS[(key, mat)] = _next_mat[0]
        _next_mat[0] += 1
    return TEX_MAT_IDS[(key, mat)]


shapes_xml = []
scene_lines = []
shape_counter = [0]
node_counter = [0]
preview = []  # fuer Blender


def write_node(node, indent, world_t, world_m):
    node_counter[0] += 1
    nid = node_counter[0]
    pad = "  " * indent
    attrs = f'name="{node.name}" nodeId="{nid}"'
    if any(abs(c) > 1e-9 for c in node.t):
        attrs += f' translation="{fmt(node.t)}"'
    if any(abs(c) > 1e-9 for c in node.r):
        attrs += f' rotation="{fmt(node.r)}"'
    # Weltmatrix fuer Vorschau (i3d: Rotation X, dann Y, dann Z)
    pt, pr = PREVIEW_ABS.get(node.name, (node.t, add(node.r, PREVIEW_POSE.get(node.name, (0, 0, 0)))))
    lm = rot_matrix(*pr)
    wt = add(world_t, apply(world_m, pt))
    wm = [[sum(world_m[i][k] * lm[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

    if node.kind == "Shape":
        shape_counter[0] += 1
        sid = shape_counter[0]
        bkey, mesh_parts, tex_size = BAKED.get(node.name, (None, node.mesh.parts, 0))
        mats = list(mesh_parts.keys())
        verts, tris, subsets = [], [], []
        for mat in mats:
            part = mesh_parts[mat]
            fv, fi = len(verts), len(tris) * 3
            verts.extend(part["v"])
            tris.extend((a + fv, b + fv, c + fv) for a, b, c in part["t"])
            subsets.append((fv, len(part["v"]), fi, len(part["t"]) * 3))
        lines = [f'    <IndexedTriangleSet name="{node.name}" shapeId="{sid}">',
                 f'      <Vertices count="{len(verts)}" normal="true" uv0="true">']
        for p, n, uv in verts:
            lines.append(f'        <v p="{fmt(p)}" n="{fmt(n)}" t0="{fmt(uv)}"/>')
        lines.append("      </Vertices>")
        lines.append(f'      <Triangles count="{len(tris)}">')
        for t in tris:
            lines.append(f'        <t vi="{t[0]} {t[1]} {t[2]}"/>')
        lines.append("      </Triangles>")
        lines.append(f'      <Subsets count="{len(subsets)}">')
        for s in subsets:
            lines.append(f'        <Subset firstVertex="{s[0]}" numVertices="{s[1]}" firstIndex="{s[2]}" numIndices="{s[3]}"/>')
        lines.append("      </Subsets>")
        lines.append("    </IndexedTriangleSet>")
        shapes_xml.extend(lines)
        mat_ids = " ".join(str(material_id(bkey, m, tex_size)) for m in mats)
        attrs += f' shapeId="{sid}" materialIds="{mat_ids}"'
        for k, v in node.attrs.items():
            attrs += f' {k}="{v}"'
        tag = "Shape"
        if node.attrs.get("nonRenderable") != "true":
            for mat in mats:
                part = mesh_parts[mat]
                pv = [add(wt, apply(wm, p)) for p, _, _ in part["v"]]
                entry = {"name": f"{node.name}_{mat}", "mat": mat,
                         "v": [[round(c, 4) for c in p] for p in pv], "t": part["t"]}
                if tex_size and mat not in NO_BAKE:
                    entry["uv"] = [uv for _, _, uv in part["v"]]
                    entry["tex"] = os.path.join(BAKE_CACHE, bkey + "_diffuse.png")
                preview.append(entry)
    elif node.kind == "Camera":
        tag = "Camera"
        for k, v in node.attrs.items():
            attrs += f' {k}="{v}"'
    else:
        tag = "TransformGroup"
        for k, v in node.attrs.items():
            attrs += f' {k}="{v}"'

    if node.children:
        scene_lines.append(f"{pad}<{tag} {attrs}>")
        for c in node.children:
            write_node(c, indent + 1, wt, wm)
        scene_lines.append(f"{pad}</{tag}>")
    else:
        scene_lines.append(f"{pad}<{tag} {attrs}/>")


write_node(root, 2, (0, 0, 0), rot_matrix(0, 0, 0))

mat_lines = []
for name, (col, spec) in MATERIALS.items():
    alpha = ALPHA.get(name)
    extra = ' alphaBlending="true"' if alpha is not None or name == "decal" else ""
    mat_lines.append(f'    <Material name="{name}_mat" materialId="{MAT_IDS[name]}" '
                     f'diffuseColor="{fmt(col)} {fmt((alpha if alpha is not None else 1,))}" '
                     f'specularColor="{fmt(spec)}"{extra}' + ('/>' if name != "decal" else '>'))
    if name == "decal":
        mat_lines.append(f'      <Texture fileId="{FILE_IDS[_dk]}"/>')
        mat_lines.append('    </Material>')
# Texturierte Materialien: Farbe kommt aus der Textur, Glanz/Metall aus dem Grundmaterial.
# <Texture fileId> im GIANTS Editor 10.0.14 geprueft (getMaterialDiffuseMapFilename, 2026-11-30).
for (key, name), mid in sorted(TEX_MAT_IDS.items(), key=lambda kv: kv[1]):
    mat_lines.append(f'    <Material name="{key}_{name}_mat" materialId="{mid}" diffuseColor="1 1 1 1" '
                     f'specularColor="{fmt(MATERIALS[name][1])}">')
    mat_lines.append(f'      <Texture fileId="{FILE_IDS[key]}"/>')
    mat_lines.append('    </Material>')
file_lines = [f'    <File fileId="{fid}" filename="textures/{key}_diffuse.dds"/>' for key, fid in FILE_IDS.items()]

i3d = f"""<?xml version="1.0" encoding="iso-8859-1"?>
<i3D name="{BASENAME}" version="1.6" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://i3d.giants.ch/schema/i3d-1.6.xsd">
  <Asset>
    <Export program="build_mbtrac.py" version="1.0"/>
  </Asset>
  <Files>
{chr(10).join(file_lines)}
  </Files>
  <Materials>
{chr(10).join(mat_lines)}
  </Materials>
  <Shapes>
{chr(10).join(shapes_xml)}
  </Shapes>
  <Dynamics/>
  <Scene>
{chr(10).join(scene_lines)}
  </Scene>
</i3D>
"""
with open(os.path.join(OUT, BASENAME + ".i3d"), "w", encoding="iso-8859-1", newline="\n") as f:
    f.write(i3d)

mappings = "\n".join(f'        <i3dMapping id="{n.name}" node="{p}"/>' for n, p in nodes if n.mapping)

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_mappings.json"), "w", encoding="utf-8") as f:
    json.dump([[n.name, p] for n, p in nodes], f)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview_mesh.json"), "w", encoding="utf-8") as f:
    json.dump({"materials": {k: v[0] for k, v in MATERIALS.items()}, "objects": preview}, f)

# ================================================================ vehicle.xml
wheel_xml = []
for i, (name, x, z, left) in enumerate(WHEELS):
    front = z > 0
    wheel_xml.append(f"""                    <wheel isLeft="{'true' if left else 'false'}" hasTireTracks="true" hasParticles="true">
                        <physics rotSpeed="{1 if front else 0}" restLoad="1.6" repr="{name}" driveNode="{name}Vis" radius="{WHEEL_R}" width="{WHEEL_W}" mass="0.35" tireType="mud" forcePointRatio="0.35" initialCompression="25" suspTravel="0.10" spring="60" damper="45" frictionScale="1.1"/>
                    </wheel>""")

# Frontlader-Bedienung (in beiden Lader-Varianten gleich). Parallelfuehrung: das Werkzeug dreht beim Heben/Senken
# gegenlaeufig mit (speedScale = -Armgeschwindigkeit/Werkzeuggeschwindigkeit), das Schild bleibt dadurch waagerecht.
# Beschleunigungen so gewaehlt, dass beide gleich schnell anlaufen (18/60 = 30/100 s).
# Heckhydraulik: Hoehe des Koppelpunkts ueber Grund in unterer/oberer Stellung (log.txt verlangt distanceToGround)
AJ_ROT = (-8, 25)
AJ_DIST = tuple(0.78 + rot_yz((-0.12, -0.45), a)[0] for a in AJ_ROT)
LOADER_TOOLS = f"""                <!-- ANNAHME: AXIS_FRONTLOADER_ARM/_TOOL und die Icon-Namen nicht gegen vehicle.xsd geprueft -->
                <movingTools>
                    <movingTool node="frontloaderArm" isConsumingPower="true">
                        <controls axis="AXIS_FRONTLOADER_ARM" invertAxis="false" mouseSpeedFactor="0.5" iconName="CRANE_ARM1_ROTATE_X"/>
                        <rotation rotSpeed="18" rotAcceleration="60" rotMin="{ARM_RANGE['frontloaderArm'][0]}" rotMax="{ARM_RANGE['frontloaderArm'][1]}" rotationAxis="1" startRot="{START_POSE['frontloaderArm']}"/>
                        <dependentMovingTool node="frontloaderTool" speedScale="-0.6"/>
                        <dependentPart node="loaderCylLeftBody"/>
                        <dependentPart node="loaderCylRightBody"/>
                    </movingTool>
                    <movingTool node="frontloaderTool" isConsumingPower="true">
                        <controls axis="AXIS_FRONTLOADER_TOOL" invertAxis="false" mouseSpeedFactor="0.5" iconName="CRANE_ARM2_ROTATE_X"/>
                        <rotation rotSpeed="30" rotAcceleration="100" rotMin="{ARM_RANGE['frontloaderTool'][0]}" rotMax="{ARM_RANGE['frontloaderTool'][1]}" rotationAxis="1" startRot="{START_POSE['frontloaderTool']}"/>
                        <dependentPart node="tiltCylLeftBody"/>
                        <dependentPart node="tiltCylRightBody"/>
                    </movingTool>
                </movingTools>
                <movingParts>
                    <movingPart node="loaderCylLeftBody" referenceFrame="mbtrac900_main_component1" referencePoint="loaderCylLeftRef">
                        <translatingPart node="loaderCylLeftRod"/>
                    </movingPart>
                    <movingPart node="tiltCylLeftBody" referenceFrame="frontloaderArm" referencePoint="tiltCylLeftRef">
                        <translatingPart node="tiltCylLeftRod"/>
                    </movingPart>
                    <movingPart node="loaderCylRightBody" referenceFrame="mbtrac900_main_component1" referencePoint="loaderCylRightRef">
                        <translatingPart node="loaderCylRightRod"/>
                    </movingPart>
                    <movingPart node="tiltCylRightBody" referenceFrame="frontloaderArm" referencePoint="tiltCylRightRef">
                        <translatingPart node="tiltCylRightRod"/>
                    </movingPart>
                </movingParts>"""

vehicle_xml = f"""<?xml version="1.0" encoding="utf-8" standalone="no" ?>
<vehicle type="tractor" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="../../../../shared/xml/schema/vehicle.xsd">
    <annotation>MB trac 900 turbo Forst - Eigenbau, generiert mit build_mbtrac.py</annotation>

    <storeData>
        <name>MB trac 900 turbo Forst</name>
        <specs>
            <power>90</power>
            <maxSpeed>40</maxSpeed>
        </specs>
        <functions>
            <function>$l10n_function_tractor</function>
        </functions>
        <image>store_mbtrac900turbo.dds</image>
        <price>68000</price>
        <lifetime>600</lifetime>
        <rotation>0</rotation>
        <category>tractorsS</category>
        <shopTranslationOffset>0 0 0</shopTranslationOffset>
        <shopRotationOffset>0 0 0</shopRotationOffset>
    </storeData>

    <base>
        <typeDesc>$l10n_typeDesc_tractor</typeDesc>
        <filename>{BASENAME}.i3d</filename>
        <sounds filename="$data/vehicles/claas/arion400/sounds/arion400.xml" volumeFactor="0.9"/>
        <size width="2.3" length="5.2" height="3.25" lengthOffset="-0.1"/>
        <components>
            <component centerOfMass="0 0.95 -0.15" solverIterationCount="30" mass="6400"/>
        </components>
        <schemaOverlay attacherJointPosition="0 0" name="VEHICLE"/>
        <mapHotspot type="TRACTOR"/>
    </base>

    <wheels>
        <wheelConfigurations>
            <wheelConfiguration name="$l10n_configuration_valueDefault" price="0" saveId="DEFAULT">
                <wheels autoRotateBackSpeed="2.2" ackermannSteeringIndex="1">
{chr(10).join(wheel_xml)}
                </wheels>
            </wheelConfiguration>
        </wheelConfigurations>
        <ackermannSteeringConfigurations>
            <ackermannSteering rotSpeed="40" rotMax="30" rotCenterWheel1="3" rotCenterWheel2="4"/>
        </ackermannSteeringConfigurations>
    </wheels>

    <enterable isTabbable="true">
        <enterReferenceNode node="mbtrac900_main_component1"/>
        <exitPoint node="exitPoint"/>
        <cameras>
            <camera node="outdoorCamera" rotatable="true" rotateNode="outdoorCameraTarget" limit="true" useWorldXZRotation="true" rotMinX="-1.4" rotMaxX="1" transMin="4" transMax="35" translation="0 0 9" rotation="-19 180 0">
                <raycastNode node="cameraRaycastNode1"/>
                <raycastNode node="cameraRaycastNode2"/>
                <raycastNode node="cameraRaycastNode3"/>
            </camera>
            <camera node="indoorCamera" rotatable="true" limit="true" rotMinX="-1.1" rotMaxX="0.4" transMin="0" transMax="0" isInside="true"/>
        </cameras>
        <characterNode node="playerSkin" cameraMinDistance="0.5"/>
    </enterable>

    <lights>
        <states>
            <state lightTypes="0"/>
            <state lightTypes="0 1"/>
            <state lightTypes="0 1 2"/>
        </states>
        <sharedLight linkNode="frontLight_left"  filename="$data/shared/assets/lights/lizard/frontLight14_left.xml"/>
        <sharedLight linkNode="frontLight_right" filename="$data/shared/assets/lights/lizard/frontLight14_right.xml"/>
        <sharedLight linkNode="rearLight_left"   filename="$data/shared/assets/lights/lizard/rearLight70_left.xml"/>
        <sharedLight linkNode="rearLight_right"  filename="$data/shared/assets/lights/lizard/rearLight70_right.xml"/>
        <sharedLight linkNode="workLightFront_left"  lightTypes="2" filename="$data/shared/assets/lights/lizard/workingLight40.xml"/>
        <sharedLight linkNode="workLightFront_right" lightTypes="2" filename="$data/shared/assets/lights/lizard/workingLight40.xml"/>
        <sharedLight linkNode="workLightBack_left"   lightTypes="1" filename="$data/shared/assets/lights/lizard/workingLight40.xml"/>
        <sharedLight linkNode="workLightBack_right"  lightTypes="1" filename="$data/shared/assets/lights/lizard/workingLight40.xml"/>
        <beaconLights>
            <beaconLight node="beaconLight" filename="$data/shared/assets/beaconLights/lizard/beaconLight09.xml"/>
        </beaconLights>
    </lights>

    <drivable>
        <steeringWheel node="steeringWheel" indoorRotation="540" outdoorRotation="90"/>
    </drivable>

    <motorized>
        <consumerConfigurations>
            <consumerConfiguration>
                <consumer fillUnitIndex="1" usage="22" fillType="diesel"/>
            </consumerConfiguration>
        </consumerConfigurations>
        <differentialConfigurations>
            <differentialConfiguration>
                <differentials>
                    <differential torqueRatio="0.5" maxSpeedRatio="1.3" wheelIndex1="1" wheelIndex2="2"/>
                    <differential torqueRatio="0.5" maxSpeedRatio="1.3" wheelIndex1="3" wheelIndex2="4"/>
                    <differential torqueRatio="0.5" maxSpeedRatio="1.2" differentialIndex1="1" differentialIndex2="2"/>
                </differentials>
            </differentialConfiguration>
        </differentialConfigurations>
        <motorConfigurations>
            <motorConfiguration name="OM 352 A turbo" hp="90" price="0">
                <motor torqueScale="0.95" minRpm="850" maxRpm="2600" maxForwardSpeed="40" maxBackwardSpeed="20" brakeForce="6" lowBrakeForceScale="0.3">
                    <torque normRpm="0.33" torque="0.80"/>
                    <torque normRpm="0.50" torque="0.95"/>
                    <torque normRpm="0.62" torque="1.00"/>
                    <torque normRpm="0.80" torque="0.95"/>
                    <torque normRpm="1.00" torque="0.80"/>
                </motor>
                <transmission autoGearChangeTime="0.8" gearChangeTime="0.4" name="Synchron 6/2" axleRatio="1" startGearThreshold="2">
                    <forwardGear maxSpeed="5.5"/>
                    <forwardGear maxSpeed="8.5"/>
                    <forwardGear maxSpeed="13"/>
                    <forwardGear maxSpeed="19"/>
                    <forwardGear maxSpeed="27"/>
                    <forwardGear maxSpeed="40"/>
                    <backwardGear maxSpeed="7"/>
                    <backwardGear maxSpeed="20"/>
                </transmission>
            </motorConfiguration>
        </motorConfigurations>
        <exhaustEffects>
            <exhaustEffect node="exhaustParticle" filename="$data/effects/exhaust/exhaust.i3d" minRpmColor="0.2 0.2 0.2 0.3" maxRpmColor="0.05 0.05 0.05 0.9" minRpmScale="0.1" maxRpmScale="0.7"/>
        </exhaustEffects>
        <motorStartDuration>1800</motorStartDuration>
    </motorized>

    <attacherJoints comboDuration="2">
        <attacherJoint node="attacherJointBack" lowerRotationOffset="0" upperRotationOffset="0" moveTime="2.5" comboTime="1">
            <rotationNode node="attacherJointBackRot" upperRotation="{AJ_ROT[1]} 0 0" lowerRotation="{AJ_ROT[0]} 0 0"/>
            <distanceToGround lower="{AJ_DIST[0]:.2f}" upper="{AJ_DIST[1]:.2f}"/>
            <schema position="1 0" rotation="0" invertX="false"/>
        </attacherJoint>
        <attacherJoint node="trailerAttacherJointBack" jointType="trailer" lowerRotLimit="25 52 50" allowsJointLimitMovement="false" comboTime="1">
            <schema position="1 0" rotation="0" invertX="false"/>
        </attacherJoint>
    </attacherJoints>

    <powerTakeOffs>
        <output outputNode="ptoBack" attacherJointIndices="1"/>
    </powerTakeOffs>

    <cylindered>
        <!-- Shop-Auswahl Frontlader (Format aus FS25-LUADOC: Cylindered.onLoad laedt die festen movingTools/-Parts
             UND die von cylinderedConfiguration(n); objectChange gilt fuer alle Konfigurationsarten).
             ANNAHME (im Spiel testen): compoundChildActive="false" + rigidBodyTypeActive="None" entfernt die Kollision. -->
        <!-- Reihenfolge: Standard (mit Polterschild) zuerst. Cylindered.onLoad nimmt ohne gesetzte Konfiguration
             (z. B. Fahrzeug aus einem alten Spielstand) Index 1 - das muss der voll bedienbare Lader sein. -->
        <cylinderedConfigurations title="Frontlader">
            <cylinderedConfiguration name="Frontlader mit Polterschild" price="6500" isDefault="true">
{LOADER_TOOLS}
            </cylinderedConfiguration>
            <cylinderedConfiguration name="Frontlader ohne Schild" price="4500">
                <objectChange node="polterschildVis" visibilityActive="false"/>
                <objectChange node="collisionPolterschild" compoundChildActive="false" rigidBodyTypeActive="None"/>
                <objectChange node="collisionPolterschildLip" compoundChildActive="false" rigidBodyTypeActive="None"/>
{LOADER_TOOLS}
            </cylinderedConfiguration>
            <cylinderedConfiguration name="ohne Frontlader" price="0">
                <objectChange node="frontloaderArm" visibilityActive="false"/>
                <objectChange node="loaderConsole" visibilityActive="false"/>
                <objectChange node="loaderCylLeftBody" visibilityActive="false"/>
                <objectChange node="loaderCylRightBody" visibilityActive="false"/>
                <objectChange node="collisionPolterschild" compoundChildActive="false" rigidBodyTypeActive="None"/>
                <objectChange node="collisionPolterschildLip" compoundChildActive="false" rigidBodyTypeActive="None"/>
            </cylinderedConfiguration>
        </cylinderedConfigurations>
        <movingTools>
            <!-- Forstkran -->
            <movingTool node="craneRotY" isConsumingPower="true">
                <controls axis="AXIS_CRANE_ARM" invertAxis="true" mouseSpeedFactor="0.6" iconName="CRANE_ARM1_ROTATE_Y"/>
                <rotation rotSpeed="25" rotAcceleration="50" rotMin="{-CRANE_SLEW}" rotMax="{CRANE_SLEW}" rotationAxis="2" startRot="0"/>
            </movingTool>
            <movingTool node="craneArm1" isConsumingPower="true">
                <controls axis="AXIS_CRANE_ARM2" invertAxis="false" mouseSpeedFactor="0.5" iconName="CRANE_ARM1_ROTATE_X"/>
                <rotation rotSpeed="18" rotAcceleration="60" rotMin="{ARM_RANGE['craneArm1'][0]}" rotMax="{ARM_RANGE['craneArm1'][1]}" rotationAxis="1" startRot="{START_POSE['craneArm1']}"/>
                <dependentPart node="liftCylLeftBody"/>
                <dependentPart node="liftCylRightBody"/>
            </movingTool>
            <movingTool node="craneArm2" isConsumingPower="true">
                <controls axis="AXIS_CRANE_ARM3" invertAxis="false" mouseSpeedFactor="0.5" iconName="CRANE_ARM2_ROTATE_X"/>
                <rotation rotSpeed="22" rotAcceleration="60" rotMin="-140" rotMax="0" rotationAxis="1" startRot="-130"/>
                <dependentPart node="knuckleCylBody"/>
            </movingTool>
            <movingTool node="craneRotator" isConsumingPower="true">
                <controls axis="AXIS_CRANE_TOOL2" invertAxis="true" mouseSpeedFactor="0.3" iconName="GRABBER_ROTATE_Y"/>
                <rotation rotSpeed="60" rotAcceleration="160" rotationAxis="3" startRot="0"/>
            </movingTool>
            <movingTool node="craneClawLeft" isConsumingPower="true">
                <controls axis="AXIS_CRANE_TOOL" invertAxis="false" mouseSpeedFactor="0.5" iconName="GRABBER_OPEN_CLOSE"/>
                <rotation rotSpeed="60" rotAcceleration="200" rotMin="-5" rotMax="55" rotationAxis="1" startRot="0"/>
                <dependentMovingTool node="craneClawRight" speedScale="-1"/>
            </movingTool>
            <movingTool node="craneClawRight">
                <rotation rotSpeed="60" rotAcceleration="200" rotMin="-55" rotMax="5" rotationAxis="1" startRot="0"/>
            </movingTool>
            <!-- Dachluke. ANNAHME: Achse AXIS_CRANE_TOOL3 nicht gegen das Basisspiel geprueft.
                 Bei "ohne Dachluke" bleibt das Werkzeug bedienbar, bewegt aber nur einen unsichtbaren Knoten. -->
            <movingTool node="roofHatch">
                <controls axis="AXIS_CRANE_TOOL3" invertAxis="false" mouseSpeedFactor="0.5" iconName="CRANE_ARM2_ROTATE_X"/>
                <rotation rotSpeed="40" rotAcceleration="120" rotMin="0" rotMax="70" rotationAxis="1" startRot="0"/>
            </movingTool>
            <!-- Rueckeschild -->
            <movingTool node="rearBlade" isConsumingPower="true">
                <controls axis="AXIS_CRANE_ARM4" invertAxis="false" mouseSpeedFactor="0.4" iconName="CRANE_ARM2_ROTATE_X"/>
                <translation transSpeed="0.25" transAcceleration="1" transMin="{BLADE_Y0:.2f}" transMax="{BLADE_Y0 + BLADE_LIFT:.2f}" translationAxis="2" startTrans="{BLADE_Y0 + BLADE_START:.2f}"/>
                <dependentPart node="ropeSpanLeft"/>
                <dependentPart node="ropeSpanRight"/>
            </movingTool>
        </movingTools>
        <!-- Hydraulikzylinder: Gehaeuse-Z zeigt auf referencePoint, Kolbenstange faehrt entlang Z -->
        <movingParts>
            <!-- Windenseil Einlauf -> Rolle am Rueckeschild: Z zeigt auf die Rolle, Laenge per scaleZ
                 (localReferencePoint = Seilende in Grundstellung). ANNAHME: scaleZ/localReferencePoint wie in der
                 Cylindered-Spezialisierung, im Spiel beim Heben/Senken pruefen. -->
            <movingPart node="ropeSpanLeft" referenceFrame="mbtrac900_main_component1" referencePoint="ropeSpanLeftRef" localReferencePoint="ropeSpanLeftEnd" scaleZ="true"/>
            <movingPart node="ropeSpanRight" referenceFrame="mbtrac900_main_component1" referencePoint="ropeSpanRightRef" localReferencePoint="ropeSpanRightEnd" scaleZ="true"/>
            <movingPart node="liftCylLeftBody" referenceFrame="craneRotY" referencePoint="liftCylLeftRef">
                <translatingPart node="liftCylLeftRod"/>
            </movingPart>
            <movingPart node="liftCylRightBody" referenceFrame="craneRotY" referencePoint="liftCylRightRef">
                <translatingPart node="liftCylRightRod"/>
            </movingPart>
            <movingPart node="knuckleCylBody" referenceFrame="craneArm1" referencePoint="knuckleCylRef">
                <translatingPart node="knuckleCylRod"/>
            </movingPart>
        </movingParts>
    </cylindered>

    <!-- Shop-Auswahl Dachluke (designConfigurations + objectChange, Format wie FS25-Basisspiel) -->
    <designConfigurations title="Dachluke">
        <designConfiguration name="mit Dachluke" price="350" isDefault="true"/>
        <designConfiguration name="ohne Dachluke" price="0">
            <objectChange node="roofHatch" visibilityActive="false"/>
            <objectChange node="roofHatchBase" visibilityActive="false"/>
        </designConfiguration>
    </designConfigurations>

    <fillUnit>
        <fillUnitConfigurations>
            <fillUnitConfiguration>
                <fillUnits>
                    <fillUnit unitTextOverride="$l10n_unit_literShort" showOnHud="false" showInShop="false" fillTypes="diesel" capacity="120">
                        <exactFillRootNode node="exactFillRootNodeFuel"/>
                    </fillUnit>
                </fillUnits>
            </fillUnitConfiguration>
        </fillUnitConfigurations>
    </fillUnit>

    <ai>
        <agent frontWheelNodes="wheelFrontLeft wheelFrontRight"/>
        <collisionTrigger useSize="true"/>
    </ai>

    <i3dMappings>
{mappings}
    </i3dMappings>
</vehicle>
"""
with open(os.path.join(OUT, BASENAME + ".xml"), "w", encoding="utf-8", newline="\n") as f:
    f.write(vehicle_xml)

# ================================================================ modDesc.xml
moddesc = """<?xml version="1.0" encoding="utf-8" standalone="no" ?>
<modDesc descVersion="92">
    <author>Eigenbau</author>
    <version>1.1.0.0</version>
    <title>
        <en>MB trac 900 turbo Forestry</en>
        <de>MB trac 900 turbo Forst</de>
    </title>
    <description>
        <en><![CDATA[MB trac 900 turbo with rear forestry crane, rear skidding blade and front loader console.

Crane: rotate, main boom, knuckle boom, rotator, grapple open/close.
Blade: raise/lower.
Attachments: front loader, rear three-point hitch, rear trailer hitch.

Version 1.1: cab interior (dashboard with gauges, large steering wheel, driver and passenger seat, gear and PTO levers, raised right-hand console with hydraulic levers), transparent glass.
Simplified model built from basic shapes.]]></en>
        <de><![CDATA[MB trac 900 turbo mit Forstkran hinten, Rückeschild und Frontlader-Konsole.

Kran: Drehen, Hauptarm, Knickarm, Rotator, Greifer auf/zu.
Rückeschild: heben/senken.
Anbaupunkte: Frontlader, Dreipunkt hinten, Anhängekupplung hinten.

Version 1.1: Innenraum (Armaturenbrett mit Instrumenten, großes Lenkrad, Fahrer- und Beifahrersitz, Schalt- und Zapfwellenhebel, hochgesetzte Seitenkonsole rechts mit Hydraulikhebeln), durchsichtige Scheiben.
Vereinfachtes Modell aus Grundformen.]]></de>
    </description>
    <iconFilename>icon_mbtrac900turbo.dds</iconFilename>
    <multiplayer supported="true"/>
    <storeItems>
        <storeItem xmlFilename="mbtrac900turbo.xml"/>
    </storeItems>
</modDesc>
"""
with open(os.path.join(OUT, "modDesc.xml"), "w", encoding="utf-8", newline="\n") as f:
    f.write(moddesc)

print("OK", OUT, "nodes:", len(nodes), "shapes:", shape_counter[0])
