"""Local image inlining for notebook Markdown and HTML."""

from __future__ import annotations

import base64
import html
import mimetypes
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

HTML_IMAGE_SOURCE = re.compile(
    r'(<img\b[^>]*?\bsrc\s*=\s*)(["\']?)([^"\'\s>]+)(["\']?)',
    re.IGNORECASE,
)
MARKDOWN_IMAGE_SOURCE = re.compile(r"(!\[[^\]]*\]\()(<[^>]+>|[^)\s]+)(\))")


def local_image_data_uri(source: str, notebook_dir: Path) -> str:
    """Inline a local image so the browser PDF renderer doesn't depend on file URLs."""
    source = html.unescape(source).strip()
    if not source:
        return source
    parsed = urlsplit(source)
    is_windows_path = bool(re.match(r"^[A-Za-z]:[\\/]", source))

    if source.startswith("//") or (
        parsed.scheme and parsed.scheme.lower() != "file" and not is_windows_path
    ):
        return source

    if parsed.scheme.lower() == "file":
        image_path = Path(unquote(parsed.path))
        if sys.platform == "win32" and re.match(r"^/[A-Za-z]:/", str(image_path)):
            image_path = Path(str(image_path)[1:])
    else:
        path_text = source if is_windows_path else unquote(parsed.path)
        image_path = Path(path_text)
        if not image_path.is_absolute():
            image_path = notebook_dir / image_path

    if not image_path.is_file():
        raise FileNotFoundError(f"Local notebook image not found: {image_path}")

    mime_type = mimetypes.guess_type(image_path.name)[0]
    if not mime_type or not mime_type.startswith("image/"):
        raise ValueError(f"Unsupported image type for notebook asset: {image_path}")

    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def inline_local_images(notebook, notebook_path: Path) -> None:
    """Make Markdown image assets self-contained in the in-memory notebook."""
    notebook_dir = notebook_path.resolve().parent

    def replace_html_image(match: re.Match[str]) -> str:
        source = match.group(3)
        embedded = local_image_data_uri(source, notebook_dir)
        return f"{match.group(1)}{match.group(2)}{embedded}{match.group(4)}"

    def replace_markdown_image(match: re.Match[str]) -> str:
        original = match.group(2)
        wrapped = original.startswith("<") and original.endswith(">")
        source = original[1:-1] if wrapped else original
        embedded = local_image_data_uri(source, notebook_dir)
        replacement = f"<{embedded}>" if wrapped else embedded
        return f"{match.group(1)}{replacement}{match.group(3)}"

    for cell in notebook.cells:
        if cell.cell_type != "markdown":
            continue

        fence_marker = None
        updated_lines = []
        for line in cell.source.splitlines(keepends=True):
            fence = re.match(r"^\s*(`{3,}|~{3,})", line)
            if fence_marker:
                updated_lines.append(line)
                marker = fence.group(1) if fence else ""
                if marker and marker[0] == fence_marker[0] and len(marker) >= len(fence_marker):
                    fence_marker = None
                continue
            if fence:
                fence_marker = fence.group(1)
                updated_lines.append(line)
                continue

            line = HTML_IMAGE_SOURCE.sub(replace_html_image, line)
            line = MARKDOWN_IMAGE_SOURCE.sub(replace_markdown_image, line)
            updated_lines.append(line)

        cell.source = "".join(updated_lines)
