# SPDX-License-Identifier: GPL-3.0-or-later
"""Property-Definitionen fuer Smart-Unwrap KI.

Blender-5-Hinweise (developer.blender.org/docs/release_notes/5.0/python_api):
  * bpy.props-Eigenschaften liegen NICHT mehr im Custom-Property-Container.
    -> Kein Dict-Zugriff (obj["x"]) mehr auf diese Properties.
  * get/set-Callbacks nur verwenden, wenn Daten AUSSERHALB des Standard-
    Speichers gehalten werden. Hier nutzen wir ausschliesslich den Standard-
    Speicher -> bewusst KEINE get/set-Callbacks.
  * Nur-lesbare Werte wuerden ueber das neue READ_ONLY-Options-Flag definiert.

Alle Einstellungen haengen an der Scene:  scene.smart_unwrap_ki
Der Chat-Verlauf haengt am WindowManager (transient, nicht in .blend gespeichert):
  wm.smart_unwrap_ki_chat
"""

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import PropertyGroup


# ---------------------------------------------------------------------------
# Chat (LM Studio Assistent)
# ---------------------------------------------------------------------------
class SUKI_ChatMessage(PropertyGroup):
    """Eine einzelne Zeile im KI-Chatverlauf."""

    role: EnumProperty(
        name="Rolle",
        items=(
            ("user", "Du", "Nachricht des Nutzers"),
            ("assistant", "KI", "Antwort des Assistenten"),
            ("system", "System", "Systemhinweis"),
        ),
        default="user",
    )
    content: StringProperty(name="Text", default="")


class SUKI_ChatState(PropertyGroup):
    """Transienter Chat-Zustand am WindowManager."""

    server_url: StringProperty(
        name="LM Studio Server",
        description="OpenAI-kompatibler Endpoint des lokalen LM Studio Servers",
        default="http://localhost:1234/v1",
    )
    prompt: StringProperty(
        name="Nachricht",
        description="Frage an den deutschen KI-Assistenten",
        default="",
    )
    messages: CollectionProperty(type=SUKI_ChatMessage)
    active_index: IntProperty(default=0)
    is_busy: BoolProperty(
        name="Antwort laeuft",
        description="True, waehrend auf eine Antwort des Servers gewartet wird",
        default=False,
    )


# ---------------------------------------------------------------------------
# Haupt-Einstellungen der Schutzkette
# ---------------------------------------------------------------------------
def _poll_is_mesh(self, obj):
    """Nur Mesh-Objekte in den PointerProperty-Auswahlen erlauben."""
    return obj is not None and obj.type == "MESH"


