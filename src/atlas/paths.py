from __future__ import annotations

import os
from pathlib import Path


def source_root() -> Path | None:
    package = Path(__file__).resolve().parent
    root = package.parent.parent

    if (root / "src" / "atlas").resolve() == package:
        if (root / "pyproject.toml").is_file():
            return root

    return None


def resource_root() -> Path:
    root = source_root()

    if root is not None:
        return root

    return Path(__file__).resolve().parent / "_defaults"


def data_root() -> Path:
    override = os.getenv("ATLAS_DATA_DIR")

    if override:
        return Path(override).expanduser().resolve()

    root = source_root()

    if root is not None:
        return root

    if os.name == "nt":
        base = Path(os.getenv(
            "LOCALAPPDATA",
            str(Path.home() / "AppData" / "Local"),
        ))
    else:
        base = Path(os.getenv(
            "XDG_DATA_HOME",
            str(Path.home() / ".local" / "share"),
        ))

    return base / "Atlas"
