# SPDX-License-Identifier: GPL-3.0-or-later
"""Schritt 5 — Smart UV Unwrap, Cage-Baking (Cycles-GPU) und STL-Export.

Plattform-Erkennung fuer das GPU-Backend:
  * macOS   -> METAL
  * Windows -> OPTIX -> CUDA -> HIP -> ONEAPI (erstes verfuegbares)
  * Linux   -> OPTIX -> CUDA -> HIP -> ONEAPI
('MPS' ist ein PyTorch-Begriff; in Cycles heisst das Apple-Backend METAL.)
"""

import platform

import bpy

from . import butils
from .errors import PipelineError


# ---------------------------------------------------------------------------
# Smart UV Project
# ---------------------------------------------------------------------------
def smart_unwrap(low, context, *, angle_limit: float, island_margin: float):
    """Fuehrt Smart UV Project auf dem Low-Poly aus (angle_limit in Radiant)."""
    butils.activate_single(low, context)
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=angle_limit,
            island_margin=island_margin,
            correct_aspect=True,
            scale_to_bounds=False,
        )
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------------------
# Cycles-GPU-Konfiguration
# ---------------------------------------------------------------------------
def _backend_order() -> list[str]:
    system = platform.system()
    if system == "Darwin":
        return ["METAL"]
    return ["OPTIX", "CUDA", "HIP", "ONEAPI"]


def configure_cycles_gpu(context) -> str:
    """Stellt auf Cycles um und aktiviert die passende GPU. Gibt Info-Text zurueck."""
    scene = context.scene
    scene.render.engine = "CYCLES"

    addon = context.preferences.addons.get("cycles")
    if addon is None:
        scene.cycles.device = "CPU"
        return "Cycles-Addon nicht aktiv — CPU-Fallback"

    cprefs = addon.preferences
    chosen = None
    for backend in _backend_order():
        try:
            cprefs.compute_device_type = backend
        except TypeError:
            continue  # Backend auf dieser Plattform/Build nicht verfuegbar
        chosen = backend
        break

    if chosen is None:
        scene.cycles.device = "CPU"
        return "Keine GPU verfuegbar — CPU-Fallback"

    cprefs.get_devices()
    enabled = 0
    for dev in cprefs.devices:
        if dev.type == chosen:
            dev.use = True
            enabled += 1
        elif dev.type == "CPU":
            dev.use = False

    scene.cycles.device = "GPU" if enabled else "CPU"
    return f"{chosen}: {enabled} GPU-Geraet(e)" if enabled else f"{chosen}: keine Geraete, CPU"


# ---------------------------------------------------------------------------
# High -> Low Bake mit Cage
# ---------------------------------------------------------------------------
def _prepare_bake_target(low, *, bake_type: str = "NORMAL", size: int = 2048):
    """Legt Bild + Material mit aktivem Image-Texture-Node auf dem Low-Poly an."""
    img = bpy.data.images.new(f"{low.name}_{bake_type}", width=size, height=size)
    # Daten-Karten (kein sichtbares Farbbild) im linearen Non-Color-Raum halten.
    if bake_type in {"NORMAL", "DISPLACEMENT", "ROUGHNESS", "AO"}:
        try:
            img.colorspace_settings.name = "Non-Color"
        except (TypeError, KeyError):
            pass
    mat = bpy.data.materials.new(low.name + "_BakeMat")
    mat.use_nodes = True
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.select = True
    mat.node_tree.nodes.active = tex

    if low.data.materials:
        low.data.materials[0] = mat
    else:
        low.data.materials.append(mat)
    return img


def bake_high_to_low(
    low, high, cage, context, *, cage_distance: float, bake_type: str = "NORMAL", size: int = 2048
):
    """Backt vom High- aufs Low-Poly (Selected-to-Active) mit Cage. Gibt (img, gpu_info)."""
    if low.data.uv_layers.active is None:
        raise PipelineError("Low-Poly hat keine UV-Map — bitte zuerst Smart-Unwrap ausfuehren.")

    gpu_info = configure_cycles_gpu(context)
    img = _prepare_bake_target(low, bake_type=bake_type, size=size)

    bake = context.scene.render.bake
    bake.use_selected_to_active = True
    bake.cage_extrusion = cage_distance
    if cage is not None:
        bake.use_cage = True
        bake.cage_object = cage
    else:
        bake.use_cage = False

    # Selektion: High (Quelle) + Low (aktives Ziel).
    butils.ensure_object_mode(context)
    butils.deselect_all(context)
    high.select_set(True)
    low.select_set(True)
    context.view_layer.objects.active = low

    try:
        bpy.ops.object.bake(type=bake_type)
    except RuntimeError as exc:
        raise PipelineError(f"Bake fehlgeschlagen: {exc}")

    return img, gpu_info


# ---------------------------------------------------------------------------
# STL-Export
# ---------------------------------------------------------------------------
def export_stl(obj, context, filepath: str) -> str:
    """Exportiert obj als .STL (neuer wm.stl_export, Fallback altes export_mesh.stl)."""
    butils.activate_single(obj, context)
    path = bpy.path.abspath(filepath)

    if hasattr(bpy.ops.wm, "stl_export"):
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
    elif hasattr(bpy.ops, "export_mesh") and hasattr(bpy.ops.export_mesh, "stl"):
        bpy.ops.export_mesh.stl(filepath=path, use_selection=True)
    else:
        raise PipelineError("Kein STL-Exporter verfuegbar (wm.stl_export fehlt).")
    return path
