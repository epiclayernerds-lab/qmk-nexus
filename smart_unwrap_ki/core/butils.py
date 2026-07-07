# SPDX-License-Identifier: GPL-3.0-or-later
"""Kleine bpy-Kontext-Helfer, die mehrere Pipeline-Schritte teilen."""

import bpy


def ensure_object_mode(context) -> None:
    """Sicherstellen, dass wir im Object-Mode sind (falls moeglich)."""
    if context.mode != "OBJECT" and context.active_object is not None:
        bpy.ops.object.mode_set(mode="OBJECT")


def deselect_all(context) -> None:
    for obj in list(context.selected_objects):
        obj.select_set(False)


def activate_single(obj, context):
    """obj als einziges selektiertes + aktives Objekt setzen (Object-Mode)."""
    ensure_object_mode(context)
    deselect_all(context)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    return obj


def duplicate(obj, context, new_name: str):
    """obj kopieren (nicht verlinkt) und die Kopie zurueckgeben."""
    activate_single(obj, context)
    bpy.ops.object.duplicate(linked=False)
    dup = context.active_object
    dup.name = new_name
    dup.data.name = new_name + "_mesh"
    return dup


def apply_modifier(obj, context, name: str) -> None:
    activate_single(obj, context)
    bpy.ops.object.modifier_apply(modifier=name)
