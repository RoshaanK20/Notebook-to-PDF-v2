"""Command-line interface for notebook_to_pdf."""

from __future__ import annotations

import argparse
from pathlib import Path

from .converter import batch_convert
from .file_manager import parse_selection
from .logging_config import configure_logging
from .watcher import watch_folder


def _ensure_dependencies() -> None:
    """Exit with an install hint if required packages are missing."""
    try:
        import nbconvert  # noqa: F401
        import nbformat  # noqa: F401
    except ImportError:
        print(
            "Missing dependencies. Install them with:\n"
            '  python -m pip install "nbconvert[webpdf]"\n'
            "  python -m playwright install chromium"
        )
        raise SystemExit(1)


def main(argv: list[str] | None = None) -> None:
    """Parse arguments and run conversion or watch mode."""
    _ensure_dependencies()
    configure_logging()

    parser = argparse.ArgumentParser(
        prog="notebook_to_pdf",
        description="Automatically convert Jupyter .ipynb files to PDFs.",
    )
    parser.add_argument(
        "folder",
        nargs="?",
        default=None,
        help="Notebook folder, or a notebook name/number when no folder is given.",
    )
    parser.add_argument(
        "selection",
        nargs="*",
        metavar="NOTEBOOK",
        help="Optional notebook names or lab numbers; separate multiple selections with commas.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Keep watching and convert new or updated notebooks automatically.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Also search subfolders.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="Watch-mode scan interval in seconds (default: 2).",
    )
    overwrite = parser.add_mutually_exclusive_group()
    overwrite.add_argument(
        "--force",
        action="store_true",
        help="Always reconvert notebooks, even when the PDF is already up to date.",
    )
    overwrite.add_argument(
        "--ask",
        action="store_true",
        help="Ask before replacing an existing PDF.",
    )
    args = parser.parse_args(argv)

    selectors = parse_selection(args.selection)
    selection_requested = bool(args.selection)

    if args.folder is None:
        folder = Path.cwd()
    else:
        candidate = Path(args.folder).expanduser()
        if candidate.is_dir():
            folder = candidate.resolve()
        elif (
            candidate.suffix.lower() == ".ipynb"
            or "," in args.folder
            or ("/" not in args.folder and "\\" not in args.folder)
        ):
            folder = Path.cwd()
            selectors = parse_selection([args.folder, *args.selection])
            selection_requested = True
        else:
            folder = candidate.resolve()

    if not folder.is_dir():
        print(f"Folder does not exist: {folder}")
        raise SystemExit(2)

    if args.force:
        overwrite_mode = "force"
    elif args.ask:
        overwrite_mode = "ask"
    else:
        overwrite_mode = "smart"

    if args.watch:
        if selection_requested:
            parser.error("--watch cannot be combined with notebook selections.")
        watch_folder(
            folder,
            args.recursive,
            max(0.5, args.interval),
            overwrite=overwrite_mode,
        )
    else:
        batch_convert(
            folder,
            args.recursive,
            selectors if selection_requested else None,
            overwrite=overwrite_mode,
        )


if __name__ == "__main__":
    main()
