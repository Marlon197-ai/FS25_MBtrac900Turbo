"""Shop-Bild und Icon neu rendern (Blender) und mit dem GIANTS textureTool in komprimierte DDS umwandeln."""
import glob, os, shutil, subprocess, sys
B = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.join(B, "..", "FS25_MBtrac900Turbo")
TT = os.environ.get("GIANTS_TEXTURE_TOOL", r"C:\Program Files\GIANTS Software\GIANTS_Editor_10.0.14\tools\textureTool.exe")
BL = sorted(glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe"))[-1]
tmp = os.path.join(B, "_store_tmp")
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp)
r = subprocess.run([BL, "-b", "--factory-startup", "-P", os.path.join(B, "render_preview.py"), "--",
                    os.path.join(B, "preview_mesh.json"), tmp], capture_output=True, text=True, stdin=subprocess.DEVNULL)
assert "RENDER_DONE" in r.stdout, r.stdout[-2000:] + r.stderr[-2000:]
pngs = glob.glob(os.path.join(tmp, "*.png"))
try:
    subprocess.run([TT] + pngs, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
except subprocess.TimeoutExpired:
    pass
for p in pngs:
    d = p[:-4] + ".dds"
    assert os.path.exists(d), d
    shutil.copy(d, os.path.join(MOD, os.path.basename(d)))
    with open(d, "rb") as f:
        h = f.read(148)
    print("OK", os.path.basename(d), os.path.getsize(d), "Bytes, FourCC", h[84:88])
shutil.rmtree(tmp, ignore_errors=True)
