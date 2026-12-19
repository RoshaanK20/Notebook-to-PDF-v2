# Notebook to PDF

Convert Jupyter notebooks and their saved outputs into clean PDFs without copying code or screenshots by hand.

The converter preserves saved notebook outputs, embeds local images used in Markdown, and writes PDFs to a `PDFs` folder beside the notebooks. It does not execute your lab notebooks.

Deployed On StreamLit: https://notebook-to-pdf-v2.streamlit.app

## Version history

This is **V2**, building on the original [V1 command-line project](https://github.com/furqanhussayn/notebook_to_pdf).

- **V1:** Created by [@furqanhussayn](https://github.com/furqanhussayn). Converts notebooks from the command line, with batch selection, recursive folder search, watch mode, smart overwriting, and support for saved outputs and local Markdown images.
- **V2:** Enhanced by [@RoshaanK20](https://github.com/RoshaanK20) to make the project more user-friendly. It keeps the V1 converter and adds a Streamlit web app: upload one or more notebooks or provide a public direct notebook link or shared Colab link, then download PDFs individually or together as a ZIP.

## Requirements

- Python 3.9 or newer
- Chromium for Playwright

Install the package and browser support:

```powershell
python -m pip install -e ".[dev]"
python -m playwright install chromium
```

Or install dependencies from `requirements.txt`:

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
```

## Usage

### Web app

Install the optional web dependencies and start the Streamlit app:

```powershell
python -m pip install -e ".[web]"
python -m playwright install chromium
python -m streamlit run app.py
```

The app accepts one or more uploaded `.ipynb` files, a public direct notebook
link, or a shared Colab link. Uploaded notebooks can be converted together and
downloaded individually or as one ZIP. Kaggle notebook pages and private links
require access credentials, so download those notebooks as `.ipynb` files first
and upload them. The app does not run notebook code; it only renders saved cell
content and outputs.

Convert every notebook in the current folder:

```powershell
python -m notebook_to_pdf
```

Convert only selected notebooks by lab number or filename. Separate selections with commas:

```powershell
python -m notebook_to_pdf 12,13
python -m notebook_to_pdf Lab_12.ipynb,Lab_13.ipynb
```

Convert notebooks from another folder:

```powershell
python -m notebook_to_pdf "C:\path\to\labs"
python -m notebook_to_pdf "C:\path\to\labs" 12,13
```

Search subfolders too:

```powershell
python -m notebook_to_pdf "C:\path\to\labs" --recursive
```

Watch a folder and automatically convert new or changed notebooks:

```powershell
python -m notebook_to_pdf "C:\path\to\labs" --watch
```

Press `Ctrl+C` to stop watch mode.

The legacy script entry point still works after install:

```powershell
python notebook_to_pdf.py
```

### Smart overwrite

By default, the converter skips PDFs that are already up to date and only reconverts notebooks that changed. It stores a small sidecar hash next to each PDF (for example `Lab_12.pdf.sha256`) so later runs can compare notebook contents.

```powershell
python -m notebook_to_pdf                 # smart overwrite (default)
python -m notebook_to_pdf --force         # always reconvert
python -m notebook_to_pdf --ask           # prompt y/n before replacing an existing PDF
```

### Progress and status

Batch conversion shows a progress bar (`Converting: n/total`) and ends with a summary such as:

```text
Completed: 50/50
Finished: 12 converted, 35 up to date, 3 empty notebook(s) skipped.
```

Per-notebook lines still print as `[OK]`, `[SKIP]`, or `[FAIL]`.

### Error reporting

Failed conversions are grouped into clearer categories with a short hint when possible:

- Missing image
- Corrupted notebook
- Missing Chromium
- PDF rendering failed

## Package layout

```text
src/
  notebook_to_pdf/
    cli.py             # argument parsing and orchestration
    converter.py       # PDF conversion and error reporting
    notebook_utils.py  # empty-notebook checks and file hashing
    image_handler.py   # local image embedding
    file_manager.py    # notebook discovery and selection
    watcher.py         # watch-mode folder monitoring
    exceptions.py      # package exceptions
    logging_config.py  # logging setup
```

## Images and outputs

- Saved code-cell outputs are included as shown; the converter does not run notebook code.
- Local images referenced in Markdown are embedded in the PDF, so image rendering does not depend on the PDF browser finding files on disk.
- Keep local image files next to their notebook and use relative paths, for example:

  ```markdown
  <img src="results/plot.png" width="320" alt="Experiment result">
  ```

- Missing local image files are reported as conversion failures instead of silently disappearing.
- Truly empty notebooks are skipped.

## Demo and tests

`test.ipynb` is a small, runnable example with a saved plot and a local Markdown image. Run it in Jupyter, then convert it with:

```powershell
python -m notebook_to_pdf test.ipynb
```

Run the unit tests with:

```powershell
python -m pytest -v
```

## Credits

- Original V1 project: [@furqanhussayn](https://github.com/furqanhussayn)
- V2 enhancements and user-friendly web app: [@RoshaanK20](https://github.com/RoshaanK20)

## License

This project is released under the MIT License. See [LICENSE](LICENSE).
