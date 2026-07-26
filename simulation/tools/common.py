"""Shared configuration helpers."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "simulation" / "config"
OUTPUT_DIR = ROOT / "simulation" / "output"

def load_json(name: str) -> dict[str, Any]:
    path = CONFIG_DIR / name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing configuration file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"Top-level configuration must be an object: {path}")
    return data
