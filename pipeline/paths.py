"""Paths shared by the pipeline, all overridable by environment variable.

Defaults match the layout used while building; set STL_DATA_DIR to the cloned
GRID starter repository and STL_RAW_DIR to somewhere outside any repo.
"""
import os
from pathlib import Path

DATA = Path(os.environ.get("STL_DATA_DIR", "/tmp/grid/stl-hackathon-2026-grid-starter"))
RAW = Path(os.environ.get("STL_RAW_DIR", "/tmp/grid/raw"))
MAPS_JSON = Path(os.environ.get("STL_MAPS_JSON", str(RAW.parent / "maps.json")))
WEB_DATA = Path(os.environ.get("STL_WEB_DATA", "web/data"))
WEB_ASSETS = Path(os.environ.get("STL_WEB_ASSETS", "web/assets"))
