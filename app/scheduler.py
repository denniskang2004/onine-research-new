"""
scheduler.py
AsyncIO-based worker pool. Respects max_workers via asyncio.Semaphore.
Coordinates BrowserEngine, SiteExplorer, DataExtractor, StorageWriter per site.
"""
import asyncio
import logging
import random

from app.browser_engine import BrowserEngine
from app.data_extractor import DataExtractor
from app.job_summary import JobSummary
from app.site_explorer import SiteExplorer
from app.storage_writer import StorageWriter

logger = logging.getLogger(__name__)


class Scheduler:
    def __init__(self, config: dict, app_logger, summary: JobSummary, dry_run: bool = False):
        self.config = config
        self.logger = app_logger
        self.summary = summary
        self.dry_run = dry_run
        self.semaphore = asyncio.Semaphore(config["concurrency"]["max_workers"])
        self._seen_lock = asyncio.Lock()

    async def _process_url(
        self,
        url: str,
        site_cfg: dict,
        engine: BrowserEngine,
        extractor: DataExtractor,
        writer: StorageWriter,
        seen_urls: set,
    ):
        async with self.semaphore:
            try:
                async with self._seen_lock:
                    if self.config["output"]["deduplicate"] and url in seen_urls:
                        logger.debug("Skipping duplicate URL: %s", url)
                        return
                    seen_urls.add(url)

                html = await engine.fetch(url, site_name=site_cfg["name"])
                if html is None:
                    self.summary.record_failure(url)
                    return

                if self.dry_run:
                    self.summary.record_success(url)
                    delay_range = self.config["timing"]["delay_between_requests_s"]
                    await asyncio.sleep(random.uniform(delay_range[0], delay_range[1]))
                    return

                record = extractor.extract(html, url)
                await writer.write(record)
                self.summary.record_success(url)

                delay_range = self.config["timing"]["delay_between_requests_s"]
                await asyncio.sleep(random.uniform(delay_range[0], delay_range[1]))
            except Exception as exc:
                logger.exception("Failed processing URL %s: %s", url, exc)
                self.summary.record_failure(url)

    async def _run_site(self, site_cfg: dict, engine: BrowserEngine):
        site_name = site_cfg["name"]
        logger.info("Starting site: %s", site_name)

        explorer = SiteExplorer(site_cfg, engine, self.config)
        urls = await explorer.discover_urls()

        if not urls:
            logger.warning("[%s] No URLs discovered. Skipping.", site_name)
            return

        if self.dry_run:
            logger.info(
                "[%s] Dry-run: %d URLs discovered (no extract/save; discovery fetches only).",
                site_name,
                len(urls),
            )
            for url in urls:
                self.summary.record_success(url)
            logger.info("[%s] Dry-run done.", site_name)
            return

        extractor = DataExtractor(site_cfg.get("extraction_rules", []))
        writer = StorageWriter(self.config, site_name)
        await writer.open()

        seen_urls: set = set()
        tasks = [
            self._process_url(url, site_cfg, engine, extractor, writer, seen_urls)
            for url in urls
        ]
        await asyncio.gather(*tasks)
        await writer.close()
        logger.info("[%s] Done. Processed %d URLs.", site_name, len(urls))

    async def run(self):
        engine = BrowserEngine(self.config)
        await engine.start()
        try:
            for site_cfg in self.config["sites"]:
                await self._run_site(site_cfg, engine)
        finally:
            await engine.stop()
