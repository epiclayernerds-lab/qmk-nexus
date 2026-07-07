# SPDX-License-Identifier: GPL-3.0-or-later
"""Schritt 1 — Automatische Vorab-Reparatur des High-Poly.

Nutzt die 3D-Print-Toolbox (Make-Manifold / Clean-Distorted) plus Basis-
Hygiene (doppelte Vertices, lose Geometrie, Normalen). Fehlt die Toolbox,
wird sauber abgebrochen (PipelineError) — kein harter Absturz. Optional wird
danach der Speicher via orphans_purge bereinigt.
"""

import bpy

from . import butils, deps
from .errors import PipelineError


def repair(obj, context, *, purge_orphans: bool = True, backup: bool = False) -> dict:
    """Repariert obj in-place. Gibt eine kleine Zusammenfassung zurueck.

    :param backup: wenn True, wird vorher eine unsichtbare Kopie gesichert.
    :raises PipelineError: wenn die 3D-Print-Toolbox fehlt.
    """
    if not deps.toolbox_available():
        raise PipelineError(deps.toolbox_hint())

    backup_name = None
    if backup:
        backup_name = butils.create_backup(obj, context).name

    verts_before = len(obj.data.vertices)
    butils.activate_single(obj, context)

    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.mesh.select_all(action="SELECT")

        # Basis-Hygiene.
        bpy.ops.mesh.remove_doubles(threshold=1e-4)
        bpy.ops.mesh.delete_loose()
        bpy.ops.mesh.normals_make_consistent(inside=False)

        # Toolbox-Reparaturen (jeweils tolerant gegen leere Selektion).
        if hasattr(bpy.ops.mesh, "print3d_clean_distorted"):
            try:
                bpy.ops.mesh.print3d_clean_distorted()
            except RuntimeError:
                pass
        if hasattr(bpy.ops.mesh, "print3d_clean_non_manifold"):
            try:
                bpy.ops.mesh.print3d_clean_non_manifold()
            except RuntimeError:
                pass
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")

    purged = _purge(context) if purge_orphans else False

    return {
        "verts_before": verts_before,
        "verts_after": len(obj.data.vertices),
        "purged": purged,
        "backup": backup_name,
    }


def _purge(context) -> bool:
    """orphans_purge robust ausfuehren (ggf. mit Outliner-Override)."""
    try:
        bpy.ops.outliner.orphans_purge(
            do_local_ids=True, do_linked_ids=True, do_recursive=True
        )
        return True
    except RuntimeError:
        pass

    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "OUTLINER":
                with context.temp_override(window=window, area=area):
                    bpy.ops.outliner.orphans_purge(
                        do_local_ids=True, do_linked_ids=True, do_recursive=True
                    )
                return True
    return False
