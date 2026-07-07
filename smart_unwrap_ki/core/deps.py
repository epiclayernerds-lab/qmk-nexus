# SPDX-License-Identifier: GPL-3.0-or-later
"""Laufzeit-Pruefungen fuer externe Abhaengigkeiten.

Die 3D-Print-Toolbox ist ein SEPARATES Add-on. Ihre Operatoren (Praefix
`mesh.print3d_*`) existieren nur, wenn es aktiviert ist. Statt hart abzustuerzen,
pruefen wir zur Laufzeit und geben eine klare Meldung zurueck.
"""

import bpy


def toolbox_available() -> bool:
    """True, wenn die 3D-Print-Toolbox-Operatoren verfuegbar sind."""
    ops = dir(bpy.ops.mesh)
    return any(name.startswith("print3d_") for name in ops)


def toolbox_hint() -> str:
    """Kurzer Hinweistext zur Aktivierung der Toolbox."""
    return (
        "3D-Print-Toolbox nicht aktiv. Aktivieren unter "
        "Edit > Preferences > Add-ons > '3D-Print Toolbox'."
    )
