# SPDX-License-Identifier: GPL-3.0-or-later
"""Operatoren der Smart-Unwrap-KI-Pipeline.

Buendelt die Pipeline- (Schritte 1–5 + Automatik + Marker) und Chat-Operatoren.
"""

import bpy

from . import chat, pipeline

_classes = (*pipeline.classes, *chat.classes)


def register() -> None:
    for cls in _classes:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
