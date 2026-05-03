"""
data_extractor.py
Extracts structured data from HTML using CSS selectors, XPath, or heuristics.
Each extraction rule maps a field name to a selector strategy.
"""
import logging
import re
from typing import Any, Dict, Optional

from bs4 import BeautifulSoup
from lxml import etree

logger = logging.getLogger(__name__)


class DataExtractor:
    def __init__(self, extraction_rules: list):
        self.rules = extraction_rules

    def _css_extract(self, soup: BeautifulSoup, selector: str) -> Optional[str]:
        try:
            el = soup.select_one(selector)
            return el.get_text(strip=True) if el else None
        except Exception as e:
            logger.debug("CSS selector error (%s): %s", selector, e)
            return None

    def _xpath_extract(self, tree, xpath: str) -> Optional[str]:
        try:
            results = tree.xpath(xpath)
            if results:
                val = results[0]
                if hasattr(val, "text_content"):
                    return val.text_content().strip()
                if hasattr(val, "itertext"):
                    return "".join(val.itertext()).strip()
                if isinstance(val, str):
                    return val.strip()
                return str(val).strip()
        except Exception as e:
            logger.debug("XPath error (%s): %s", xpath, e)
        return None

    def _heuristic_extract(self, soup: BeautifulSoup, field: str) -> Optional[str]:
        """
        Very basic heuristic: looks for elements whose class/id/itemprop contains
        the field name. Suitable fallback for common structured data patterns.
        """
        field_lower = field.lower()
        candidates = []

        el = soup.find(attrs={"itemprop": re.compile(field_lower, re.I)})
        if el:
            candidates.append(el.get_text(strip=True))

        for tag in soup.find_all(True):
            cls = " ".join(tag.get("class", []))
            tid = tag.get("id", "")
            if re.search(field_lower, cls, re.I) or re.search(field_lower, tid, re.I):
                text = tag.get_text(strip=True)
                if 1 < len(text) < 500:
                    candidates.append(text)

        candidates = [c for c in candidates if c]
        if candidates:
            return min(candidates, key=len)
        return None

    def extract(self, html: str, url: str) -> Dict[str, Any]:
        """
        Apply all extraction rules to the given HTML.
        Returns dict: {field: value_or_None, "_url": url}
        """
        soup = BeautifulSoup(html, "lxml")
        try:
            tree = etree.fromstring(html.encode(), parser=etree.HTMLParser())
        except Exception:
            tree = None

        result: Dict[str, Any] = {"_url": url}

        for rule in self.rules:
            field = rule["field"]
            value = None

            if rule.get("selector"):
                value = self._css_extract(soup, rule["selector"])

            if value is None and rule.get("xpath") and tree is not None:
                value = self._xpath_extract(tree, rule["xpath"])

            if value is None and rule.get("heuristic"):
                value = self._heuristic_extract(soup, field)

            if value is None and rule.get("required"):
                logger.warning("Required field '%s' not found on %s", field, url)

            result[field] = value

        return result
