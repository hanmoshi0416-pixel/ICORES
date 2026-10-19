from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from .paths import project_root


def load_defaults(path: str | Path | None = None) -> dict[str, Any]:
    config_path = Path(path) if path is not None else project_root() / "config" / "defaults.json"
    return json.loads(config_path.read_text(encoding="utf-8"))


def merged_config(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    config = deepcopy(load_defaults())
    for key, value in (overrides or {}).items():
        if isinstance(config.get(key), dict) and isinstance(value, dict):
            config[key].update(value)
        else:
            config[key] = value
    return config


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load defaults and optionally merge a small JSON experiment override."""

    if path is None:
        return load_defaults()
    supplied = json.loads(Path(path).read_text(encoding="utf-8"))
    return _deep_merge(load_defaults(), supplied)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    output = deepcopy(base)
    for key, value in override.items():
        if isinstance(output.get(key), dict) and isinstance(value, dict):
            output[key] = _deep_merge(output[key], value)
        else:
            output[key] = value
    return output
