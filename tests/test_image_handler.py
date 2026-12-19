"""Tests for local image embedding."""

import base64
from pathlib import Path

import nbformat

from notebook_to_pdf.image_handler import inline_local_images


def test_embeds_html_and_markdown_images_but_skips_fenced_code(tmp_path: Path):
    image = tmp_path / "tiny.png"
    image.write_bytes(b"sample image")
    notebook_path = tmp_path / "demo.ipynb"
    notebook = nbformat.v4.new_notebook(
        cells=[
            nbformat.v4.new_markdown_cell(
                '<img src="tiny.png" width="10">\n'
                "![plot](tiny.png)\n"
                '```html\n<img src="missing.png">\n```\n'
                "![remote](https://example.invalid/plot.png)"
            )
        ]
    )

    inline_local_images(notebook, notebook_path)
    source = notebook.cells[0].source

    assert source.count("data:image/png;base64,") == 2
    assert base64.b64encode(b"sample image").decode("ascii") in source
    assert '<img src="missing.png">' in source
    assert "https://example.invalid/plot.png" in source


def test_missing_local_image_is_reported(tmp_path: Path):
    notebook = nbformat.v4.new_notebook(
        cells=[nbformat.v4.new_markdown_cell("![missing](missing.png)")]
    )

    try:
        inline_local_images(notebook, tmp_path / "demo.ipynb")
    except FileNotFoundError:
        return
    raise AssertionError("Expected FileNotFoundError for missing image")
