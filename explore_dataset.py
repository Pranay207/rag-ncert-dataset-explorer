"""Audit the published NCERT inventory against local PDFs and the page registry."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import pymupdf


def explore(manifest_path: Path, pages_path: Path, dataset_parent: Path) -> dict:
    with manifest_path.open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    documents = manifest["documents"]
    by_id = {doc["document_id"]: doc for doc in documents}
    errors = []
    if len(by_id) != len(documents):
        errors.append("Duplicate document IDs in the manifest")

    ids = Counter()
    positions = Counter()
    row_count = 0
    with pages_path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            row_count += 1
            row = json.loads(line)
            page_id = row.get("page_id")
            doc_id = row.get("document_id")
            position = row.get("physical_page_number")
            if not isinstance(page_id, str) or not page_id.strip():
                errors.append(f"Missing Page ID at registry line {line_number}")
                continue
            ids[page_id] += 1
            if doc_id not in by_id:
                errors.append(f"Unknown document at registry line {line_number}: {doc_id}")
                continue
            doc = by_id[doc_id]
            if type(position) is not int or not 1 <= position <= doc["physical_page_count"]:
                errors.append(f"Invalid page position at registry line {line_number}: {position}")
                continue
            positions[doc_id, position] += 1
            # Check the official record's fields; never replace or mint source IDs.
            expected = (
                f"{manifest['corpus_version']}-C{doc['class']}-BIO-"
                f"CH{doc['chapter_number']:02d}-{doc_id}-P{position:04d}"
            )
            if page_id != expected:
                errors.append(f"Page ID disagrees with its metadata at line {line_number}: {page_id}")

    missing_positions = []
    for doc in documents:
        for position in range(1, doc["physical_page_count"] + 1):
            if not positions[doc["document_id"], position]:
                missing_positions.append(f"{doc['document_id']}:{position}")
    duplicate_positions = [f"{doc}:{page}" for (doc, page), n in positions.items() if n > 1]
    duplicate_ids = sorted(page_id for page_id, n in ids.items() if n > 1)
    errors.extend(f"Missing page position: {value}" for value in missing_positions)
    errors.extend(f"Duplicate page position: {value}" for value in duplicate_positions)
    errors.extend(f"Duplicate Page ID: {value}" for value in duplicate_ids)

    totals = {str(doc["class"]): {"pdfs": 0, "pages": 0} for doc in documents}
    parent = dataset_parent.resolve()
    expected_paths = set()
    checked_documents = []
    for doc in documents:
        relative = doc["relative_path"]
        path = (parent / relative).resolve()
        if not path.is_relative_to(parent):
            raise ValueError(f"PDF path escapes the dataset parent: {relative}")
        expected_paths.add(path)
        if not path.is_file():
            errors.append(f"Missing PDF: {relative}")
            continue
        try:
            with path.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            with pymupdf.open(path) as pdf:
                count = len(pdf)
        except (OSError, RuntimeError, ValueError) as error:
            errors.append(f"Cannot read PDF: {relative}: {error}")
            continue
        totals[str(doc["class"])]["pdfs"] += 1
        totals[str(doc["class"])]["pages"] += count
        checked_documents.append({"document_id": doc["document_id"], "pages": count})
        if checksum != doc["sha256"]:
            errors.append(f"SHA-256 mismatch: {relative}")
        if count != doc["physical_page_count"]:
            errors.append(f"Page-count mismatch: {relative}: expected {doc['physical_page_count']}, found {count}")

    for path in sorted((parent / "NCERT_RAG_DATA").rglob("*")):
        if path.is_file() and path.suffix.lower() == ".pdf" and path.resolve() not in expected_paths:
            errors.append(f"Unexpected PDF: {path.relative_to(parent).as_posix()}")

    return {
        "corpus_version": manifest["corpus_version"],
        "classes": totals,
        "total_pdfs": sum(row["pdfs"] for row in totals.values()),
        "total_pages": sum(row["pages"] for row in totals.values()),
        "page_records": row_count,
        "unique_page_ids": len(ids),
        "missing_positions": missing_positions,
        "duplicate_positions": duplicate_positions,
        "duplicate_page_ids": duplicate_ids,
        "documents": checked_documents,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--pages", type=Path, required=True)
    parser.add_argument("--dataset-parent", type=Path, required=True,
                        help="Folder containing NCERT_RAG_DATA, not that folder itself")
    parser.add_argument("--json-output", type=Path)
    args = parser.parse_args()
    try:
        result = explore(args.manifest, args.pages, args.dataset_parent)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"ERROR: invalid input: {error}", file=sys.stderr)
        return 2
    print(f"Corpus: {result['corpus_version']}")
    for class_id, totals in sorted(result["classes"].items()):
        print(f"Class {class_id}: {totals['pdfs']} PDFs opened, {totals['pages']} physical pages")
    print(f"Total: {result['total_pdfs']} PDFs opened, {result['total_pages']} physical pages")
    print(f"Page records: {result['page_records']}; unique Page IDs: {result['unique_page_ids']}")
    print(f"Missing positions: {len(result['missing_positions'])}; "
          f"duplicate positions: {len(result['duplicate_positions'])}; "
          f"duplicate Page IDs: {len(result['duplicate_page_ids'])}")
    print(f"Problems: {len(result['errors'])}")
    for error in result["errors"]:
        print(f"ERROR: {error}")
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
