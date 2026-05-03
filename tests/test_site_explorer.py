"""Tests for app.site_explorer (no live browser)."""
import unittest

from app.site_explorer import SiteExplorer


class _FakeEngine:
    pass


class TestSiteExplorer(unittest.TestCase):
    def test_allowed_blocked(self):
        site_cfg = {
            "name": "t",
            "start_url": "https://example.com",
            "allowed_url_patterns": [r".*/products/.*"],
            "blocked_url_patterns": [r".*/login.*"],
        }
        cfg = {"timing": {"delay_between_requests_s": [0, 0]}}
        ex = SiteExplorer(site_cfg, _FakeEngine(), cfg)
        self.assertTrue(ex._allowed("https://example.com/products/1"))
        self.assertFalse(ex._allowed("https://example.com/login"))
        self.assertFalse(ex._allowed("https://example.com/about"))

    def test_extract_links_same_host(self):
        site_cfg = {"name": "t", "start_url": "https://example.com"}
        cfg = {"timing": {"delay_between_requests_s": [0, 0]}}
        ex = SiteExplorer(site_cfg, _FakeEngine(), cfg)
        html = '<a href="/p">x</a><a href="https://other.com/z">y</a>'
        links = ex._extract_links(html, "https://example.com/")
        self.assertIn("https://example.com/p", links)
        self.assertTrue(all("other.com" not in u for u in links))


if __name__ == "__main__":
    unittest.main()
