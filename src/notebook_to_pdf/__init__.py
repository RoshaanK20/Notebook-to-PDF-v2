"""Convert Jupyter notebooks to PDFs."""

from .converter import (
    ConversionOutcome,
    batch_convert,
    classify_conversion_error,
    convert_notebook,
    format_conversion_failure,
)
from .exceptions import NotebookToPdfError
from .file_manager import find_notebooks, parse_selection, select_notebooks
from .image_handler import inline_local_images, local_image_data_uri
from .notebook_utils import (
    file_signature,
    is_effectively_empty,
    pdf_is_up_to_date,
    pdf_signature_path,
)
from .watcher import watch_folder

__all__ = [
    "ConversionOutcome",
    "NotebookToPdfError",
    "batch_convert",
    "classify_conversion_error",
    "convert_notebook",
    "file_signature",
    "find_notebooks",
    "format_conversion_failure",
    "inline_local_images",
    "is_effectively_empty",
    "local_image_data_uri",
    "parse_selection",
    "pdf_is_up_to_date",
    "pdf_signature_path",
    "select_notebooks",
    "watch_folder",
]

__version__ = "1.0.0"
