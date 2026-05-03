"""
browser_engine.py
Playwright wrapper with:
  - stealth patches (playwright-stealth)
  - randomised user-agent + viewport
  - human-like mouse simulation
  - exponential back-off retry on blocks
  - screenshot on error
"""
import asyncio
import logging
import os
import random
import time
from typing import Optional

from playwright.async_api import BrowserContext, Page, Response, async_playwright

try:
    from playwright_stealth import stealth_async

    STEALTH_AVAILABLE = True
except ImportError:
    STEALTH_AVAILABLE = False


logger = logging.getLogger(__name__)


class BrowserEngine:
    def __init__(self, config: dict):
        self.config = config
        self.bcfg = config["browser"]
        self.tcfg = config["timing"]
        self.bdcfg = config["block_detection"]
        self.pcfg = config["proxy"]
        self._playwright = None
        self._browser = None

    async def start(self):
        self._playwright = await async_playwright().start()
        launch_args = {
            "headless": self.bcfg["headless"],
            "args": ["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        }
        if self.pcfg["enabled"]:
            proxy_cfg = {"server": self.pcfg["server"]}
            if self.pcfg.get("username"):
                proxy_cfg["username"] = self.pcfg["username"]
                proxy_cfg["password"] = self.pcfg["password"]
            launch_args["proxy"] = proxy_cfg

        browser_type = self.bcfg["browser_type"]
        launcher = getattr(self._playwright, browser_type)
        self._browser = await launcher.launch(**launch_args)
        logger.info("Browser launched: %s (headless=%s)", browser_type, self.bcfg["headless"])

    async def stop(self):
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        logger.info("Browser stopped.")

    async def new_context(self) -> BrowserContext:
        ua = random.choice(self.bcfg["user_agents"])
        ctx_args = {
            "user_agent": ua,
            "viewport": {
                "width": self.bcfg["viewport_width"],
                "height": self.bcfg["viewport_height"],
            },
            "locale": self.bcfg["locale"],
            "timezone_id": self.bcfg["timezone"],
            "java_script_enabled": True,
        }
        context = await self._browser.new_context(**ctx_args)
        return context

    async def _simulate_human(self, page: Page):
        """Random mouse movements to mimic human browsing."""
        if not self.tcfg.get("simulate_mouse_movement"):
            return
        try:
            for _ in range(random.randint(2, 5)):
                x = random.randint(100, self.bcfg["viewport_width"] - 100)
                y = random.randint(100, self.bcfg["viewport_height"] - 100)
                await page.mouse.move(x, y)
                await asyncio.sleep(random.uniform(0.1, 0.4))
            scroll_y = random.randint(100, 600)
            await page.evaluate(f"window.scrollBy(0, {scroll_y})")
            await asyncio.sleep(random.uniform(0.3, 0.8))
        except Exception:
            pass  # Non-critical

    def _is_blocked(self, response: Optional[Response], html: str) -> bool:
        if response and response.status in self.bdcfg["blocked_status_codes"]:
            return True
        for pattern in self.bdcfg["blocked_page_patterns"]:
            if pattern.lower() in html.lower():
                return True
        return False

    async def fetch(self, url: str, site_name: str = "") -> Optional[str]:
        """
        Fetch a URL and return the page HTML.
        Retries with exponential back-off on block detection.
        Returns None after max_retries exhausted.
        """
        backoff = self.tcfg["backoff_initial_s"]
        max_retries = self.tcfg["max_retries"]
        timeout = self.tcfg["page_load_timeout_ms"]

        for attempt in range(1, max_retries + 1):
            context = await self.new_context()
            page = await context.new_page()
            if STEALTH_AVAILABLE and self.bcfg.get("stealth_mode"):
                await stealth_async(page)

            try:
                response = await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=timeout,
                )
                await self._simulate_human(page)
                html = await page.content()

                if self._is_blocked(response, html):
                    logger.warning(
                        "[%s] Blocked on attempt %d/%d for %s — waiting %.0fs",
                        site_name,
                        attempt,
                        max_retries,
                        url,
                        backoff,
                    )
                    if self.bcfg.get("screenshot_on_error"):
                        await self._save_screenshot(page, url)
                    await asyncio.sleep(backoff)
                    backoff = min(
                        backoff * self.tcfg["backoff_multiplier"],
                        self.tcfg["backoff_max_s"],
                    )
                    continue

                logger.debug(
                    "[%s] Fetched: %s (status=%s)",
                    site_name,
                    url,
                    response.status if response else "?",
                )
                return html

            except Exception as exc:
                logger.warning(
                    "[%s] Error on attempt %d/%d for %s: %s",
                    site_name,
                    attempt,
                    max_retries,
                    url,
                    exc,
                )
                if self.bcfg.get("screenshot_on_error"):
                    try:
                        await self._save_screenshot(page, url)
                    except Exception:
                        pass
                await asyncio.sleep(backoff)
                backoff = min(
                    backoff * self.tcfg["backoff_multiplier"],
                    self.tcfg["backoff_max_s"],
                )
            finally:
                await page.close()
                await context.close()

            delay_range = self.tcfg["delay_between_requests_s"]
            await asyncio.sleep(random.uniform(delay_range[0], delay_range[1]))

        logger.error("[%s] Giving up on %s after %d attempts.", site_name, url, max_retries)
        return None

    async def _save_screenshot(self, page: Page, url: str):
        from slugify import slugify

        slug = slugify(url)[:80]
        ts = int(time.time())
        path = os.path.join("./output/screenshots", f"{ts}_{slug}.png")
        await page.screenshot(path=path, full_page=False)
        logger.info("Screenshot saved: %s", path)
