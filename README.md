# NCERT Biology dataset explorer

A small Python script for [RAGUnderPressure Task 02, issue #40](https://github.com/opencodeiiita/RAGUnderPressure/issues/40). It opens the local PDFs, counts their physical pages, and audits the published page registry. It performs no text extraction, retrieval, or model inference.

## Setup

Use **Python 3.12.10**. Create a virtual environment, activate it, and install the pinned PDF reader:

```sh
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```sh
source .venv/bin/activate
```

Then:

```sh
python --version
python -m pip install -r requirements.txt
python -m pip check
```

If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` instead of `python`.

## Inputs

Download the original `NCERT_RAG_DATA` folder from the [project's public Drive folder](https://drive.google.com/drive/folders/1sBtIGsp5S-QEmpFrGldIeYEYgLQHDP06). Keep its filenames, PDF bytes, and original `manifest.json` unchanged.

Separately obtain the project's [public chapter manifest](https://github.com/opencodeiiita/RAGUnderPressure/blob/04272704be66bdc4f552353dfa51dbd430127144/data/manifest.json) and [page registry](https://github.com/opencodeiiita/RAGUnderPressure/blob/04272704be66bdc4f552353dfa51dbd430127144/data/pages.jsonl). These links pin the metadata revision used for the report. Save those two files in `metadata/` beside the dataset folder, as below. The public chapter manifest and the Drive inventory have different purposes.

Example layout, with this repository and the local inputs as siblings:

```text
workspace/
  rag-ncert-dataset-explorer/
    explore_dataset.py
    requirements.txt
  rag-task02-data/
    metadata/
      manifest.json
      pages.jsonl
    NCERT_RAG_DATA/
      manifest.json
      Class_11/Biology/...
      Class_12/Biology/...
```

## Run

From this implementation repository:

```sh
python explore_dataset.py --manifest ../rag-task02-data/metadata/manifest.json --pages ../rag-task02-data/metadata/pages.jsonl --dataset-parent ../rag-task02-data --json-output generated/audit.json
```

All three input locations are command-line arguments, so reviewers can supply their own paths. `--dataset-parent` must contain `NCERT_RAG_DATA`; passing that inner folder would join its name twice. Physical page positions are one-based.

The script calculates totals from opened files, compares page counts and SHA-256 checksums with the manifest, and reports missing/unlisted PDFs. It checks registry positions for gaps and duplicates, checks Page ID uniqueness, and verifies that each published ID agrees with its document metadata. It leaves all inputs unchanged. JSON output is optional and contains counts and diagnostics, not textbook text.

Exit status:

- `0`: all checked inputs agree.
- `1`: the audit found a missing file, mismatch, or registry problem.
- `2`: an input could not be read or parsed.

The published task expects 19 Class 11 PDFs / 252 pages and 13 Class 12 PDFs / 228 pages, with 480 unique Page IDs. Those numbers are comparison targets, not hardcoded script results.

## Required empty-folder check

Create an empty `empty-input` directory, then keep both metadata arguments the same:

```sh
python explore_dataset.py --manifest ../rag-task02-data/metadata/manifest.json --pages ../rag-task02-data/metadata/pages.jsonl --dataset-parent empty-input --json-output generated/empty-audit.json
```

Expect a nonzero exit and named missing-PDF errors. Restore neither metadata nor PDFs: this command does not modify them.

## Tests

```sh
python -m unittest -v
```

The tests create tiny synthetic PDFs in temporary directories. They cover valid counts, an empty dataset, duplicate IDs, duplicate/missing positions, changed PDF contents and page counts, invalid positions, an unlisted PDF, and the command-line failure exit status. They require no textbook downloads.

## AI assistance disclosure

An AI assistant wrote the script, tests, setup documentation, and submission report, and ran the local checks and PDF inspections. Contributor identity details were supplied by Pranay207. The report distinguishes measured results from the task's expected totals.

## License

The code in this repository is available under the MIT license. Dataset files are obtained separately from the project's published sources.
