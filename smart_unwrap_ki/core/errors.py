# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemeinsame Fehlertypen der Pipeline."""


class PipelineError(Exception):
    """Erwarteter, benutzerlesbarer Fehler.

    Operatoren fangen diesen Typ und melden ihn als sauberes {'ERROR'},
    statt einen Stacktrace zu werfen.
    """
