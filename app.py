"""Streamlit web interface for converting Jupyter notebooks to PDF."""

from __future__ import annotations

import ipaddress
import re
import socket
import tempfile
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit
from zipfile import ZIP_DEFLATED, ZipFile

import requests
import streamlit as st

from notebook_to_pdf.converter import ConversionOutcome, convert_notebook

MAX_NOTEBOOK_BYTES = 25 * 1024 * 1024
MAX_REDIRECTS = 5
REQUEST_TIMEOUT = (5, 30)


class SourceError(ValueError):
    """Raised when a notebook link cannot safely provide an .ipynb file."""


def normalize_notebook_url(value: str) -> str:
    """Convert supported notebook page links into direct download URLs."""
    value = value.strip()
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()

    if host == "colab.research.google.com":
        match = re.search(r"/drive/(?:u/\d+/)?([A-Za-z0-9_-]+)", parts.path)
        if not match:
            raise SourceError("That Colab link does not look like a Drive notebook link.")
        query = urlencode({"export": "download", "id": match.group(1)})
        value = urlunsplit(("https", "drive.google.com", "/uc", query, ""))
    elif host in {"github.com", "www.github.com"}:
        segments = parts.path.strip("/").split("/")
        if len(segments) >= 5 and segments[2] == "blob":
            raw_path = "/".join([segments[0], segments[1], *segments[3:]])
            value = f"https://raw.githubusercontent.com/{raw_path}"
    elif host.endswith("kaggle.com"):
        raise SourceError(
            "Kaggle notebook pages require Kaggle download access. Download the notebook "
            "as an .ipynb file from Kaggle, then upload it here."
        )

    return value


def _validate_public_https_url(value: str) -> None:
    """Reject unsafe URL forms and hosts resolving to non-public addresses."""
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname:
        raise SourceError("Use a public HTTPS link to a notebook file.")
    if parts.username or parts.password:
        raise SourceError("Links containing usernames or passwords are not supported.")
    if parts.port not in (None, 443):
        raise SourceError("Notebook links must use the standard HTTPS port.")

    try:
        addresses = {
            ipaddress.ip_address(result[4][0])
            for result in socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
        }
    except (OSError, ValueError) as error:
        raise SourceError("The link host could not be reached.") from error

    if not addresses or any(not address.is_global for address in addresses):
        raise SourceError("The link must point to a public internet host.")


def download_notebook(url: str) -> tuple[str, bytes]:
    """Fetch a public notebook link with redirect, timeout, and size limits."""
    current_url = normalize_notebook_url(url)

    for _ in range(MAX_REDIRECTS + 1):
        _validate_public_https_url(current_url)
        try:
            response = requests.get(
                current_url,
                stream=True,
                allow_redirects=False,
                timeout=REQUEST_TIMEOUT,
                headers={"User-Agent": "notebook-to-pdf/1.0"},
            )
        except requests.RequestException as error:
            raise SourceError(f"Could not download the notebook: {error}") from error

        with response:
            if response.is_redirect:
                location = response.headers.get("Location")
                if not location:
                    raise SourceError("The notebook host returned an invalid redirect.")
                current_url = urljoin(current_url, location)
                continue

            if response.status_code != 200:
                raise SourceError(
                    f"The link returned HTTP {response.status_code}. "
                    "Make sure the notebook is public and the URL is correct."
                )

            length = response.headers.get("Content-Length")
            if length:
                try:
                    content_length = int(length)
                except ValueError:
                    # Ignore malformed length headers; the streamed byte limit
                    # below still protects the app from oversized responses.
                    content_length = None
                if content_length is not None and content_length > MAX_NOTEBOOK_BYTES:
                    raise SourceError("Notebook files must be 25 MB or smaller.")

            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_NOTEBOOK_BYTES:
                    raise SourceError("Notebook files must be 25 MB or smaller.")
                chunks.append(chunk)

            filename = Path(urlsplit(current_url).path).name or "notebook.ipynb"
            if not filename.lower().endswith(".ipynb"):
                filename = "notebook.ipynb"
            return filename, b"".join(chunks)

    raise SourceError("The notebook link redirected too many times.")


