# Smart-Unwrap KI — Blender 5 Extension

KI-gestütztes High-to-Low-Poly UV-Unwrapping mit GPU-gestützter Geometrie-Schutzkette.

> **Status: Schritt 1 — UI-Grundgerüst.** Das N-Panel und alle Bedienelemente
> stehen. Die Operatoren sind aktuell Platzhalter (Stubs) und melden nur, welchen
> Schritt sie ausführen würden. Die eigentliche Logik folgt schrittweise.

## Struktur

```
smart_unwrap_ki/
├── blender_manifest.toml   # Extensions-Metadaten (ersetzt bl_info)
├── __init__.py             # register()/unregister() der Submodule
├── properties.py           # SUKI_Settings (Scene) + Chat-State (WindowManager)
├── operators/
│   └── __init__.py         # Stub-Operatoren pro Pipeline-Schritt
└── ui/
    └── __init__.py         # N-Panel-Layout + Chat-UIList
```

## Panel-Aufbau (Sidebar-Reiter „Smart-Unwrap KI")

| Panel | Inhalt |
|-------|--------|
| Hauptpanel | High-Poly-Auswahl · „Gesamte Schutzkette ausführen" |
| 1 · Reparatur | Vorab-Reparatur erzwingen · orphans purge · Button |
| 2 · Laser-Scan | Scan-Auflösung · Marker-Obergrenze · Button |
| 3 · Cage & Reduzierung | Cage-Offset · Reduzierungs-Slider (10 %) · Button |
| 4 · Shrinkwrap | Modus (Target Normal Project) · Button |
| 5 · Unwrap/Bake/Export | Winkel-Limit (45°) · Insel-Abstand · Cage-Distanz · Cycles-GPU · STL-Pfad |
| KI-Assistent | LM-Studio-URL · Chatverlauf · Eingabe · Senden/Leeren |

## Installation (Entwicklung)

Blender 5 → *Edit ▸ Preferences ▸ Get Extensions ▸ Install from Disk…* und den
Ordner `smart_unwrap_ki/` als ZIP wählen, oder per Kommandozeile:

```bash
blender --command extension build --source-dir smart_unwrap_ki
```

## Blender-5-Konformität

- Metadaten ausschließlich im `blender_manifest.toml` (kein `bl_info` mehr).
- Properties nutzen den Standard-Speicher — **keine** `get/set`-Callbacks
  (in Blender 5 nur noch für Daten außerhalb des Standard-Speichers vorgesehen).
