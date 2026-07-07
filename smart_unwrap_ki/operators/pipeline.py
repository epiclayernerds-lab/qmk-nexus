# SPDX-License-Identifier: GPL-3.0-or-later
"""Pipeline-Operatoren (Schritte 1–5 + Automatik + Marker-Visualisierung)."""

import bpy
from bpy.types import Operator

from ..core import bake as bakecore
from ..core import geometry, laser, repair
from ..core.errors import PipelineError


def _settings(context):
    return context.scene.smart_unwrap_ki


def _require_high(context):
    s = _settings(context)
    if s.high_poly is None or s.high_poly.type != "MESH":
        raise PipelineError("Bitte zuerst ein High-Poly-Mesh auswaehlen.")
    return s.high_poly


class _NeedsHighPoly:
    """poll(): High-Poly muss gesetzt sein."""

    @classmethod
    def poll(cls, context):
        s = _settings(context)
        return s.high_poly is not None and s.high_poly.type == "MESH"


# ---------------------------------------------------------------------------
# Schritt 1 — Reparatur
# ---------------------------------------------------------------------------
class SUKI_OT_auto_repair(_NeedsHighPoly, Operator):
    bl_idname = "suki.auto_repair"
    bl_label = "Vorab-Reparatur starten"
    bl_description = "3D-Print-Toolbox-Reparatur + orphans_purge auf dem High-Poly"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = _settings(context)
        try:
            high = _require_high(context)
            info = repair.repair(
                high, context, purge_orphans=s.purge_orphans, backup=s.backup_original
            )
        except PipelineError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        msg = f"Reparatur ok: {info['verts_before']} -> {info['verts_after']} Vertices"
        if info.get("backup"):
            msg += f", Backup '{info['backup']}'"
        if info["purged"]:
            msg += ", Speicher bereinigt"
        self.report({"INFO"}, msg)
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 2 — Laser-Scan
# ---------------------------------------------------------------------------
class SUKI_OT_laser_scan(_NeedsHighPoly, Operator):
    bl_idname = "suki.laser_scan"
    bl_label = "X-Ray Laser-Scan"
    bl_description = "BVH-Raycast: Extrempunkte in die Laser-Tabelle (RAM) schreiben"
    bl_options = {"REGISTER"}

    def execute(self, context):
        s = _settings(context)
        try:
            high = _require_high(context)
            table = laser.scan(high, context, samples=s.ray_samples, max_markers=s.max_markers)
        except (PipelineError, ValueError) as exc:
            self.report({"ERROR"}, f"Laser-Scan fehlgeschlagen: {exc}")
            return {"CANCELLED"}
        self.report(
            {"INFO"},
            f"Laser-Scan: {len(table)} Marker (Obergrenze {s.max_markers}, "
            f"Radius {table.radius:.3f}).",
        )
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 2b — Marker-Visualisierung umschalten
# ---------------------------------------------------------------------------
class SUKI_OT_toggle_markers(_NeedsHighPoly, Operator):
    bl_idname = "suki.toggle_markers"
    bl_label = "Marker anzeigen/ausblenden"
    bl_description = "Laser-Marker als Punktwolke im Viewport ein-/ausblenden"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = _settings(context)
        if laser.remove_marker_object():
            self.report({"INFO"}, "Marker-Anzeige entfernt.")
            return {"FINISHED"}
        table = laser.get_table(s.high_poly.name) if s.high_poly else None
        if table is None or len(table) == 0:
            self.report({"WARNING"}, "Kein Scan vorhanden — bitte zuerst Laser-Scan.")
            return {"CANCELLED"}
        laser.build_marker_object(table, context)
        self.report({"INFO"}, f"{len(table)} Marker eingeblendet.")
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 3 — Cage & Reduzierung
# ---------------------------------------------------------------------------
class SUKI_OT_cage_decimate(_NeedsHighPoly, Operator):
    bl_idname = "suki.cage_decimate"
    bl_label = "Cage erstellen & reduzieren"
    bl_description = "Low-Poly per Decimate + topologiegleicher Cage + Surface-Deform-Bindung"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = _settings(context)
        try:
            high = _require_high(context)
            low = geometry.build_low_poly(high, context, ratio=s.decimate_ratio)
            cage = geometry.build_cage_from(low, context, offset=s.cage_offset)
            geometry.bind_surface_deform(high, cage, context)
        except PipelineError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        s.low_poly = low
        s.cage_object = cage
        self.report(
            {"INFO"},
            f"Low-Poly '{low.name}' ({len(low.data.polygons)} Faces) + Cage erzeugt.",
        )
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 4 — Shrinkwrap an Laserpunkte
# ---------------------------------------------------------------------------
class SUKI_OT_shrinkwrap(Operator):
    bl_idname = "suki.shrinkwrap"
    bl_label = "Shrinkwrap anwenden"
    bl_description = "Low-Poly an die Originaloberflaeche + Laser-Standpunkte ziehen"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        s = _settings(context)
        return s.low_poly is not None and s.high_poly is not None

    def execute(self, context):
        s = _settings(context)
        if s.low_poly is None or s.high_poly is None:
            self.report({"ERROR"}, "Erst Schritt 3 (Cage & Reduzierung) ausfuehren.")
            return {"CANCELLED"}
        try:
            geometry.apply_shrinkwrap(s.low_poly, s.high_poly, context, mode=s.shrinkwrap_mode)
            table = laser.get_table(s.high_poly.name)
            moved = geometry.snap_to_markers(s.low_poly, table, context)
        except PipelineError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report(
            {"INFO"},
            f"Shrinkwrap angewandt, {moved} Vertices an Laser-Standpunkten fixiert.",
        )
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 5a — Smart UV Unwrap
# ---------------------------------------------------------------------------
class SUKI_OT_smart_unwrap(Operator):
    bl_idname = "suki.smart_unwrap"
    bl_label = "Smart UV Unwrap"
    bl_description = "Smart UV Project auf dem optimierten Low-Poly"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _settings(context).low_poly is not None

    def execute(self, context):
        s = _settings(context)
        if s.low_poly is None:
            self.report({"ERROR"}, "Kein Low-Poly vorhanden — erst Schritt 3.")
            return {"CANCELLED"}
        bakecore.smart_unwrap(
            s.low_poly, context, angle_limit=s.unwrap_angle, island_margin=s.island_margin
        )
        self.report({"INFO"}, "Smart UV Unwrap abgeschlossen.")
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Schritt 5b — Bake (Cage) + STL-Export
# ---------------------------------------------------------------------------
class SUKI_OT_bake(Operator):
    bl_idname = "suki.bake"
    bl_label = "Bake (Cage) + STL"
    bl_description = "High->Low Normal-Bake auf Cycles-GPU mit Cage, danach .STL-Export"
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        s = _settings(context)
        return s.low_poly is not None and s.high_poly is not None

    def execute(self, context):
        s = _settings(context)
        if s.low_poly is None or s.high_poly is None:
            self.report({"ERROR"}, "Low-/High-Poly fehlen — erst Schritte 3–5a.")
            return {"CANCELLED"}
        try:
            img, gpu = bakecore.bake_high_to_low(
                s.low_poly, s.high_poly, s.cage_object, context,
                cage_distance=s.cage_distance,
                bake_type=s.bake_type,
                size=int(s.bake_resolution),
            )
            path = bakecore.export_stl(s.low_poly, context, s.export_path)
        except PipelineError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, f"{s.bake_type}-Bake ({gpu}) fertig, Bild '{img.name}', STL: {path}")
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Automatik — Schritte 1–5a
# ---------------------------------------------------------------------------
class SUKI_OT_run_all(_NeedsHighPoly, Operator):
    bl_idname = "suki.run_all"
    bl_label = "Gesamte Schutzkette ausfuehren"
    bl_description = "Schritte 1–5a automatisch: Reparatur -> Scan -> Cage -> Shrinkwrap -> Unwrap"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = _settings(context)
        try:
            high = _require_high(context)
            # 1) Reparatur (Abbruch bei Fehlschlag)
            repair.repair(
                high, context, purge_orphans=s.purge_orphans, backup=s.backup_original
            )
            # 2) Laser-Scan
            table = laser.scan(high, context, samples=s.ray_samples, max_markers=s.max_markers)
            # 3) Cage & Reduzierung
            low = geometry.build_low_poly(high, context, ratio=s.decimate_ratio)
            cage = geometry.build_cage_from(low, context, offset=s.cage_offset)
            geometry.bind_surface_deform(high, cage, context)
            s.low_poly, s.cage_object = low, cage
            # 4) Shrinkwrap + Marker-Snap
            geometry.apply_shrinkwrap(low, high, context, mode=s.shrinkwrap_mode)
            moved = geometry.snap_to_markers(low, table, context)
            # 5a) Unwrap
            bakecore.smart_unwrap(
                low, context, angle_limit=s.unwrap_angle, island_margin=s.island_margin
            )
        except (PipelineError, ValueError) as exc:
            self.report({"ERROR"}, f"Schutzkette abgebrochen: {exc}")
            return {"CANCELLED"}
        self.report(
            {"INFO"},
            f"Schutzkette fertig: {len(table)} Marker, Low-Poly '{low.name}' "
            f"({len(low.data.polygons)} Faces), {moved} fixiert. Jetzt 'Bake' klicken.",
        )
        return {"FINISHED"}


classes = (
    SUKI_OT_auto_repair,
    SUKI_OT_laser_scan,
    SUKI_OT_toggle_markers,
    SUKI_OT_cage_decimate,
    SUKI_OT_shrinkwrap,
    SUKI_OT_smart_unwrap,
    SUKI_OT_bake,
    SUKI_OT_run_all,
)
