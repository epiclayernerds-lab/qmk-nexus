# SPDX-License-Identifier: GPL-3.0-or-later
"""Schritte 3 & 4 — Cage, Reduzierung, Surface-Deform-Bindung, Shrinkwrap.

Wichtiger Korrektheits-Hinweis (Bake-Cage):
Blenders Bake-Cage muss dieselbe Topologie (Vertex-/Face-Anzahl) wie das
Ziel-Mesh (Low-Poly) haben. Deshalb wird der Cage NICHT aus dem High-Poly,
sondern als versetzte Kopie des Low-Poly erzeugt. Die SURFACE_DEFORM-Bindung
High -> Cage ist topologie-unabhaengig und funktioniert trotzdem.
"""

import bmesh
import bpy
from mathutils.kdtree import KDTree

from . import butils
from .errors import PipelineError


# ---------------------------------------------------------------------------
# Schritt 3a — Reduzierung zum Low-Poly
# ---------------------------------------------------------------------------
def build_low_poly(high, context, *, ratio: float):
    """Dupliziert das High-Poly und reduziert es per Decimate (COLLAPSE)."""
    low = butils.duplicate(high, context, high.name + "_Low")
    dec = low.modifiers.new("SUKI_Decimate", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = max(0.001, min(1.0, ratio))
    butils.apply_modifier(low, context, dec.name)
    if len(low.data.polygons) == 0:
        raise PipelineError("Reduzierung ergab ein leeres Mesh — Ratio zu klein?")
    return low


# ---------------------------------------------------------------------------
# Schritt 3b — Kontur-Gitter (Cage) aus dem Low-Poly
# ---------------------------------------------------------------------------
def build_cage_from(low, context, *, offset: float):
    """Erzeugt den Cage als entlang der Normalen versetzte Low-Poly-Kopie."""
    cage = butils.duplicate(low, context, low.name.replace("_Low", "") + "_Cage")
    if offset > 0.0:
        _offset_along_normals(cage, offset)
    cage.display_type = "WIRE"
    cage.hide_render = True
    return cage


def _offset_along_normals(obj, distance: float) -> None:
    """Schiebt jeden Vertex entlang seiner Normalen nach aussen."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * distance
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


# ---------------------------------------------------------------------------
# Schritt 3c — Surface-Deform-Bindung High -> Cage
# ---------------------------------------------------------------------------
def bind_surface_deform(high, cage, context):
    """Bindet das High-Poly per SURFACE_DEFORM elastisch an den Cage."""
    butils.activate_single(high, context)
    sd = high.modifiers.new("SUKI_SurfaceDeform", "SURFACE_DEFORM")
    sd.target = cage
    with context.temp_override(object=high, active_object=high, selected_objects=[high]):
        bpy.ops.object.surfacedeform_bind(modifier=sd.name)
    return sd


# ---------------------------------------------------------------------------
# Schritt 4a — Shrinkwrap: Low-Poly an die Originaloberflaeche ziehen
# ---------------------------------------------------------------------------
def apply_shrinkwrap(low, target, context, *, mode: str):
    """SHRINKWRAP-Modifier auf das Low-Poly, an target ausrichten, dann anwenden."""
    butils.activate_single(low, context)
    sw = low.modifiers.new("SUKI_Shrinkwrap", "SHRINKWRAP")
    sw.wrap_method = mode          # TARGET_PROJECT / NEAREST_SURFACEPOINT / NEAREST_VERTEX
    sw.wrap_mode = "ON_SURFACE"
    sw.target = target
    butils.apply_modifier(low, context, sw.name)


# ---------------------------------------------------------------------------
# Schritt 4b — An den Laser-Standpunkten "erstarren"
# ---------------------------------------------------------------------------
def snap_to_markers(low, table, context) -> int:
    """Zieht die naechstgelegenen Low-Poly-Vertices exakt auf die Marker.

    Garantiert, dass die Spitzen/Extrempunkte aus dem Laser-Scan getroffen
    werden, selbst wenn die Reduzierung sie sonst geglaettet haette.
    """
    if table is None or len(table) == 0:
        return 0

    butils.ensure_object_mode(context)
    mesh = low.data
    mw = low.matrix_world
    mw_inv = mw.inverted()

    kd = KDTree(len(mesh.vertices))
    for i, v in enumerate(mesh.vertices):
        kd.insert(mw @ v.co, i)     # Welt-Koordinaten
    kd.balance()

    moved = 0
    for world_co in table.coords:   # Marker liegen in Welt-Koordinaten vor
        _, idx, _ = kd.find(world_co)
        if idx is not None:
            mesh.vertices[idx].co = mw_inv @ world_co
            moved += 1
    mesh.update()
    return moved
