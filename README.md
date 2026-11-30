# FS25_MBtrac900Turbo

LS25-Mod: MB trac 900 turbo mit Forstkran hinten, Rückeschild und Frontlader-Konsole. Das Modell ist aus einfachen Grundformen gebaut, nach Fotos des echten Fahrzeugs.

## Inhalt
- `FS25_MBtrac900Turbo/`: Mod-Ordner (i3d, vehicle.xml, modDesc.xml, Shop-Bild, Icon)
- `FS25_MBtrac900Turbo.zip`: fertige Mod-ZIP für `Dokumente/My Games/FarmingSimulator2025/mods`
- `_build/build_mbtrac.py`: erzeugt i3d, XML und modDesc (`python build_mbtrac.py`)
- `_build/blender_model.py`: baut Räder, Motorhaube, Kotflügel, Dach und Stoßfänger in Blender 5.3 (Fasen, Drehkörper, gehärtete Normalen). `build_mbtrac.py` ruft es automatisch auf, wenn `blender_parts.json` fehlt oder älter ist (Pfad über Umgebungsvariable `BLENDER_EXE` änderbar). Kein GIANTS-Exporter nötig.
- `_build/render_preview.py`: Blender-Skript für Shop-Bild und Icon (DDS)
- `_build/render_check.py`: Kontrollbilder ohne Blender (numpy + Pillow): Innenkamera-Sicht, Außenansicht, Kabinenschnitt
- `_build/make_check.py`: erzeugt `check.lua` zur Prüfung im GIANTS Editor (`editor.exe -runScriptCode "source(...)"`)

## Stand v1.0 (ungetestet im Spiel)
- Geprüft im GIANTS Editor 10.0.14: i3d lädt, alle 54 i3dMappings gültig, Physik (Compound, Kollisionsgruppen) korrekt, DDS laden.
- Fahren, Kran (Drehen, Hauptarm, Knickarm, Rotator, Greifer), Rückeschild, Frontlader-, Dreipunkt- und Anhängekupplung sind in der XML angelegt.
- Offen: Test im Spiel (log.txt), Holz greifen (logGrab mit Mehrteil-Physik), echte Scheinwerfer, Feindetails im Modell.
- Geometrie steht inline in der i3d (Warnung "non-binary indexed triangle sets"). Öffnen und Speichern im GIANTS Editor erzeugt die `.i3d.shapes`-Datei.

## Stand v1.1: Innenraum
- Kabine ist jetzt hohl: Wandbleche, Brüstung auf 1,90 m, Boden mit Gummimatte, Innenverkleidung im Farbton „Brasil“ (DB 8316), Dachhimmel.
- Scheiben sind durchsichtig (`alphaBlending`), im GIANTS Editor mit `getMaterialIsAlphaBlended` geprüft.
- Ausstattung: Armaturenbrett mit Instrumententräger (Tacho, Drehzahl, kleine Anzeigen, Kontrollleuchten), Kippschalter, Zapfwellenknopf, großes Lenkrad mit Speichen und Blinkerhebel, Pedale, Schwingsitz, Beifahrersitz links, kurze Zapfwellenhebel links vom Sitz, lange Schalthebel rechts, hochgesetzte Seitenkonsole rechts (Steuergeräte, Handbremse, Allradventil).
- Belegt durch Quellen: [de.wikipedia MB-trac](https://de.wikipedia.org/wiki/MB-trac) (Seitenschalterkabine, Konsole rechts, Hebel, Innenfarbe), [Southern Star](https://www.southernstar.ie/premium-exclusives/farm-classics-spec-and-style-in-mercedes-800-series-4282365) (Beifahrersitz links, großes Lenkrad), [trac-technik.de-Forum](https://www.trac-technik.de/Forum/showthread.php?tid=30020) (Kombiinstrument, Kippschalter).
- Geschätzt: Form des Armaturenbretts, Instrumentenanordnung, Pedale, Sitzform, alle Innenmaße.
- Offen im Spiel: Sitzposition der Spielfigur (`playerSkin`), Drehachse des Lenkrads, Blick der Innenkamera.

## In Arbeit: Außenmodell aus Blender
- Blender ist freigegeben (GPL-Ausnahme erteilt am 2026-11-29).
- Erster Schritt fertig: Räder (Reifen als Drehkörper, Forst-Winkelstollen, gewölbte Felge, Nabe, Radmuttern), gerundete Motorhaube, Kotflügel, Dach und Stoßfänger.
- Im GIANTS Editor geprüft: lädt, 54/54 Mappings, Glas transparent.
- Zweiter Schritt fertig: Kabinenwand mit gerundeten Ecken (Solidify), Regenleiste, gerundete Eckpfosten, Überrollbügel als gebogenes Rohr.
- Dritter Schritt fertig: Kran (Säule, Haupt- und Knickarm mit Teleskop, Rotator, gebogene Greiferzinken, Schläuche) und Rückeschild (gewölbtes Schild mit Rippen, Seitenwangen, Schneide). Farben nach der Fotoserie „Werner Forst“.
- Hydraulikzylinder beweglich: zwei Hubzylinder (Säule → Hauptarm) und ein Knickzylinder (Hauptarm → Hebel am Knickarm) als `cylindered/movingParts` mit `translatingPart` für die Kolbenstange; `dependentPart` an den movingTools `craneArm1`/`craneArm2`. Anlenkpunkte so gewählt, dass Hub und Einbaulänge über den ganzen Schwenkbereich passen (vom Build-Skript geprüft). Knickarm dafür auf −140° statt −160° begrenzt.
- Im GIANTS Editor geprüft: lädt, 73/73 Mappings, Referenzpunkte liegen exakt auf der Z-Achse der Zylinder.
- Annahme, im Spiel zu prüfen: Das movingPart-Schema (`referenceFrame` = Elternknoten, Z-Achse zeigt auf `referencePoint`, Stange fährt entlang Z) ist aus der Community-LUADOC und der üblichen GIANTS-Konvention abgeleitet, nicht aus `vehicle.xsd` (das Spiel ist nicht auf diesem PC).
- Vierter Schritt (Nutzerwünsche): Kran/Käfig/Schild rot, Felgen rot (Material `rim`), Reifenprofil gedreht, Auspuff und Luftfilter mittig auf der Haube, Griffe, Wischer, Scharniere, Front 8 cm kürzer (Länge 4,15 m).
- Rückeschild kantig, näher am Heck, hebt senkrecht (movingTool `translation`, Schreibweise ungeprüft); Doppeltrommel-Seilwinde im Kasten darüber; Rückleuchten an den hinteren Käfigpfosten.
- In Arbeit: Texturen. `bake_textures.py` backt je Teil UVs + Farbe x AO + Schmutz (Blender/Cycles), `textureTool.exe` macht DDS, `build_mbtrac.py` bindet sie ein (Cache in `_build/bake_cache`). Im GIANTS Editor geprüft: lädt, 75/75 Mappings, Texturen hängen am Material (getMaterialDiffuseMapFilename), Glas bleibt durchsichtig. ZIP mit `python _build/pack_zip.py`.
- Als Nächstes: Beschriftung/Aufkleber in die Textur backen, AO evtl. verstärken; danach vehicleShader + Felgenfarbwahl (Dateien vom Spiele-PC nötig).
