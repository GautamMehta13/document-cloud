import sys
import unittest
from pathlib import Path
from pdf_fixture import sample_pdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from screening import screen_upload, UnsafeDocument

class ScreeningTests(unittest.TestCase):
    def test_valid_pdf(self):
        screen_upload(sample_pdf(), ".pdf")

    def test_binary_text(self):
        with self.assertRaises(UnsafeDocument):
            screen_upload(b"abc\x00", ".txt")

    def test_signature(self):
        with self.assertRaises(UnsafeDocument):
            screen_upload(b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE", ".txt")

    def test_disguised_pdf(self):
        with self.assertRaises(UnsafeDocument):
            screen_upload(b"this is not a PDF", ".pdf")
