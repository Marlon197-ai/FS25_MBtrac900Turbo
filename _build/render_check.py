"""
Einfacher Software-Renderer (numpy + Pillow) fuer preview_mesh.json, nur zur Sichtkontrolle.
Kein Blender noetig. Rendert die Sicht der Innenkamera und eine Aussenansicht.

python render_check.py <ausgabeordner>
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else HERE
data = json.load(open(os.path.join(HERE, "preview_mesh.json"), encoding="utf-8"))
ALPHA = {"glass": 0.28}
W, H = 960, 640


def look_at(eye, target):
    eye, target = np.array(eye, float), np.array(target, float)
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return eye, np.stack([r, u, f])


def render(eye, target, fov, name, clip_x=None):
    eye, R = look_at(eye, target)
    fpx = (W / 2) / math.tan(math.radians(fov) / 2)
    zbuf = np.full((H, W), np.inf)
    img = np.zeros((H, W, 3))
    img[:] = (0.62, 0.72, 0.82)
    img[int(H * 0.55):] = (0.35, 0.40, 0.30)
    light = np.array([0.4, 0.8, 0.45])
    light /= np.linalg.norm(light)
    transparent = []
    for obj in data["objects"]:
        mat = obj["mat"]
        col = np.array(data["materials"][mat])
        V = np.array(obj["v"], float)
        for tri in obj["t"]:
            p = V[list(tri)]
            if clip_x is not None and p[:, 0].min() > clip_x:
                continue                      # Schnittansicht: linke Wand weglassen
            n = np.cross(p[1] - p[0], p[2] - p[0])
            ln = np.linalg.norm(n)
            if ln < 1e-12:
                continue
            n /= ln
            if np.dot(n, eye - p[0]) <= 0 and mat != "glass":
                continue                      # Rueckseite (wie im Spiel: backface culling)
            shade = 0.35 + 0.65 * abs(np.dot(n, light))
            c = (p - eye) @ R.T               # Kamera: x rechts, y oben, z vorne
            if np.any(c[:, 2] < 0.05):
                continue
            sx = W / 2 + fpx * c[:, 0] / c[:, 2]
            sy = H / 2 - fpx * c[:, 1] / c[:, 2]
            entry = (sx, sy, c[:, 2], np.clip(col * shade, 0, 1))
            if mat in ALPHA:
                transparent.append(entry + (ALPHA[mat],))
            else:
                raster(img, zbuf, *entry)
    for sx, sy, z, c, a in transparent:
        raster(img, zbuf, sx, sy, z, c, a, write_z=False)
    Image.fromarray((img * 255).astype(np.uint8)).save(os.path.join(OUT, name))
    print(os.path.join(OUT, name))


def raster(img, zbuf, sx, sy, z, col, alpha=1.0, write_z=True):
    x0, x1 = int(max(0, math.floor(sx.min()))), int(min(W - 1, math.ceil(sx.max())))
    y0, y1 = int(max(0, math.floor(sy.min()))), int(min(H - 1, math.ceil(sy.max())))
    if x0 > x1 or y0 > y1:
        return
    xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    d = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (sy[1] - sy[0])
    if abs(d) < 1e-9:
        return
    w1 = ((xs - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (ys - sy[0])) / d
    w2 = ((sx[1] - sx[0]) * (ys - sy[0]) - (xs - sx[0]) * (sy[1] - sy[0])) / d
    w0 = 1 - w1 - w2
    inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
    if not inside.any():
        return
    iz = w0 / z[0] + w1 / z[1] + w2 / z[2]
    depth = 1 / np.where(inside, iz, 1e-9)
    sub = zbuf[y0:y1 + 1, x0:x1 + 1]
    m = inside & (depth < sub)
    region = img[y0:y1 + 1, x0:x1 + 1]
    region[m] = region[m] * (1 - alpha) + col * alpha
    if write_z:
        sub[m] = depth[m]


# Innenkamera (Position wie indoorCamera, Blick nach vorne, leicht nach unten)
render((0, 2.34, -0.46), (0, 1.95, 1.5), 75, "check_innen_vorne.png")
render((0, 2.34, -0.46), (-1.2, 1.9, 0.2), 80, "check_innen_rechts.png")
render((0, 2.34, -0.46), (1.2, 1.9, 0.2), 80, "check_innen_links.png")
# Aussen, schraeg vorne links
render((4.5, 3.2, 5.0), (0, 1.6, -0.2), 45, "check_aussen.png")
# Schnitt: Blick durch die (ausgeblendete) linke Tuer in die Kabine
render((2.6, 2.2, -0.2), (0, 1.75, -0.15), 60, "check_kabine_schnitt.png", clip_x=0.78)
# Nahaufnahme Vorderrad links und Haube
render((2.6, 1.3, 2.9), (0.9, 0.8, 1.3), 40, "check_rad.png")
render((-3.2, 2.6, 4.8), (0, 1.5, 0.6), 40, "check_aussen_rechts.png")
# Heck mit Kran und Rueckeschild, Seitenansicht
render((3.5, 2.6, -6.0), (0, 1.6, -1.4), 45, "check_heck.png")
render((7.5, 1.6, 0.0), (0, 1.5, -0.4), 45, "check_seite.png")
