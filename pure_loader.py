"""Load the integration's Home-Assistant-free modules (catalog, const) without
running its ``__init__`` (which imports Home Assistant), for tools and pure tests.

The installed aiofenecon wins; a sibling source checkout only stands in for none.
"""

from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = ROOT / "custom_components" / "fenecon"
_NAME = "fenecon_pure"

try:
    import aiofenecon  # noqa: F401
except ImportError:
    sys.path.insert(0, str(ROOT.parent / "aiofenecon" / "src"))


def pure(module: str) -> types.ModuleType:
    """Import ``custom_components/fenecon/<module>.py`` as ``fenecon_pure.<module>``."""
    if _NAME not in sys.modules:
        package = types.ModuleType(_NAME)
        package.__path__ = [str(PKG)]
        sys.modules[_NAME] = package
    return importlib.import_module(f"{_NAME}.{module}")
