"""Tests for app.data_extractor."""
import unittest

from app.data_extractor import DataExtractor


HTML = """
<html><body>
<h1 class="title">Hello</h1>
<span itemprop="ratingValue">4.5</span>
</body></html>
"""


class TestDataExtractor(unittest.TestCase):
    def test_css_and_xpath(self):
        rules = [
            {"field": "title", "selector": "h1.title", "xpath": "", "heuristic": False, "required": True},
            {"field": "rating", "selector": "", "xpath": "//span[@itemprop='ratingValue']", "heuristic": False, "required": False},
        ]
        ex = DataExtractor(rules)
        out = ex.extract(HTML, "https://example.com/x")
        self.assertEqual(out["_url"], "https://example.com/x")
        self.assertEqual(out["title"], "Hello")
        self.assertEqual(out["rating"], "4.5")


if __name__ == "__main__":
    unittest.main()