def convert_bytes(filename: str, notebook_bytes: bytes) -> tuple[bytes | None, str | None]:
    """Convert notebook bytes in an isolated temporary directory."""
    if not filename.lower().endswith(".ipynb"):
        return None, "Please choose a Jupyter .ipynb file."
    if not notebook_bytes:
        return None, "The notebook file is empty."
    if len(notebook_bytes) > MAX_NOTEBOOK_BYTES:
        return None, "Notebook files must be 25 MB or smaller."

    safe_name = Path(filename).name
    with tempfile.TemporaryDirectory(prefix="notebook-to-pdf-") as temporary_dir:
        root = Path(temporary_dir)
        notebook_path = root / safe_name
        output_dir = root / "pdf"
        notebook_path.write_bytes(notebook_bytes)
        messages: list[str] = []
        outcome = convert_notebook(
            notebook_path,
            output_dir,
            status=messages.append,
            overwrite="force",
        )
        if outcome is not ConversionOutcome.CONVERTED:
            return None, "\n".join(messages) or "The notebook could not be converted."
        return (output_dir / f"{notebook_path.stem}.pdf").read_bytes(), None


def unique_pdf_name(filename: str, used_names: set[str]) -> str:
    """Create a safe, unique PDF filename for a batch result."""
    stem = Path(filename).stem or "notebook"
    candidate = f"{stem}.pdf"
    suffix = 2
    while candidate.casefold() in used_names:
        candidate = f"{stem} ({suffix}).pdf"
        suffix += 1
    used_names.add(candidate.casefold())
    return candidate


def main() -> None:
    st.set_page_config(page_title="Notebook to PDF", page_icon="📓", layout="centered")
    st.title("Notebook to PDF")
    st.write("Turn a saved Jupyter notebook into a PDF, right in your browser.")
    st.caption("Your notebook is converted on this app's server and is not executed.")

    source_type = st.radio(
        "Choose a notebook source",
        ["Upload a notebook", "Use a public link"],
        horizontal=True,
    )

    with st.form("convert_notebook"):
        if source_type == "Upload a notebook":
            uploaded = st.file_uploader(
                "Choose a Jupyter notebook",
                type=["ipynb"],
                accept_multiple_files=True,
                help="Select one or more notebooks. Maximum size: 25 MB per file.",
            )
            url = ""
        else:
            uploaded = None
            url = st.text_input(
                "Public notebook link",
                placeholder="https://colab.research.google.com/drive/...",
                help=(
                    "Supports public Colab share links and direct .ipynb URLs. "
                    "For Kaggle, download the .ipynb and upload it instead."
                ),
            )
        submitted = st.form_submit_button("Convert to PDF", type="primary")

    if submitted:
        st.session_state.pop("converted_pdfs", None)
        st.session_state.pop("conversion_errors", None)
        if source_type == "Upload a notebook" and not uploaded:
            st.error("Upload a notebook or enter a public link first.")
        elif source_type == "Use a public link" and not url.strip():
            st.error("Enter a public notebook link first.")
        else:
            results: list[tuple[str, bytes]] = []
            errors: list[tuple[str, str]] = []
            used_names: set[str] = set()
            try:
                with st.spinner("Preparing notebooks and creating PDFs…"):
                    sources = (
                        [(file.name, file.getvalue()) for file in uploaded]
                        if source_type == "Upload a notebook"
                        else [download_notebook(url)]
                    )
                    for filename, notebook_bytes in sources:
                        pdf_bytes, error = convert_bytes(filename, notebook_bytes)
                        if error:
                            errors.append((filename, error))
                        elif pdf_bytes is not None:
                            results.append((unique_pdf_name(filename, used_names), pdf_bytes))
            except SourceError as error:
                errors.append((url, str(error)))

            st.session_state["converted_pdfs"] = results
            st.session_state["conversion_errors"] = errors

    results = st.session_state.get("converted_pdfs", [])
    errors = st.session_state.get("conversion_errors", [])
    if results:
        st.success(f"Created {len(results)} PDF(s).")
        if len(results) > 1:
            archive = BytesIO()
            with ZipFile(archive, "w", compression=ZIP_DEFLATED) as zip_file:
                for pdf_name, pdf_bytes in results:
                    zip_file.writestr(pdf_name, pdf_bytes)
            st.download_button(
                "Download all PDFs (ZIP)",
                data=archive.getvalue(),
                file_name="notebooks-to-pdf.zip",
                mime="application/zip",
                type="primary",
            )
        for index, (pdf_name, pdf_bytes) in enumerate(results):
            st.download_button(
                f"Download {pdf_name}",
                data=pdf_bytes,
                file_name=pdf_name,
                mime="application/pdf",
                key=f"download_pdf_{index}_{pdf_name}",
            )
    for filename, error in errors:
        st.error(f"{filename}: {error}")

    st.divider()
    st.caption(
        "Public direct notebook links and shared Colab notebooks are supported. "
        "Private notebooks and Kaggle page links need to be downloaded first, then uploaded."
    )


if __name__ == "__main__":
    main()
