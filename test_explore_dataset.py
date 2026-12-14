"""Small generated PDFs test failure handling without redistributing textbooks."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pymupdf

from explore_dataset import explore


class DatasetChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / "manifest.json"
        self.pages = self.root / "pages.jsonl"
        self.documents = []
        self.rows = []
        for class_id, count in [(11, 2), (12, 1)]:
            doc_id = f"toy{class_id}"
            relative = f"NCERT_RAG_DATA/Class_{class_id}/Biology/example.pdf"
            path = self.root / relative
            self.write_pdf(path, count)
            self.documents.append({
                "document_id": doc_id, "class": class_id, "chapter_number": 1,
                "relative_path": relative, "physical_page_count": count,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            })
            for position in range(1, count + 1):
                self.rows.append({
                    "page_id": f"test-v1-C{class_id}-BIO-CH01-{doc_id}-P{position:04d}",
                    "document_id": doc_id, "physical_page_number": position,
                })
        self.manifest.write_text(json.dumps({"corpus_version": "test-v1", "documents": self.documents}), encoding="utf-8")
        self.write_registry()

    @staticmethod
    def write_pdf(path, count):
        path.parent.mkdir(parents=True, exist_ok=True)
        with pymupdf.open() as pdf:
            for _ in range(count):
                pdf.new_page()
            pdf.save(path)

    def write_registry(self):
        self.pages.write_text("".join(json.dumps(row) + "\n" for row in self.rows), encoding="utf-8")

    def inspect(self, parent=None):
        return explore(self.manifest, self.pages, parent or self.root)

    def test_complete_dataset_counts_actual_pdf_pages(self):
        result = self.inspect()
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["classes"], {"11": {"pdfs": 1, "pages": 2}, "12": {"pdfs": 1, "pages": 1}})
        self.assertEqual((result["total_pdfs"], result["total_pages"], result["unique_page_ids"]), (2, 3, 3))

    def test_empty_folder_reports_each_missing_file_without_changing_metadata(self):
        before = (self.manifest.read_bytes(), self.pages.read_bytes())
        empty = self.root / "empty"
        empty.mkdir()
        result = self.inspect(empty)
        self.assertEqual((result["total_pdfs"], result["total_pages"]), (0, 0))
        self.assertEqual(result["errors"], [f"Missing PDF: {doc['relative_path']}" for doc in self.documents])
        self.assertEqual((self.manifest.read_bytes(), self.pages.read_bytes()), before)

    def test_duplicate_ids_are_detected_even_at_different_positions(self):
        self.rows[2]["page_id"] = self.rows[0]["page_id"]
        self.write_registry()
        result = self.inspect()
        self.assertEqual(result["duplicate_page_ids"], [self.rows[0]["page_id"]])
        self.assertEqual(result["missing_positions"], [])

    def test_duplicate_position_cannot_hide_a_missing_position(self):
        self.rows[1] = dict(self.rows[0])
        self.write_registry()
        result = self.inspect()
        self.assertEqual(result["duplicate_positions"], ["toy11:1"])
        self.assertEqual(result["missing_positions"], ["toy11:2"])

    def test_changed_pdf_reports_actual_page_count_and_checksum_mismatch(self):
        self.write_pdf(self.root / self.documents[0]["relative_path"], 1)
        result = self.inspect()
        self.assertEqual(result["total_pages"], 2)
        self.assertTrue(any(error.startswith("Page-count mismatch:") for error in result["errors"]))
        self.assertTrue(any(error.startswith("SHA-256 mismatch:") for error in result["errors"]))

    def test_invalid_positions_are_not_treated_as_real_pages(self):
        for position in [0, -1, 3, True]:
            with self.subTest(position=position):
                self.rows[1]["physical_page_number"] = position
                self.write_registry()
                result = self.inspect()
                self.assertTrue(any(error.startswith("Invalid page position") for error in result["errors"]))
                self.assertIn("toy11:2", result["missing_positions"])

    def test_unlisted_pdf_is_reported(self):
        self.write_pdf(self.root / "NCERT_RAG_DATA/extra.pdf", 1)
        self.assertIn("Unexpected PDF: NCERT_RAG_DATA/extra.pdf", self.inspect()["errors"])

    def test_cli_empty_folder_exits_nonzero_and_names_the_missing_pdf(self):
        empty = self.root / "empty"
        empty.mkdir()
        run = subprocess.run([
            sys.executable, str(Path(__file__).with_name("explore_dataset.py")),
            "--manifest", str(self.manifest), "--pages", str(self.pages),
            "--dataset-parent", str(empty),
        ], capture_output=True, text=True, check=False)
        self.assertEqual(run.returncode, 1)
        self.assertIn("Missing PDF: NCERT_RAG_DATA/Class_11/Biology/example.pdf", run.stdout)


if __name__ == "__main__":
    unittest.main()
