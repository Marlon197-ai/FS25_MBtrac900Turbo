# Learnings – MB trac 900 turbo Forst (LS25-Mod)

Gesammelte Erkenntnisse aus der Arbeit am Mod (Stand 2026-12-01). Gedacht für die nächste Session
und für jeden, der am Generator weiterbaut.

## Arbeitsweise mit dem Nutzer

- **Referenzfotos sind die Wahrheit.** Der Nutzer will eine fast 1:1-Kopie seines echten Fahrzeugs. Vor jeder
  Änderung die Fotos in Ausschnitten ansehen (vergrößert), nicht nur das Gesamtbild.
- **Selbst vergleichen, bevor man „fertig" sagt.** Render aus demselben Blickwinkel wie das Foto erzeugen und
  Foto + Render nebeneinander montieren (PIL). Erst dabei fielen u. a. auf: Haube zu niedrig, Front-Maske zu klein,
  Polterschild zu breit, Auspuff falsch platziert, Leiter statt eingelassener Stufen, Plattform zu tief.
- **Ganzes Fahrzeug prüfen, nicht nur die genannte Stelle.** Der Nutzer nennt oft nur das, was ihm zuerst auffällt.
- **Frühere Wünsche können durch Fotos überholt werden** (z. B. „alles rot" → jetzt Farben wie auf den Fotos).
  Bei Widerspruch kurz nachfragen statt raten.
- **Fragen nur bei echten Entscheidungen** (Farben, Platzierung ohne Fotobeleg). Den Rest nach Foto entscheiden.
- **Seiten auf Fotos richtig zuordnen:** Fährt das Fahrzeug im Bild nach links, sieht man seine LINKE Seite
  (+X im Modell). Linke und rechte Seite unterscheiden sich (links schwarzer Kasten mit Stufen, rechts glatter
  verzinkter Kasten).
- **Annahmen markieren:** Was nicht belegt ist (Steuerachsen, Icon-Namen, Maße), im Code als ANNAHME/GESCHAETZT
  kennzeichnen und dem Nutzer sagen.

## Maße und Proportionen aus Fotos

- Maßstab aus einem bekannten Maß ableiten (Reifendurchmesser 1,32 m), nicht aus dem Radstand – Weitwinkel-
  Handyfotos verzerren horizontal stärker.
- Höhenbezüge vergleichen: Haubenoberkante ≈ Unterkante Seitenscheibe (~1,85 m), Plattform über den Hinterrädern
  (~1,50 m), Windentrommel-Mitte ~1,60 m direkt hinter der Kabine.
- Bekannte Restabweichung: Auf den Fotos wirkt der Kabinenboden etwas tiefer (~1,0–1,15 m) als im Modell (1,20 m).
  Nicht geändert, weil die Kabinenecken sonst in die Reifen ragen.

## Generator-Technik (blender_model.py / build_mbtrac.py)

- **Werte in beiden Dateien abgleichen** (DECK_Y, Frontlader-Anlenkpunkte, Zylinderlängen, Fenster-z-Werte, Licht-
  und Partikelknoten). Jede Konstante mit „MIT … ABGLEICHEN" kommentieren.
- **Kabine in build_mbtrac.py liegt in alten Koordinaten** (CAB_SHIFT = (0, 0.10, 0.20)): Welt-z minus 0,20 rechnen.
- **Hilfsfunktionen vor der ersten Nutzung definieren** (plate() wurde beim Einstieg gebraucht, stand aber erst beim
  Rotator → nach oben verschoben).
- **Drehung eines flachen Kastens um X:** Lokale Y-Achse zeigt nach (cos θ, sin θ) in (y, z). Für eine Strebe in
  Richtung (dy, dz) also θ = atan2(dz, dy). Für radial stehende Bleche auf einem Kreis (Winkel a ab +z):
  θ = 90° − a. Beides war zuerst falsch (Windenhaube sah aus wie Zahnradzähne).
- **Negative Größen vermeiden:** Längen wie `DK_ZR + 1.24` sind bei negativen z-Werten negativ → `abs()`.
- **Z-Fighting:** Flächen nicht exakt aufeinanderlegen (Kastenoberkante vs. Kabinenboden, Lochblech vs. Maske).
  Ein paar Millimeter Versatz einplanen.
- **Python-Patch-Skripte:** `str.index()`-Suchen eindeutig machen – „continue\n" kam mehrfach vor und hat einen
  falschen Block ausgeschnitten. Lieber nach einem eindeutigen Kommentar suchen. Assert auf `count == 1` pro
  Ersetzung hat Schaden verhindert (Datei wird erst am Ende geschrieben).
- **Zylinder (cylindered/movingParts):** Vor dem Bauen den Hub über den ganzen Bewegungsbereich durchrechnen
  (min/max-Abstand). Bedingungen: d_min > Gehäuse·0,98, d_min − Stange > 0,05, d_max − Stange < Gehäuse − 0,02.
  Die Prüfung steht jetzt allgemein im Build (CYL_LEN, ARM_RANGE).
- **Neues Material** ändert den Bake-Salt → alle Texturen werden neu gebacken (dauert mehrere Minuten, Build im
  Hintergrund starten).
- **Abgaspartikel:** Emissionsrichtung ist die lokale Y-Achse des Knotens; r=(90,0,0) → nach vorn (+Z).

## Prüfen

- **Blender-Kontrollrenders:** Workbench-Renderer, Kameras per Skript (Blender: x links, −y vorn, z oben).
- **GIANTS Editor:** `editor.exe -runScriptCode "source(\"…/check.lua\")"` mit `timeout` starten – der Editor beendet
  sich nicht selbst. Ausgabe (CHK-Zeilen) landet auf stdout. Prüft: i3d lädt, alle i3dMappings, Compound-Physik,
  Kollisionskinder, Materialien/Texturen.
- **Was nur im Spiel geht:** Bedienung (Kran, Frontlader, Schild), Kollisionen im Betrieb, log.txt. Spiel läuft auf
  einem anderen PC.

## Offene Annahmen / nächste Schritte

- `AXIS_FRONTLOADER_TOOL` und die Icon-Namen des Frontladers sind nicht gegen vehicle.xsd geprüft (Icons vom Kran
  übernommen). `AXIS_FRONTLOADER_ARM` ist belegt.
- Beschriftung („MERCEDES-BENZ" senkrecht an der Kabine, „MB trac 900 turbo" an der Haube): Schrift-Lizenz vorher
  klären (Lizenzregel: kein starkes Copyleft).
- Referenzfoto aus dem Netz (`_build/referenz/`) ist per .gitignore nicht im öffentlichen Repo.

## Nachtrag (2026-12-01, Runde 3)

- **Kotflügel/Schürzen über Rädern:** Unterkante nicht gerade ziehen, sondern dem Radbogen folgen lassen
  (Kreis um die Achse mit Reifenradius + ~0,14 m Abstand). Gerade Schürze hat den Reifen geschnitten.
- **Bei unklaren Stellen nachfragen** (Nutzer wünscht das ausdrücklich): z. B. welches „Polterschild" gemeint ist –
  der Nutzer nennt auch das hintere Rückeschild „Polterschild".
- **Nutzer-Feedback zu Optik:** Erhabene Zierflächen (Tür-Prägefeld) und frei platzierte Bleche (olivgrünes Blech auf
  der Haube) wirken „random" – nur einbauen, was auf den Fotos klar zu sehen ist.
- **Seilrollen sitzen oben am Rückeschild** und fahren mit; das Seil von der Winde endet an einem festen Einlauf an der
  Plattform-Hinterkante (bewegt/fest lässt sich nicht nahtlos verbinden).
- **Bewegliche Kleinteile (Dachluke):** eigener Knoten mit Ursprung im Scharnier; Geometrie in Knoten-Koordinaten
  (Welt minus Scharnierpunkt). Steuerachse AXIS_CRANE_TOOL3 ist eine ANNAHME.
- **Dachhöhe ändern** betrifft beide Dateien: CAB_ROOF/CAGE_TOP/EX_TOP (Blender) und ROOF_IN, Licht-, Beacon-,
  Raycast-, Partikel-Knoten, Käfig-Kollision und `<size height>` (Generator).

## Nachtrag (2026-12-02): Beschriftung

- **Decals:** eigene Shape `decalsVis` (nicht gebacken) mit Material `decal`: `alphaBlending="true"` + `<Texture>`
  auf einem RGBA-Atlas. Im Editor geprüft (alphaBlended=true, Textur hängt). Quads 3–4 mm vor der Fläche.
- **Atlas:** Pillow rendert den Text; `textureTool.exe` macht aus RGBA-PNG automatisch BC7 (DXGI 98) mit Alpha.
- **Schrift:** Inter Bold (SIL OFL 1.1, liegt Blender bei). Nur gerastert im Mod, die Schriftdatei wird nicht verteilt.
- **Leserichtung:** u = Leserichtung, Buchstaben-oben v = n × u, dann zeigt die Quad-Normale nach außen
  und die Schrift ist nicht gespiegelt. Senkrechter Schriftzug: u = +y auf beiden Seiten.
- **Neues Material ohne Neubacken:** Material aus dem Bake-Salt ausnehmen (sonst werden alle Texturen neu gebacken).
- Haubengriff sitzt bei z 1,52–1,74 / y 1,70 → Haubenschriftzug weiter hinten (z ≈ 1,05–1,45) als auf dem Foto.

## Nachtrag (2026-12-02): Shop-Konfigurationen

- **Quellen (recherchiert):** FS25 Community LUADOC (github.com/umbraprior/FS25-Community-LUADOC): ObjectChangeUtil,
  VehicleConfigurationDataObjectChange („adds object change functionality to all configurations“), Cylindered.onLoad
  (lädt `vehicle.cylindered.movingTools` UND `cylinderedConfigurations.cylinderedConfiguration(n).movingTools`, ebenso
  movingParts), VehicleConfigurationItem (`#isDefault`, `#price`, `#title`, `#isYesNoOption`).
- **objectChange-Attribute:** visibility, translation, rotation, scale, mass, centerOfMass, compoundChild,
  rigidBodyType ('Static'/'Dynamic'/'Kinematic'/'None'), parentNode, shaderParameter, delete (je Active/Inactive).
  Je Konfiguration nur die „Active“-Werte setzen, die von der Standard-i3d abweichen (aktive Konfig wird zuletzt angewendet).
- **Frontlader** = `cylinderedConfigurations` (3 Varianten), **Dachluke** = `designConfigurations`.
- **Im Editor nicht prüfbar:** `setIsCompoundChild(false)` ändert dort `getIsCompoundChild` nicht; ob die Schild-Kollision
  im Spiel wirklich weg ist, nur im Spiel testbar. `setRigidBodyType` will eine Zahl (im Spiel übersetzt ObjectChangeUtil 'None').
- **Lack/Felgen (noch offen):** `baseColorConfigurations` / `rimColorConfigurations` mit `<material materialSlotName=…/>`;
  das Spiel setzt Shader-Parameter `colorScale` → Material braucht `$data/shaders/vehicleShader.xml` (customShaderId).
  Basisspiel: Texture = white_diffuse, Farbe aus colorScale, AO/Masken in Glossmap (vmask). Slot-Name steht am Subset
  (`materialSlotName="…"`, Beispiel-i3d im Netz). Wie unsere gebackene Textur mit dem vehicleShader zusammenspielt: ungeprüft.

## Ingame-Test 2026-12-02: schwebt / faehrt nicht / Lader tot
- `translation#transMin/transMax/startTrans` und `rotation#rotMin/rotMax/startRot` sind ABSOLUTE Knotenwerte
  (Cylindered.lua: `tool.curTrans[axis] = tool.startTrans`). Rueckeschild hatte startTrans=0.4 bei Knoten-y 0.95
  -> Schild 50 cm im Boden, Trac hinten aufgebockt. Fix: transMin/Max/startTrans = 0.95/1.40/1.35.
- Grundstellung beweglicher Teile direkt in die i3d schreiben (= startRot/startTrans), damit nichts den Boden
  beruehrt, falls movingTools nicht geladen werden.
- `cylinderedConfigurations`: ohne gespeicherte Konfiguration (alter Spielstand) nimmt Cylindered Index 1
  -> Standardvariante zuerst auflisten.
- Parallelfuehrung Frontlader: `<dependentMovingTool node="frontloaderTool" speedScale="-armSpeed/toolSpeed"/>`
  am Arm (externalMove = speedScale * move).
- log.txt: "Wheel shape not found ... wheelShapeIndex 65-68" nur im ersten Frame nach dem Laden,
  zeitgleich mit "Non-cpu collision mesh ... cooked at runtime" (Textformat-i3d ohne .i3d.shapes). Offen, ob relevant.
