import sys
import unittest
from pathlib import Path
from pdf_fixture import sample_pdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from processing import extract_document, summarize

class PDFTests(unittest.TestCase):
    def test_selectable_text(self):
        text = extract_document(sample_pdf(), ".pdf")
        self.assertIn("Cloud document processing", text)
        self.assertEqual(summarize(text)["words"], 3)

    def test_invalid_pdf(self):
        with self.assertRaises(ValueError):
            extract_document(b"Invalid PDF", ".pdf")