class SUKI_Settings(PropertyGroup):
    """Alle Einstellungen der Smart-Unwrap-Pipeline (an Scene gehaengt)."""

    # --- Eingang -----------------------------------------------------------
    high_poly: PointerProperty(
        name="High-Poly",
        description="Ausgangs-Mesh mit voller Detailtiefe",
        type=bpy.types.Object,
        poll=_poll_is_mesh,
    )

    # --- Von der Pipeline erzeugte Objekte (Ergebnis-Referenzen) -----------
    low_poly: PointerProperty(
        name="Low-Poly",
        description="Von der Pipeline erzeugtes, reduziertes Ergebnis-Mesh",
        type=bpy.types.Object,
        poll=_poll_is_mesh,
    )
    cage_object: PointerProperty(
        name="Cage",
        description="Kontur-Gitter (gleiche Topologie wie das Low-Poly, fuer das Baking)",
        type=bpy.types.Object,
        poll=_poll_is_mesh,
    )

    # --- Schritt 1: Automatische Reparatur --------------------------------
    auto_repair: BoolProperty(
        name="Vorab-Reparatur erzwingen",
        description="Reparatur (3D-Print-Toolbox) vor dem Start ausfuehren; "
        "bei Misserfolg bricht die Pipeline ab",
        default=True,
    )
    backup_original: BoolProperty(
        name="Original sichern",
        description="Vor der Reparatur eine unsichtbare Kopie des High-Poly in der "
        "Sammlung 'SmartUnwrap_Backups' ablegen (verlustfreie Absicherung)",
        default=True,
    )
    purge_orphans: BoolProperty(
        name="Speicher bereinigen (orphans purge)",
        description="Verwaiste Datenbloecke via outliner.orphans_purge() entfernen",
        default=True,
    )

    # --- Schritt 2: Virtueller Laser-Scan (BVH-Raycast) -------------------
    max_markers: IntProperty(
        name="Marker-Obergrenze",
        description="Feste Obergrenze der gespeicherten Extrempunkte — haelt die "
        "Laser-Tabelle unabhaengig von der Modellkomplexitaet leichtgewichtig",
        default=500,
        min=8,
        max=20000,
        soft_max=5000,
    )
    ray_samples: IntProperty(
        name="Scan-Aufloesung",
        description="Anzahl der Laser-Richtungen pro Achse beim virtuellen X-Ray-Scan",
        default=64,
        min=8,
        max=1024,
    )

    # --- Schritt 3: Cage & Reduzierung ------------------------------------
    decimate_ratio: FloatProperty(
        name="Reduzierung",
        description="Ziel-Verhaeltnis des Decimate-Modifiers (0.10 = 10 % der Faces)",
        default=0.10,
        min=0.001,
        max=1.0,
        subtype="FACTOR",
    )
    cage_offset: FloatProperty(
        name="Cage-Offset",
        description="Abstand des Kontur-Gitters (Cage) zur Originaloberflaeche",
        default=0.02,
        min=0.0,
        soft_max=1.0,
        subtype="DISTANCE",
    )

    # --- Schritt 4: Shrinkwrap --------------------------------------------
    shrinkwrap_mode: EnumProperty(
        name="Shrinkwrap-Modus",
        description="Projektionsmodus, mit dem sich das Low-Poly an die Laserpunkte zieht",
        items=(
            ("TARGET_PROJECT", "Target Normal Project", "Entlang der Ziel-Normalen projizieren"),
            ("NEAREST_SURFACEPOINT", "Nearest Surface Point", "Naechster Oberflaechenpunkt"),
            ("NEAREST_VERTEX", "Nearest Vertex", "Naechster Vertex"),
        ),
        default="TARGET_PROJECT",
    )

    # --- Schritt 5: Unwrap / Bake / Export --------------------------------
    unwrap_angle: FloatProperty(
        name="Winkel-Limit",
        description="Winkelgrenze fuer Smart UV Project",
        default=0.785398,  # 45 Grad in Radiant
        min=0.0,
        max=1.570796,      # 90 Grad
        subtype="ANGLE",
    )
    island_margin: FloatProperty(
        name="Insel-Abstand",
        description="Abstand zwischen den UV-Inseln",
        default=0.02,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
    )
    cage_distance: FloatProperty(
        name="Cage-Distanz",
        description="Extrusionsdistanz beim Bake, wenn das Kontur-Gitter als Cage dient",
        default=0.05,
        min=0.0,
        soft_max=1.0,
        subtype="DISTANCE",
    )
    bake_type: EnumProperty(
        name="Bake-Typ",
        description="Welche Karte vom High- aufs Low-Poly gebacken wird",
        items=(
            ("NORMAL", "Normal", "Tangent-Space-Normalmap (Standard fuer High->Low)"),
            ("AO", "Ambient Occlusion", "Umgebungsverdeckung"),
            ("DISPLACEMENT", "Displacement", "Hoehen-/Verdraengungskarte"),
            ("ROUGHNESS", "Roughness", "Rauheits-Karte"),
        ),
        default="NORMAL",
    )
    bake_resolution: EnumProperty(
        name="Aufloesung",
        description="Kantenlaenge der gebackenen Textur",
        items=(
            ("1024", "1K", "1024 x 1024"),
            ("2048", "2K", "2048 x 2048"),
            ("4096", "4K", "4096 x 4096"),
        ),
        default="2048",
    )
    export_path: StringProperty(
        name="STL-Export",
        description="Zielpfad fuer den .STL-Export der optimierten Geometrie",
        default="//smart_unwrap_export.stl",
        subtype="FILE_PATH",
    )
    force_cycles_gpu: BoolProperty(
        name="Cycles-GPU automatisch",
        description="Vor dem Bake automatisch auf Cycles umstellen und die passende "
        "GPU-Backend (CUDA/Metal-MPS) je nach Betriebssystem aktivieren",
        default=True,
    )


# ---------------------------------------------------------------------------
# Registrierung
# ---------------------------------------------------------------------------
_classes = (
    SUKI_ChatMessage,
    SUKI_ChatState,
    SUKI_Settings,
)


def register() -> None:
    for cls in _classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.smart_unwrap_ki = PointerProperty(type=SUKI_Settings)
    bpy.types.WindowManager.smart_unwrap_ki_chat = PointerProperty(type=SUKI_ChatState)


def unregister() -> None:
    del bpy.types.WindowManager.smart_unwrap_ki_chat
    del bpy.types.Scene.smart_unwrap_ki

    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
