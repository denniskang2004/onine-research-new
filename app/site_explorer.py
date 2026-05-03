"""
site_explorer.py
BFS crawler that discovers all pages within a site up to max_depth and max_pages.
Also attempts sitemap.xml discovery to seed the URL queue.
"""
import asyncio
import logging
import random
import re
from collections import deque
from typing import List
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class SiteExplorer:
    def __init__(self, site_cfg: dict, browser_engine, config: dict):
        self.site_cfg = site_cfg
        self.engine = browser_engine
        self.config = config

    def _same_domain(self, base_url: str, url: str) -> bool:
        return urlparse(url).netloc == urlparse(base_url).netloc

    def _allowed(self, url: str) -> bool:
        allowed = self.site_cfg.get("allowed_url_patterns", [])
        blocked = self.site_cfg.get("blocked_url_patterns", [])
        for p in blocked:
            if re.search(p, url):
                return False
        if allowed:
            return any(re.search(p, url) for p in allowed)
        return True

    def _extract_links(self, html: str, base_url: str) -> List[str]:
        soup = BeautifulSoup(html, "lxml")
        links = []
        for tag in soup.find_all("a", href=True):
            href = urljoin(base_url, tag["href"])
            parsed = urlparse(href)
            clean = parsed._replace(fragment="", query="").geturl()
            if parsed.scheme in ("http", "https") and self._same_domain(base_url, clean):
                links.append(clean)
        return links

    async def _try_sitemap(self, start_url: str) -> List[str]:
        """Try to fetch sitemap.xml and extract URLs."""
        base = f"{urlparse(start_url).scheme}://{urlparse(start_url).netloc}"
        sitemap_url = f"{base}/sitemap.xml"
        html = await self.engine.fetch(sitemap_url, site_name=self.site_cfg["name"])
        if not html:
            return []
        soup = BeautifulSoup(html, "lxml-xml")
        urls = [loc.text.strip() for loc in soup.find_all("loc")]
        logger.info("[%s] Sitemap found: %d URLs", self.site_cfg["name"], len(urls))
        return urls

    async def discover_urls(self) -> List[str]:
        """
        Returns an ordered list of URLs to scrape for this site.
        Uses BFS from start_url, respecting max_depth and max_pages.
        """
        start_url = self.site_cfg["start_url"]
        max_depth = self.site_cfg.get("max_depth", 1)
        max_pages = self.site_cfg.get("max_pages", 50)
        auto_discover = self.site_cfg.get("auto_discover", True)

        if not auto_discover:
            logger.info("[%s] auto_discover=false — using start_url only.", self.site_cfg["name"])
            return [start_url]

        visited = set()
        queue = deque([(start_url, 0)])
        result = []

        sitemap_urls = await self._try_sitemap(start_url)
        for su in sitemap_urls:
            if self._allowed(su) and su not in visited:
                if len(result) < max_pages:
                    result.append(su)
                    visited.add(su)

        while queue and len(result) < max_pages:
            url, depth = queue.popleft()
            if url in visited:
                continue
            visited.add(url)

            if not self._allowed(url):
                continue

            html = await self.engine.fetch(url, site_name=self.site_cfg["name"])
            if not html:
                continue

            if url not in result:
                result.append(url)

            if depth < max_depth:
                links = self._extract_links(html, url)
                for link in links:
                    if link not in visited and len(result) < max_pages:
                        queue.append((link, depth + 1))

            delay_range = self.config["timing"]["delay_between_requests_s"]
            await asyncio.sleep(random.uniform(delay_range[0], delay_range[1]))

        logger.info("[%s] Discovered %d URLs.", self.site_cfg["name"], len(result))
        return result
