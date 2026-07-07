# SPDX-License-Identifier: GPL-3.0-or-later
"""Schritt 2 — Virtueller X-Ray / Laser-Scan via BVH-Raycast.

Idee: Aus vielen Richtungen rund um das High-Poly werden unsichtbare Laser-
strahlen von aussen nach innen geschossen (mathutils.bvhtree.BVHTree.ray_cast).
Der jeweils erste Treffer ist der aeusserste Oberflaechenpunkt in dieser
Richtung. Aus allen Treffern werden die extremsten Punkte (Stacheln, Finger,
Kanten) ausgewaehlt und in einer leichtgewichtigen Marker-Tabelle im RAM
zwischengespeichert.

Die Tabelle ist bewusst NICHT im .blend gespeichert, sondern lebt in einem
modul-globalen Dict (ultraleicht, pro High-Poly-Objekt). Spaetere Schritte
(Shrinkwrap) laden sie von hier.
"""

from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


# ---------------------------------------------------------------------------
# In-RAM Marker-Tabelle
# ---------------------------------------------------------------------------
class LaserTable:
    """Ultraleichte Vektor-Tabelle der Extrempunkte eines Scans."""

    __slots__ = ("object_name", "coords", "normals", "center", "radius")

    def __init__(self, object_name: str, center: Vector, radius: float):
        self.object_name = object_name
        self.center = center.copy()
        self.radius = radius
        # Flache Listen (co = Weltkoordinate, no = Normale am Treffer).
        self.coords: list[Vector] = []
        self.normals: list[Vector] = []

    def __len__(self) -> int:
        return len(self.coords)


# Modul-globaler Cache: object_name -> LaserTable. Bewusst RAM-only.
_TABLES: dict[str, LaserTable] = {}


def get_table(object_name: str) -> LaserTable | None:
    return _TABLES.get(object_name)


def marker_count(object_name: str) -> int:
    table = _TABLES.get(object_name)
    return len(table) if table else 0


def clear_table(object_name: str) -> None:
    _TABLES.pop(object_name, None)


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
def _fibonacci_directions(count: int) -> list[Vector]:
    """Gleichmaessig auf der Einheitskugel verteilte Richtungen (Fibonacci)."""
    count = max(4, count)
    dirs: list[Vector] = []
    golden = math.pi * (3.0 - math.sqrt(5.0))  # goldener Winkel
    for i in range(count):
        z = 1.0 - (2.0 * i + 1.0) / count
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden * i
        dirs.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)))
    return dirs


def _build_bvh(obj: bpy.types.Object, depsgraph) -> tuple[BVHTree, Vector, float]:
    """BVH-Baum in Weltkoordinaten + Bounding-Sphere (center, radius)."""
    obj_eval = obj.evaluated_get(depsgraph)
    mesh = obj_eval.to_mesh()
    try:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.transform(obj_eval.matrix_world)  # in Weltkoordinaten
        bm.normal_update()

        coords = [v.co.copy() for v in bm.verts]
        bvh = BVHTree.FromBMesh(bm)
        bm.free()
    finally:
        obj_eval.to_mesh_clear()

    if not coords:
        raise ValueError("Mesh hat keine Vertices.")

    center = sum(coords, Vector((0.0, 0.0, 0.0))) / len(coords)
    radius = max((c - center).length for c in coords)
    return bvh, center, max(radius, 1e-6)


# ---------------------------------------------------------------------------
# Hauptfunktion
# ---------------------------------------------------------------------------
def scan(obj: bpy.types.Object, context, *, samples: int, max_markers: int) -> LaserTable:
    """Fuehrt den Laser-Scan aus und legt die Marker-Tabelle im RAM ab.

    :param samples:      Laser-Richtungen pro Achse (total ~ samples**2).
    :param max_markers:  feste Obergrenze der gespeicherten Extrempunkte.
    :returns:            die gefuellte LaserTable (auch im _TABLES-Cache).
    :raises ValueError:  bei leerem Mesh oder wenn kein Strahl trifft.
    """
    depsgraph = context.evaluated_depsgraph_get()
    bvh, center, radius = _build_bvh(obj, depsgraph)

    n_dirs = min(20000, max(32, samples * samples))
    directions = _fibonacci_directions(n_dirs)
    start_dist = radius * 2.0

    # Fortschrittsbalken (Status-Leiste) waehrend des Raycasts.
    wm = context.window_manager
    wm.progress_begin(0, n_dirs)

    # Kandidaten sammeln: (score, co, normal). score = Abstand vom Zentrum,
    # damit die "extremsten" Punkte (Spitzen) oben landen.
    hits: list[tuple[float, Vector, Vector]] = []
    try:
        for i, d in enumerate(directions):
            origin = center + d * start_dist
            location, normal, index, distance = bvh.ray_cast(origin, -d)
            if location is not None:
                score = (location - center).length
                hits.append((score, location, normal if normal else d))
            if (i & 63) == 0:
                wm.progress_update(i)
    finally:
        wm.progress_end()

    if not hits:
        raise ValueError("Kein Laserstrahl hat das Mesh getroffen.")

    # Extremste zuerst, dann auf die feste Obergrenze kappen.
    hits.sort(key=lambda h: h[0], reverse=True)

    table = LaserTable(obj.name, center, radius)
    seen: set[tuple[int, int, int]] = set()
    # Dedupe-Raster: verhindert Punktcluster an derselben Spitze.
    cell = radius / 256.0 if radius > 0 else 1e-4
    for score, co, no in hits:
        key = (round(co.x / cell), round(co.y / cell), round(co.z / cell))
        if key in seen:
            continue
        seen.add(key)
        table.coords.append(co.copy())
        table.normals.append(no.copy())
        if len(table) >= max_markers:
            break

    _TABLES[obj.name] = table
    return table


# ---------------------------------------------------------------------------
# Visualisierung
# ---------------------------------------------------------------------------
MARKER_OBJECT_NAME = "SmartUnwrap_LaserMarker"


def build_marker_object(table: LaserTable, context):
    """Erzeugt/aktualisiert ein Vertex-Wolken-Objekt an den Marker-Positionen."""
    mesh = bpy.data.meshes.get(MARKER_OBJECT_NAME)
    if mesh is None:
        mesh = bpy.data.meshes.new(MARKER_OBJECT_NAME)
    mesh.clear_geometry()
    mesh.from_pydata([co[:] for co in table.coords], [], [])
    mesh.update()

    obj = bpy.data.objects.get(MARKER_OBJECT_NAME)
    if obj is None:
        obj = bpy.data.objects.new(MARKER_OBJECT_NAME, mesh)
        context.scene.collection.objects.link(obj)
    else:
        obj.data = mesh

    obj.show_in_front = True
    obj.display_type = "WIRE"
    return obj


def remove_marker_object() -> bool:
    obj = bpy.data.objects.get(MARKER_OBJECT_NAME)
    if obj is None:
        return False
    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh and mesh.users == 0:
        bpy.data.meshes.remove(mesh)
    return True
