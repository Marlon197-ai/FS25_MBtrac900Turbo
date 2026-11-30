"""Packt FS25_MBtrac900Turbo/ (inkl. Unterordner textures/) nach FS25_MBtrac900Turbo.zip."""
import os
import zipfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "FS25_MBtrac900Turbo")
DST = os.path.join(ROOT, "FS25_MBtrac900Turbo.zip")

with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED) as z:
    for base, _, files in os.walk(SRC):
        for f in sorted(files):
            full = os.path.join(base, f)
            z.write(full, os.path.relpath(full, SRC).replace("\\", "/"))
print("ZIP", DST, os.path.getsize(DST) // 1024, "KB")
