#!/usr/bin/env python3
"""Backward-compatible launcher for the notebook_to_pdf package.

Prefer:
    python -m notebook_to_pdf
"""

from __future__ import annotations

import sys
from pathlib import Path


def _prepare_import_path() -> None:
    """Prefer the src/ package over this launcher file when both exist."""
    root = Path(__file__).resolve().parent
    # This file would otherwise shadow the installed/src package name.
    sys.modules.pop("notebook_to_pdf", None)
    sys.path = [entry for entry in sys.path if Path(entry).resolve() != root]
    src = root / "src"
    if src.is_dir():
        sys.path.insert(0, str(src))


_prepare_import_path()

from notebook_to_pdf.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
