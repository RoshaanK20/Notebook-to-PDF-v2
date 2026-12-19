"""Notebook validation and content hashing helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path

import nbformat


def is_effectively_empty(notebook_path: Path) -> bool:
    """Return True if the notebook has no meaningful cell content."""
    try:
        notebook = nbformat.read(notebook_path, as_version=4)
        for cell in notebook.cells:
            if cell.cell_type == "code":
                if cell.source.strip() or cell.get("outputs"):
                    return False
            elif cell.source.strip():
                return False
        return True
    except Exception:
        # Let the normal conversion step report malformed notebooks.
        return False


def file_signature(path: Path) -> str:
    """Hash file contents so watch mode notices edits, not just timestamps."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pdf_signature_path(pdf_path: Path) -> Path:
    """Return the sidecar path that stores the notebook hash for a PDF."""
    return Path(f"{pdf_path}.sha256")


def read_stored_signature(pdf_path: Path) -> str | None:
    """Read the notebook hash recorded for an existing PDF, if any."""
    signature_file = pdf_signature_path(pdf_path)
    if not signature_file.is_file():
        return None
    try:
        return signature_file.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def write_stored_signature(pdf_path: Path, signature: str) -> None:
    """Record the notebook hash that produced this PDF."""
    pdf_signature_path(pdf_path).write_text(f"{signature}\n", encoding="utf-8")


def pdf_is_up_to_date(notebook_path: Path, pdf_path: Path) -> bool:
    """Return True when the PDF already reflects the current notebook contents."""
    if not pdf_path.is_file():
        return False

    current = file_signature(notebook_path)
    stored = read_stored_signature(pdf_path)
    if stored is not None:
        return stored == current

    # PDFs created before signature tracking: treat as current when the notebook
    # has not been modified since the PDF was written.
    try:
        return notebook_path.stat().st_mtime <= pdf_path.stat().st_mtime
    except OSError:
        return False
