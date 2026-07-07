#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Baut das installierbare Blender-5-Extension-ZIP.

Erzeugt `smart_unwrap_ki-<version>.zip` mit dem blender_manifest.toml im
Archiv-Root — genau das Format, das Blender 5 unter
'Edit > Preferences > Get Extensions > Install from Disk...' erwartet.

Benoetigt kein Blender. Aufruf aus dem Ordner, der `smart_unwrap_ki/` enthaelt
ODER aus `smart_unwrap_ki/` selbst:

    python3 build_extension.py
"""

import pathlib
import sys
import tomllib
import zipfile

EXCLUDE_DIRS = {"__pycache__", ".git"}
EXCLUDE_EXT = {".zip", ".md", ".pyc"}
EXCLUDE_NAMES = {"build_extension.py"}


def find_package(start: pathlib.Path) -> pathlib.Path:
    """Findet den Ordner mit dem blender_manifest.toml."""
    if (start / "blender_manifest.toml").exists():
        return start
    candidate = start / "smart_unwrap_ki"
    if (candidate / "blender_manifest.toml").exists():
        return candidate
    sys.exit("blender_manifest.toml nicht gefunden.")


def main() -> None:
    here = pathlib.Path(__file__).resolve().parent
    pkg = find_package(here)
    manifest = tomllib.load(open(pkg / "blender_manifest.toml", "rb"))
    zip_name = f"{manifest['id']}-{manifest['version']}.zip"
    zip_path = pkg.parent / zip_name

    files = []
    for p in pkg.rglob("*"):
        if p.is_dir() or any(part in EXCLUDE_DIRS for part in p.parts):
            continue
        if p.suffix in EXCLUDE_EXT or p.name in EXCLUDE_NAMES:
            continue
        files.append(p)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(files):
            z.write(p, p.relative_to(pkg).as_posix())

    print(f"Erstellt: {zip_path} ({zip_path.stat().st_size} Bytes, {len(files)} Dateien)")


if __name__ == "__main__":
    main()
