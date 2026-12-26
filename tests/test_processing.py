import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from processing import summarize

class ProcessingTests(unittest.TestCase):
    def test_analysis(self):
        result = summarize("Cloud cloud\nAWS")
        self.assertEqual(result["words"], 3)
        self.assertEqual(result["lines"], 2)
        self.assertEqual(result["keywords"][0], {"word": "cloud", "count": 2})
    def test_blank(self):
        self.assertEqual(summarize("")["words"], 0)
    def test_preview_limit(self):
        self.assertEqual(len(summarize("x" * 13000)["preview"]), 12000)
