"""Tests for notebook discovery and selection."""

from pathlib import Path

from notebook_to_pdf.file_manager import parse_selection, select_notebooks


def test_selects_lab_numbers_and_filenames_without_duplicates():
    notebooks = [
        Path("Lab_01.ipynb"),
        Path("Lab_12.ipynb"),
        Path("Lab_13.ipynb"),
    ]

    selected = select_notebooks(
        notebooks,
        ["12", "Lab_13.ipynb", "13"],
    )

    assert selected == [Path("Lab_12.ipynb"), Path("Lab_13.ipynb")]


def test_splits_comma_separated_arguments():
    assert parse_selection(["12, 13", "Lab_01.ipynb"]) == [
        "12",
        "13",
        "Lab_01.ipynb",
    ]
