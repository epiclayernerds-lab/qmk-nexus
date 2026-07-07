# SPDX-License-Identifier: GPL-3.0-or-later
"""Smart-Unwrap KI — Blender 5 Extension.

Kein bl_info mehr: Metadaten liegen im blender_manifest.toml (Extensions-System).
Diese Datei buendelt nur noch die Registrierung aller Submodule.

Registrierungs-Reihenfolge ist wichtig:
  1. properties  (PropertyGroups muessen existieren, bevor sie an Scene gehaengt werden)
  2. operators   (die Buttons/Ops im Panel referenzieren)
  3. ui          (Panels, die properties + operators verwenden)
"""

from . import properties
from . import operators
from . import ui

# Reihenfolge zaehlt: erst Daten, dann Operatoren, dann UI.
_modules = (
    properties,
    operators,
    ui,
)


def register() -> None:
    for mod in _modules:
        mod.register()


def unregister() -> None:
    # Umgekehrte Reihenfolge beim Abbauen.
    for mod in reversed(_modules):
        mod.unregister()
