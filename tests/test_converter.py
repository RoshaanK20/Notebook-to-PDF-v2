"""Tests for PDF conversion helpers and error reporting."""

from pathlib import Path
from unittest.mock import patch

import nbformat
from nbformat.reader import NotJSONError

from notebook_to_pdf import converter
from notebook_to_pdf.converter import (
    ConversionOutcome,
    classify_conversion_error,
    convert_notebook,
    format_conversion_failure,
)
from notebook_to_pdf.notebook_utils import file_signature, pdf_signature_path, write_stored_signature


def _write_notebook(path: Path, text: str = "A sample notebook") -> None:
    path.write_text(
        nbformat.writes(
            nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell(text)])
        ),
        encoding="utf-8",
    )


class FakeExporter:
    exclude_input_prompt = False
    exclude_output_prompt = False

    def __init__(self, body: bytes = b"%PDF-fake"):
        self.body = body

    def from_notebook_node(self, notebook, resources):
        return self.body, resources


def test_missing_image_is_identified():
    error = FileNotFoundError("Local notebook image not found: /tmp/missing.png")
    category, detail, hint = classify_conversion_error(error)

    assert category == "Missing image"
    assert "missing.png" in detail
    assert "image path" in hint.lower()


def test_corrupted_notebook_is_identified():
    error = NotJSONError("Notebook does not appear to be JSON: '{bad'")
    category, detail, hint = classify_conversion_error(error)

    assert category == "Corrupted notebook"
    assert "JSON" in detail
    assert hint


def test_missing_chromium_is_identified():
    error = RuntimeError(
        "No suitable chromium executable found on the system. "
        "Please use '--allow-chromium-download' to allow downloading one,"
        "or install it using `playwright install chromium`."
    )
    category, detail, hint = classify_conversion_error(error)

    assert category == "Missing Chromium"
    assert "chromium" in detail.lower()
    assert "playwright install chromium" in hint


def test_pdf_rendering_failure_is_identified():
    error = TimeoutError("page.goto: Timeout 30000ms exceeded.")
    category, detail, hint = classify_conversion_error(error)

    assert category == "PDF rendering failed"
    assert "Timeout" in detail
    assert hint


def test_format_conversion_failure_includes_category_and_hint():
    report = format_conversion_failure(
        Path("demo.ipynb"),
        FileNotFoundError("Local notebook image not found: plots/a.png"),
    )

    assert "[FAIL] demo.ipynb: Missing image" in report
    assert "plots/a.png" in report
    assert "Hint:" in report


def test_answer_no_preserves_existing_pdf(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"original PDF")

    with patch("builtins.input", return_value="n"):
        result = convert_notebook(notebook_path, output_dir, overwrite="ask")

    assert result is ConversionOutcome.SKIPPED_KEEP_EXISTING
    assert pdf_path.read_bytes() == b"original PDF"


def test_answer_yes_replaces_existing_pdf(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"original PDF")

    with (
        patch("builtins.input", return_value="y"),
        patch.object(converter, "WebPDFExporter", lambda: FakeExporter(b"replacement PDF")),
    ):
        result = convert_notebook(notebook_path, output_dir, overwrite="ask")

    assert result is ConversionOutcome.CONVERTED
    assert pdf_path.read_bytes() == b"replacement PDF"
    assert pdf_signature_path(pdf_path).is_file()


def test_smart_overwrite_skips_up_to_date_pdf(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path, "unchanged")
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"existing PDF")
    write_stored_signature(pdf_path, file_signature(notebook_path))

    with patch.object(converter, "WebPDFExporter") as exporter_cls:
        result = convert_notebook(notebook_path, output_dir, overwrite="smart")

    assert result is ConversionOutcome.SKIPPED_UP_TO_DATE
    assert pdf_path.read_bytes() == b"existing PDF"
    exporter_cls.assert_not_called()


def test_smart_overwrite_reconverts_when_notebook_changes(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path, "old content")
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"stale PDF")
    write_stored_signature(pdf_path, "outdated-signature")

    _write_notebook(notebook_path, "new content")

    with patch.object(converter, "WebPDFExporter", lambda: FakeExporter(b"fresh PDF")):
        result = convert_notebook(notebook_path, output_dir, overwrite="smart")

    assert result is ConversionOutcome.CONVERTED
    assert pdf_path.read_bytes() == b"fresh PDF"
    assert pdf_signature_path(pdf_path).read_text(encoding="utf-8").strip() == file_signature(
        notebook_path
    )


def test_force_overwrite_reconverts_even_when_up_to_date(tmp_path: Path):
    notebook_path = tmp_path / "demo.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "demo.pdf"
    pdf_path.write_bytes(b"existing PDF")
    write_stored_signature(pdf_path, file_signature(notebook_path))

    with patch.object(converter, "WebPDFExporter", lambda: FakeExporter(b"forced PDF")):
        result = convert_notebook(notebook_path, output_dir, overwrite="force")

    assert result is ConversionOutcome.CONVERTED
    assert pdf_path.read_bytes() == b"forced PDF"


def test_batch_convert_shows_progress_and_completion(tmp_path: Path, capsys):
    for index in range(3):
        _write_notebook(tmp_path / f"Lab_{index:02d}.ipynb", f"Notebook {index}")

    with patch.object(converter, "WebPDFExporter", lambda: FakeExporter()):
        converter.batch_convert(tmp_path, recursive=False)

    output = capsys.readouterr().out
    assert "Found 3 notebook(s)." in output
    assert "Completed: 3/3" in output
    assert "Finished: 3 converted, 0 up to date, 0 empty notebook(s) skipped." in output


def test_batch_convert_reports_up_to_date_skips(tmp_path: Path, capsys):
    notebook_path = tmp_path / "Lab_01.ipynb"
    _write_notebook(notebook_path)
    output_dir = tmp_path / "PDFs"
    output_dir.mkdir()
    pdf_path = output_dir / "Lab_01.pdf"
    pdf_path.write_bytes(b"existing")
    write_stored_signature(pdf_path, file_signature(notebook_path))

    with patch.object(converter, "WebPDFExporter") as exporter_cls:
        converter.batch_convert(tmp_path, recursive=False, overwrite="smart")

    output = capsys.readouterr().out
    assert "Finished: 0 converted, 1 up to date, 0 empty notebook(s) skipped." in output
    exporter_cls.assert_not_called()
