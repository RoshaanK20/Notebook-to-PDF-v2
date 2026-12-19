"""Tests for notebook validation and hashing."""

import time
from pathlib import Path

import nbformat

from notebook_to_pdf.notebook_utils import (
    file_signature,
    is_effectively_empty,
    pdf_is_up_to_date,
    write_stored_signature,
)


def test_empty_notebook_is_detected(tmp_path: Path):
    notebook_path = tmp_path / "empty.ipynb"
    notebook_path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(
                cells=[nbformat.v4.new_code_cell(""), nbformat.v4.new_markdown_cell("   ")]
            )
        ),
        encoding="utf-8",
    )

    assert is_effectively_empty(notebook_path) is True


def test_notebook_with_code_is_not_empty(tmp_path: Path):
    notebook_path = tmp_path / "filled.ipynb"
    notebook_path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("print(1)")])
        ),
        encoding="utf-8",
    )

    assert is_effectively_empty(notebook_path) is False


def test_file_signature_changes_with_content(tmp_path: Path):
    path = tmp_path / "demo.ipynb"
    path.write_text("first", encoding="utf-8")
    first = file_signature(path)

    path.write_text("second", encoding="utf-8")
    second = file_signature(path)

    assert first != second
    assert len(first) == 64


def test_pdf_is_up_to_date_uses_stored_signature(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    notebook_path.write_text("notebook", encoding="utf-8")
    pdf_path = tmp_path / "demo.pdf"
    pdf_path.write_bytes(b"pdf")

    write_stored_signature(pdf_path, file_signature(notebook_path))
    assert pdf_is_up_to_date(notebook_path, pdf_path) is True

    notebook_path.write_text("changed", encoding="utf-8")
    assert pdf_is_up_to_date(notebook_path, pdf_path) is False


def test_pdf_is_up_to_date_falls_back_to_mtime(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    notebook_path.write_text("notebook", encoding="utf-8")
    time.sleep(0.05)
    pdf_path = tmp_path / "demo.pdf"
    pdf_path.write_bytes(b"pdf")

    assert pdf_is_up_to_date(notebook_path, pdf_path) is True

    time.sleep(0.05)
    notebook_path.write_text("changed", encoding="utf-8")
    assert pdf_is_up_to_date(notebook_path, pdf_path) is False
