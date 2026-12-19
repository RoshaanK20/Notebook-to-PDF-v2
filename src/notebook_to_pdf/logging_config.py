"""Logging setup for notebook_to_pdf."""

from __future__ import annotations

import logging


def configure_logging(level: int = logging.INFO) -> None:
    """Configure the root logger for this package if it has no handlers yet."""
    logger = logging.getLogger("notebook_to_pdf")
    if logger.handlers:
        return

    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a package logger, optionally nested under a submodule name."""
    if name is None or name == "notebook_to_pdf":
        return logging.getLogger("notebook_to_pdf")
    if name.startswith("notebook_to_pdf."):
        return logging.getLogger(name)
    return logging.getLogger(f"notebook_to_pdf.{name}")
