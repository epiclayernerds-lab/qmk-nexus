# Smart-Unwrap KI — Blender 5 Extension

KI-gestütztes High-to-Low-Poly UV-Unwrapping mit GPU-gestützter Geometrie-Schutzkette.

> **Status:** Vollständige Pipeline implementiert (Schritte 1–5) + LM-Studio-Chat
> + Marker-Visualisierung. Statisch geprüft (Syntax + Manifest-TOML). Der
> Laufzeit-Test muss in Blender 5 erfolgen (`bpy`/`bmesh`/`mathutils` sind nur
> dort verfügbar).

## Struktur

```
smart_unwrap_ki/
├── blender_manifest.toml     # Extensions-Metadaten (ersetzt bl_info)
├── __init__.py               # register()/unregister() der Submodule
├── properties.py             # SUKI_Settings (Scene) + Chat-State (WindowManager)
├── core/                     # reine Logik (teils bpy, keine UI-Klassen)
│   ├── errors.py             # PipelineError
│   ├── deps.py               # Laufzeit-Check der 3D-Print-Toolbox
│   ├── butils.py             # Kontext-Helfer (activate/duplicate/apply_modifier)
│   ├── repair.py             # Schritt 1: Reparatur + orphans_purge
│   ├── laser.py              # Schritt 2: BVH-Raycast + RAM-Marker-Tabelle + Viz
│   ├── geometry.py           # Schritt 3+4: Low-Poly, Cage, Surface-Deform, Shrinkwrap, Snap
│   ├── bake.py               # Schritt 5: Unwrap, Cycles-GPU-Bake, STL-Export
│   └── chat.py               # LM-Studio HTTP (stdlib urllib)
├── operators/
│   ├── pipeline.py           # Operatoren Schritte 1–5 + Automatik + Marker-Toggle
│   └── chat.py               # Non-blocking Chat (Thread + Modal-Timer)
└── ui/
    └── __init__.py           # N-Panel-Layout + Chat-UIList
```

## Pipeline (die „Schutzkette")

| Schritt | Modul | Was passiert |
|---------|-------|--------------|
| 1 Reparatur | `repair.py` | Basis-Hygiene + 3D-Print-Toolbox (Make-Manifold, Clean-Distorted). Fehlt die Toolbox → sauberer Abbruch mit Hinweis. Optional `orphans_purge`. |
| 2 Laser-Scan | `laser.py` | BVH-Raycast (`mathutils.bvhtree`) mit Fibonacci-verteilten Strahlen. Extrempunkte werden dedupliziert, auf die feste Marker-Obergrenze gekappt und **RAM-only** gespeichert. |
| 3 Cage & Reduzierung | `geometry.py` | Low-Poly per Decimate. Cage = topologiegleiche, entlang der Normalen versetzte Low-Poly-Kopie. High wird per `SURFACE_DEFORM` an den Cage gebunden. |
| 4 Shrinkwrap | `geometry.py` | `SHRINKWRAP` (Target-Normal-Project) zieht das Low-Poly auf die Originaloberfläche; danach werden die nächstgelegenen Vertices per KD-Tree exakt auf die Laser-Marker gezogen („erstarren"). |
| 5a Unwrap | `bake.py` | Smart UV Project (Winkel-Limit, Standard 45°). |
| 5b Bake + Export | `bake.py` | Cycles-GPU (Metal/CUDA/OptiX je nach OS), High→Low Normal-Bake mit Cage-Object + Cage-Distanz, danach `.STL`-Export. |

## Design-Entscheidung: Cage-Topologie

Blenders Bake-**Cage muss dieselbe Topologie** wie das Ziel-Mesh (Low-Poly)
haben. Deshalb wird der Cage bewusst als **versetzte Kopie des Low-Poly**
erzeugt (nicht aus dem High-Poly). Die `SURFACE_DEFORM`-Bindung High→Cage ist
topologie-unabhängig und funktioniert trotzdem.

## Plattform-GPU

`platform.system()` wählt das Cycles-Backend: **macOS → METAL**, **Windows/Linux
→ OptiX → CUDA → HIP → oneAPI** (erstes verfügbares), sonst CPU-Fallback.
(„MPS" ist ein PyTorch-Begriff; das Apple-Backend in Cycles heißt METAL.)

## Installation (Entwicklung)

Blender 5 → *Edit ▸ Preferences ▸ Get Extensions ▸ Install from Disk…*, oder:

```bash
blender --command extension build --source-dir smart_unwrap_ki
```

## Blender-5-Konformität

- Metadaten ausschließlich im `blender_manifest.toml` (kein `bl_info`).
- Properties nutzen den Standard-Speicher — **keine** `get/set`-Callbacks (in
  Blender 5 nur noch für Speicher außerhalb des Standardsystems vorgesehen).
- Netzwerk-/Datei-Zugriffe im Manifest unter `[permissions]` deklariert.
