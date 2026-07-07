# SPDX-License-Identifier: GPL-3.0-or-later
"""Operatoren (Buttons) der Smart-Unwrap-KI-Pipeline.

Aktuell reine STUBS: sie melden nur, welcher Schritt sie ausfuehren wuerden.
Die eigentliche Logik (BVH-Raycast, Modifier-Kette, Bake, Chat-Request) folgt
in spaeteren Schritten. So bleibt das UI ab sofort klickbar und testbar.
"""

import bpy
from bpy.types import Operator

from ..core import laser


# ---------------------------------------------------------------------------
# Basis-Stub: einheitliche Info-Meldung
# ---------------------------------------------------------------------------
class _StubMixin:
    """Gemeinsame execute()-Implementierung fuer alle Platzhalter-Operatoren."""

    #: Menschlich lesbare Beschreibung des geplanten Schritts.
    step_label = "Schritt"

    def execute(self, context):
        self.report(
            {"INFO"},
            f"[Smart-Unwrap KI] '{self.step_label}' ist im UI angelegt, "
            f"Logik folgt im naechsten Entwicklungsschritt.",
        )
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 1 — Automatische Reparatur
# ---------------------------------------------------------------------------
class SUKI_OT_auto_repair(_StubMixin, Operator):
    bl_idname = "suki.auto_repair"
    bl_label = "Vorab-Reparatur starten"
    bl_description = "3D-Print-Toolbox-Reparatur + orphans_purge auf dem High-Poly"
    bl_options = {"REGISTER", "UNDO"}
    step_label = "1 · Automatische Reparatur"


# ---------------------------------------------------------------------------
# Schritt 2 — Virtueller X-Ray / Laser-Scan
# ---------------------------------------------------------------------------
class SUKI_OT_laser_scan(Operator):
    bl_idname = "suki.laser_scan"
    bl_label = "X-Ray Laser-Scan"
    bl_description = "BVH-Raycast: Extrempunkte in die Laser-Tabelle (RAM) schreiben"
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        s = context.scene.smart_unwrap_ki
        return s.high_poly is not None and s.high_poly.type == "MESH"

    def execute(self, context):
        s = context.scene.smart_unwrap_ki
        obj = s.high_poly
        if obj is None or obj.type != "MESH":
            self.report({"ERROR"}, "Bitte zuerst ein High-Poly-Mesh auswaehlen.")
            return {"CANCELLED"}

        try:
            table = laser.scan(
                obj, context,
                samples=s.ray_samples,
                max_markers=s.max_markers,
            )
        except ValueError as exc:
            self.report({"ERROR"}, f"Laser-Scan fehlgeschlagen: {exc}")
            return {"CANCELLED"}

        self.report(
            {"INFO"},
            f"Laser-Scan: {len(table)} Marker gespeichert "
            f"(Obergrenze {s.max_markers}, Radius {table.radius:.3f}).",
        )
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 3 — Kontur-Gitter (Cage) & Reduzierung
# ---------------------------------------------------------------------------
class SUKI_OT_cage_decimate(_StubMixin, Operator):
    bl_idname = "suki.cage_decimate"
    bl_label = "Cage erstellen & reduzieren"
    bl_description = "Cage + Surface-Deform-Bindung, danach Decimate auf Low-Poly"
    bl_options = {"REGISTER", "UNDO"}
    step_label = "3 · Cage & Reduzierung"


# ---------------------------------------------------------------------------
# Schritt 4 — Standpunkt-Berechnung & Shrinkwrap
# ---------------------------------------------------------------------------
class SUKI_OT_shrinkwrap(_StubMixin, Operator):
    bl_idname = "suki.shrinkwrap"
    bl_label = "Shrinkwrap anwenden"
    bl_description = "Low-Poly ueber Shrinkwrap an die Laser-Standpunkte ziehen"
    bl_options = {"REGISTER", "UNDO"}
    step_label = "4 · Shrinkwrap an Laserpunkte"


# ---------------------------------------------------------------------------
# Schritt 5 — Smart Unwrap
# ---------------------------------------------------------------------------
class SUKI_OT_smart_unwrap(_StubMixin, Operator):
    bl_idname = "suki.smart_unwrap"
    bl_label = "Smart UV Unwrap"
    bl_description = "Smart UV Project auf dem optimierten Low-Poly"
    bl_options = {"REGISTER", "UNDO"}
    step_label = "5 · Smart UV Unwrap"


# ---------------------------------------------------------------------------
# Schritt 5 — Bake (Cage) + STL-Export
# ---------------------------------------------------------------------------
class SUKI_OT_bake(_StubMixin, Operator):
    bl_idname = "suki.bake"
    bl_label = "Bake (Cage)"
    bl_description = "Cage-Baking auf Cycles-GPU, danach .STL-Export"
    bl_options = {"REGISTER"}
    step_label = "5 · Cage-Bake & STL-Export"


# ---------------------------------------------------------------------------
# Komfort — komplette Kette in einem Klick
# ---------------------------------------------------------------------------
class SUKI_OT_run_all(_StubMixin, Operator):
    bl_idname = "suki.run_all"
    bl_label = "Gesamte Schutzkette ausfuehren"
    bl_description = "Schritte 1–5 automatisch nacheinander ausfuehren"
    bl_options = {"REGISTER", "UNDO"}
    step_label = "Automatik · Schritte 1–5"


# ---------------------------------------------------------------------------
# LM Studio Chat
# ---------------------------------------------------------------------------
class SUKI_OT_chat_send(Operator):
    bl_idname = "suki.chat_send"
    bl_label = "Senden"
    bl_description = "Nachricht an den lokalen LM Studio Server senden"
    bl_options = {"REGISTER"}

    def execute(self, context):
        chat = context.window_manager.smart_unwrap_ki_chat
        text = (chat.prompt or "").strip()
        if not text:
            self.report({"WARNING"}, "Bitte zuerst eine Nachricht eingeben.")
            return {"CANCELLED"}

        # STUB: Nachricht nur lokal anhaengen, noch kein Netzwerk-Request.
        msg = chat.messages.add()
        msg.role = "user"
        msg.content = text

        info = chat.messages.add()
        info.role = "system"
        info.content = (
            "Chat-UI aktiv. Verbindung zu " + chat.server_url +
            " wird im naechsten Schritt implementiert."
        )
        chat.active_index = len(chat.messages) - 1
        chat.prompt = ""
        self.report({"INFO"}, "Nachricht vorgemerkt (Netzwerk-Logik folgt).")
        return {"FINISHED"}


class SUKI_OT_chat_clear(Operator):
    bl_idname = "suki.chat_clear"
    bl_label = "Verlauf leeren"
    bl_description = "Chatverlauf zuruecksetzen"
    bl_options = {"REGISTER"}

    def execute(self, context):
        context.window_manager.smart_unwrap_ki_chat.messages.clear()
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Registrierung
# ---------------------------------------------------------------------------
_classes = (
    SUKI_OT_auto_repair,
    SUKI_OT_laser_scan,
    SUKI_OT_cage_decimate,
    SUKI_OT_shrinkwrap,
    SUKI_OT_smart_unwrap,
    SUKI_OT_bake,
    SUKI_OT_run_all,
    SUKI_OT_chat_send,
    SUKI_OT_chat_clear,
)


def register() -> None:
    for cls in _classes:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
