from pathlib import Path

import atlas
import yaml


def test_packaged_defaults_match_repository():
    root = Path(__file__).resolve().parents[1]
    defaults = Path(atlas.__file__).resolve().parent / "_defaults"

    paths = [
        "config/atlas.yaml",
        "config/models.yaml",
        "config/identity/identity.yaml",
        "config/identity/personality.yaml",
        "config/identity/preferences.yaml",
        "config/identity/principles.yaml",
        "config/identity/capabilities.yaml",
    ]

    for name in paths:
        expected = yaml.safe_load(
            (root / name).read_text(encoding="utf-8-sig")
        )
        actual = yaml.safe_load(
            (defaults / name).read_text(encoding="utf-8-sig")
        )
        assert actual == expected, name
