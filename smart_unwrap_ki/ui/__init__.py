# SPDX-License-Identifier: GPL-3.0-or-later
"""N-Panel (Sidebar) der Smart-Unwrap-KI-Extension.

Reines Layout — die Buttons zeigen auf die (aktuell Stub-)Operatoren.
Aufbau folgt der beschriebenen Schutzkette:
  Eingang -> 1 Reparatur -> 2 Laser-Scan -> 3 Cage/Decimate ->
  4 Shrinkwrap -> 5 Unwrap/Bake/Export -> KI-Chat
"""

import bpy
from bpy.types import Panel, UIList

from ..core import laser

# Gemeinsamer Sidebar-Reiter fuer alle Panels der Extension.
_CATEGORY = "Smart-Unwrap KI"
_SPACE = "VIEW_3D"
_REGION = "UI"


# ---------------------------------------------------------------------------
# Chat-Liste
# ---------------------------------------------------------------------------
class SUKI_UL_chat(UIList):
    """Zeigt den Chatverlauf zeilenweise an."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_prop):
        icons = {"user": "USER", "assistant": "BLENDER", "system": "INFO"}
        row = layout.row(align=True)
        row.label(text="", icon=icons.get(item.role, "DOT"))
        row.label(text=item.content)


# ---------------------------------------------------------------------------
# Basis-Panel
# ---------------------------------------------------------------------------
class _PanelBase:
    bl_space_type = _SPACE
    bl_region_type = _REGION
    bl_category = _CATEGORY


# ---------------------------------------------------------------------------
# Hauptpanel: Eingang + Automatik
# ---------------------------------------------------------------------------
class SUKI_PT_main(_PanelBase, Panel):
    bl_idname = "SUKI_PT_main"
    bl_label = "Smart-Unwrap KI"

    def draw(self, context):
        layout = self.layout
        s = context.scene.smart_unwrap_ki

        col = layout.column(align=True)
        col.label(text="High-Poly Ausgangsmesh:", icon="MESH_MONKEY")
        col.prop(s, "high_poly", text="")

        layout.separator()
        big = layout.column(align=True)
        big.scale_y = 1.4
        big.operator("suki.run_all", icon="PLAY")
        layout.label(text="…oder Schritte einzeln unten ausfuehren.", icon="INFO")


# ---------------------------------------------------------------------------
# Schritt 1 — Reparatur
# ---------------------------------------------------------------------------
class SUKI_PT_repair(_PanelBase, Panel):
    bl_idname = "SUKI_PT_repair"
    bl_parent_id = "SUKI_PT_main"
    bl_label = "1 · Automatische Reparatur"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        s = context.scene.smart_unwrap_ki
        layout.prop(s, "auto_repair")
        layout.prop(s, "backup_original")
        layout.prop(s, "purge_orphans")
        layout.operator("suki.auto_repair", icon="MODIFIER")


# ---------------------------------------------------------------------------
# Schritt 2 — Laser-Scan
# ---------------------------------------------------------------------------
class SUKI_PT_scan(_PanelBase, Panel):
    bl_idname = "SUKI_PT_scan"
    bl_parent_id = "SUKI_PT_main"
    bl_label = "2 · Virtueller Laser-Scan"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        s = context.scene.smart_unwrap_ki
        col = layout.column(align=True)
        col.prop(s, "ray_samples")
        col.prop(s, "max_markers")
        layout.operator("suki.laser_scan", icon="CON_TRACKTO")

        # Aktuellen Stand der RAM-Marker-Tabelle anzeigen.
        if s.high_poly is not None:
            count = laser.marker_count(s.high_poly.name)
            if count:
                row = layout.row(align=True)
                row.label(text=f"{count} Marker im Speicher", icon="CHECKMARK")
                row.operator("suki.toggle_markers", text="", icon="HIDE_OFF")
            else:
                layout.label(text="Noch kein Scan durchgefuehrt", icon="DOT")


# ---------------------------------------------------------------------------
# Schritt 3 — Cage & Reduzierung
# ---------------------------------------------------------------------------
class SUKI_PT_cage(_PanelBase, Panel):
    bl_idname = "SUKI_PT_cage"
    bl_parent_id = "SUKI_PT_main"
    bl_label = "3 · Cage & Reduzierung"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        s = context.scene.smart_unwrap_ki
        col = layout.column(align=True)
        col.prop(s, "cage_offset")
        col.prop(s, "decimate_ratio", slider=True)
        layout.operator("suki.cage_decimate", icon="MOD_DECIM")

        if s.low_poly is not None:
            box = layout.box()
            box.label(text=f"Low-Poly: {s.low_poly.name}", icon="MESH_DATA")
            if s.cage_object is not None:
                box.label(text=f"Cage: {s.cage_object.name}", icon="MOD_MESHDEFORM")


# ---------------------------------------------------------------------------
# Schritt 4 — Shrinkwrap
# ---------------------------------------------------------------------------
class SUKI_PT_shrinkwrap(_PanelBase, Panel):
    bl_idname = "SUKI_PT_shrinkwrap"
    bl_parent_id = "SUKI_PT_main"
    bl_label = "4 · Shrinkwrap an Laserpunkte"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        s = context.scene.smart_unwrap_ki
        layout.prop(s, "shrinkwrap_mode", text="")
        layout.operator("suki.shrinkwrap", icon="MOD_SHRINKWRAP")


# ---------------------------------------------------------------------------
# Schritt 5 — Unwrap / Bake / Export
# ---------------------------------------------------------------------------
class SUKI_PT_bake(_PanelBase, Panel):
    bl_idname = "SUKI_PT_bake"
    bl_parent_id = "SUKI_PT_main"
    bl_label = "5 · Unwrap · Bake · Export"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        s = context.scene.smart_unwrap_ki

        box = layout.box()
        box.label(text="Smart UV Project", icon="UV")
        col = box.column(align=True)
        col.prop(s, "unwrap_angle")
        col.prop(s, "island_margin", slider=True)
        box.operator("suki.smart_unwrap", icon="MOD_UVPROJECT")

        box = layout.box()
        box.label(text="Cage-Baking", icon="RENDER_STILL")
        row = box.row(align=True)
        row.prop(s, "bake_type", text="")
        row.prop(s, "bake_resolution", text="")
        box.prop(s, "cage_distance")
        box.prop(s, "force_cycles_gpu")
        box.prop(s, "export_path")
        box.operator("suki.bake", icon="EXPORT")


# ---------------------------------------------------------------------------
# KI-Chat (LM Studio)
# ---------------------------------------------------------------------------
class SUKI_PT_chat(_PanelBase, Panel):
    bl_idname = "SUKI_PT_chat"
    bl_parent_id = "SUKI_PT_main"
    bl_label = "KI-Assistent (LM Studio)"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        chat = context.window_manager.smart_unwrap_ki_chat

        layout.prop(chat, "server_url", text="", icon="URL")

        layout.template_list(
            "SUKI_UL_chat", "",
            chat, "messages",
            chat, "active_index",
            rows=5,
        )

        row = layout.row(align=True)
        row.enabled = not chat.is_busy
        row.prop(chat, "prompt", text="")
        row.operator("suki.chat_send", text="", icon="EXPORT")

        if chat.is_busy:
            layout.label(text="KI antwortet…", icon="SORTTIME")

        layout.operator("suki.chat_clear", icon="TRASH")


# ---------------------------------------------------------------------------
# Registrierung
# ---------------------------------------------------------------------------
_classes = (
    SUKI_UL_chat,
    SUKI_PT_main,
    SUKI_PT_repair,
    SUKI_PT_scan,
    SUKI_PT_cage,
    SUKI_PT_shrinkwrap,
    SUKI_PT_bake,
    SUKI_PT_chat,
)


def register() -> None:
    for cls in _classes:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
