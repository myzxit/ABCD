"""사용자 데이터 저장 경로 관리."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "AllInOneLens"


def _base_dir() -> Path:
    """OS 별 사용자 데이터 디렉터리."""
    if sys.platform.startswith("win"):
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        root = os.path.expanduser("~/Library/Application Support")
    else:
        root = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return Path(root) / APP_DIR_NAME


def data_dir() -> Path:
    d = Path(os.environ.get("ALLINONE_LENS_HOME") or _base_dir())
    d.mkdir(parents=True, exist_ok=True)
    return d


def sub_dir(name: str) -> Path:
    d = data_dir() / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_path() -> Path:
    return data_dir() / "lens.db"


def config_path() -> Path:
    return data_dir() / "config.json"


def session_path() -> Path:
    return data_dir() / "session.json"


def export_dir() -> Path:
    return sub_dir("exports")


def download_dir() -> Path:
    return sub_dir("downloads")


def log_dir() -> Path:
    return sub_dir("logs")


def assets_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "assets"
