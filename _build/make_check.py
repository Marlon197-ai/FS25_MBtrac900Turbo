import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
maps = json.load(open(os.path.join(here, "_mappings.json")))
i3d = os.path.abspath(sys.argv[1]).replace("\\", "/")
L = ['local ok, bad = 0, 0',
     f'local r, f = loadI3DFile("{i3d}", true, false, true)',
     'print("CHK load root="..tostring(r).." fail="..tostring(f))',
     'local function res(p) local a, rest = p:match("^(%d+)>(.*)$"); local n = getChildAt(r, tonumber(a)); if rest ~= "" then for idx in rest:gmatch("%d+") do if n == 0 or tonumber(idx) >= getNumOfChildren(n) then return 0 end; n = getChildAt(n, tonumber(idx)) end end; return n end']
for name, p in maps:
    L.append(f'do local n = res("{p}"); if n ~= 0 and getName(n) == "{name}" then ok = ok + 1 else bad = bad + 1; print("CHK MISMATCH {name} {p} -> "..(n ~= 0 and getName(n) or "nil")) end end')
L += ['print("CHK mappings ok="..ok.." bad="..bad)',
      'local c = getChildAt(r, 0)',
      'print("CHK component rigidBodyType="..tostring(getRigidBodyType(c)).." compound="..tostring(getIsCompound(c)).." mass="..tostring(getMass(c)).." group="..string.format("0x%x", getCollisionFilterGroup(c)).." mask="..string.format("0x%x", getCollisionFilterMask(c)))',
      'for i = 0, getNumOfChildren(c) - 1 do local ch = getChildAt(c, i); if getIsCompoundChild(ch) then print("CHK compoundChild "..getName(ch)) end end',
      'local blade = res("0>' + dict(maps)["collisionRearBlade"].split(">")[1] + '"); print("CHK bladeCollision compoundChild="..tostring(getIsCompoundChild(blade)))',
      # Transparenz: jedes Material der Karosserie mit Name + alphaBlended ausgeben
      'local vis = res("0>0"); for i = 0, getNumOfMaterials(vis) - 1 do local m = getMaterial(vis, i); print("CHK visMat "..i.." alphaBlended="..tostring(getMaterialIsAlphaBlended(m)).." diffuseMap="..tostring(getMaterialDiffuseMapFilename(m))) end',
      'local sw = res("' + dict(maps)["steeringWheel"] + '"); print("CHK steeringWheel materials="..getNumOfMaterials(sw))',
      'local cam = res("' + dict(maps)["indoorCamera"] + '"); local x, y, z = getTranslation(cam); print(string.format("CHK indoorCamera %.2f %.2f %.2f", x, y, z))',
      'print("CHK done")']
open(os.path.join(here, "check.lua"), "w").write("\n".join(L))
print(os.path.join(here, "check.lua"))
