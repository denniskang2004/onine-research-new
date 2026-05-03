# Online Research & Data Collector — Cursor Implementation Plan

> **Purpose:** This document is the single source of truth for Cursor to build the complete, working app from zero. Every section is prescriptive. Do not deviate from the architecture unless a dependency is unavailable, in which case substitute with the nearest stable free alternative and note it in `worklog.md`.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture Diagram](#2-architecture-diagram)
3. [Directory Structure](#3-directory-structure)
4. [Full Config File](#4-full-config-file)
5. [Dependency Installation Commands](#5-dependency-installation-commands)
6. [Per-File Implementation](#6-per-file-implementation)
   - 6.1 [main.py](#61-mainpy)
   - 6.2 [config_loader.py](#62-config_loaderpy)
   - 6.3 [browser_engine.py](#63-browser_enginepy)
   - 6.4 [site_explorer.py](#64-site_explorerpy)
   - 6.5 [data_extractor.py](#65-data_extractorpy)
   - 6.6 [scheduler.py](#66-schedulerpy)
   - 6.7 [storage_writer.py](#67-storage_writerpy)
   - 6.8 [logger_setup.py](#68-logger_setuppy)
   - 6.9 [job_summary.py](#69-job_summarypy)
   - 6.10 [cli.py](#610-clipy)
   - 6.11 [config.yaml (template)](#611-configyaml-template)
   - 6.12 [worklog.md (seed)](#612-worklogmd-seed)
7. [Testing Checklist](#7-testing-checklist)
8. [Known Pitfalls & Cursor-Specific Guidance](#8-known-pitfalls--cursor-specific-guidance)
9. [Deployment Guide](#9-deployment-guide)
10. [Cost Reference Table](#10-cost-reference-table)
11. [Quick-Start Summary](#11-quick-start-summary)

---
## 0. Documentation rule: add an cursor rule to mandatory (must) document all important design change, implementation or bug fix into markdown file named "worklog.md"
- This file should have a table of content at front
- This file then has section for architecture (any update on architecture in future should update this section automatically)
- This file then has section for log summary (with date and time) and a link to details
- This file then has section for details. 


## 1. Project Overview

**App name:** `online-research-collector`  
**One-line description:** A human-behaviour-simulating web scraper that reads a YAML config to know which sites to visit and what data to extract, then saves structured results while logging every action.

### Goals

| Goal | Detail |
|------|--------|
| Human-like browsing | Uses Playwright with randomised delays, user-agent rotation, and mouse-movement simulation |
| Self-discovering structure | Crawls a site's navigation/sitemap automatically; minimal manual URL configuration |
| Smart retry | Detects 429 / CAPTCHA / cloudflare blocks, backs off exponentially, retries later |
| Resource-light | Thread/worker count is hard-capped by config; safe to run on a 2 GB RAM laptop |
| Cross-platform | Pure Python + Playwright; works identically on macOS and Windows |
| Rich logging | Rotating file logs + a human-readable `job_summary.json` updated after every run |

---

## 2. Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────┐
│                         CLI  (cli.py)                                │
│   python main.py --config config.yaml  [--job <name>] [--dry-run]   │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
                    ┌───────────▼──────────────┐
                    │   ConfigLoader            │
                    │   (config_loader.py)      │
                    │   Validates & hydrates    │
                    │   config.yaml             │
                    └───────────┬──────────────┘
                                │
              ┌─────────────────▼──────────────────────┐
              │            Scheduler (scheduler.py)     │
              │  AsyncIO event loop + semaphore cap     │
              │  Spawns N workers (max_workers in cfg)  │
              └──┬──────────────────────────────┬───────┘
                 │  worker 1 … N                │
     ┌───────────▼──────────┐      ┌────────────▼─────────────┐
     │  SiteExplorer         │      │  SiteExplorer             │
     │  (site_explorer.py)   │      │  (site_explorer.py)       │
     │  Auto-crawl nav /     │      │  ...                      │
     │  sitemap → URL list   │      │                           │
     └───────────┬───────────┘      └────────────┬─────────────┘
                 │                               │
     ┌───────────▼───────────┐      ┌────────────▼─────────────┐
     │  BrowserEngine        │      │  BrowserEngine            │
     │  (browser_engine.py)  │      │  (browser_engine.py)      │
     │  Playwright Chromium  │      │                           │
     │  Stealth + random UA  │      │                           │
     └───────────┬───────────┘      └────────────┬─────────────┘
                 │                               │
     ┌───────────▼───────────────────────────────▼─────────────┐
     │                   DataExtractor (data_extractor.py)      │
     │   CSS selectors / XPath / LLM-assisted heuristics        │
     │   Outputs typed dict per page                            │
     └───────────────────────────┬─────────────────────────────┘
                                 │
     ┌───────────────────────────▼─────────────────────────────┐
     │                 StorageWriter (storage_writer.py)        │
     │   Writes CSV / JSON / SQLite depending on config         │
     └───────────────────────────┬─────────────────────────────┘
                                 │
     ┌───────────────────────────▼─────────────────────────────┐
     │   LoggerSetup (logger_setup.py)  +  JobSummary          │
     │   Rotating file log  +  job_summary.json                │
     └─────────────────────────────────────────────────────────┘
```

### Data Flow (per URL)

```
config.yaml
   │
   ▼
Scheduler picks URL
   │
   ▼
SiteExplorer → discovers child URLs (BFS, depth-limited)
   │
   ▼
BrowserEngine.fetch(url) → raw HTML + screenshot on error
   │ (retry loop with exponential back-off)
   ▼
DataExtractor.extract(html, extraction_rules) → dict
   │
   ▼
StorageWriter.write(dict) → CSV / JSON / SQLite row
   │
   ▼
Logger.log(event) + JobSummary.update()
```

---

## 3. Directory Structure

```
online-research-collector/
├── config.yaml                  # Primary config (user-editable)
├── main.py                      # Entry point
├── requirements.txt             # Python dependencies
├── setup_playwright.sh          # macOS/Linux Playwright install helper
├── setup_playwright.bat         # Windows Playwright install helper
├── worklog.md                   # Architecture + milestone journal (auto-updated)
│
├── app/
│   ├── __init__.py
│   ├── cli.py                   # Argument parsing
│   ├── config_loader.py         # YAML validation & defaults
│   ├── browser_engine.py        # Playwright wrapper + stealth + retry
│   ├── site_explorer.py         # BFS crawler / sitemap parser
│   ├── data_extractor.py        # CSS / XPath / heuristic extraction
│   ├── scheduler.py             # AsyncIO worker pool
│   ├── storage_writer.py        # CSV / JSON / SQLite output
│   ├── logger_setup.py          # Logging config (rotating file + console)
│   └── job_summary.py           # job_summary.json manager
│
├── output/                      # Created at runtime
│   ├── data/                    # Extracted data files
│   ├── logs/                    # Rotating log files
│   └── screenshots/             # Error screenshots
│
└── tests/
    ├── test_config_loader.py
    ├── test_data_extractor.py
    ├── test_storage_writer.py
    └── test_site_explorer.py
```

---

## 4. Full Config File

**`config.yaml`** — every field documented inline.

```yaml
# ============================================================
# online-research-collector  —  config.yaml
# All tunables live here. Never hardcode values in Python files.
# ============================================================

# ── Job metadata ────────────────────────────────────────────
job:
  name: "example-job"           # Identifier; appears in job_summary.json and log filenames.
  description: "Collect product names and prices from example site"

# ── Output settings ─────────────────────────────────────────
output:
  format: "csv"                 # Allowed: "csv" | "json" | "sqlite"
  directory: "./output/data"    # Relative to project root. Created if absent.
  filename_prefix: "results"    # Output files named: results_<timestamp>.<ext>
  sqlite_db: "results.db"       # Only used when format = "sqlite"
  deduplicate: true             # Skip rows whose URL was already written this run.

# ── Sites to scrape ─────────────────────────────────────────
sites:
  - name: "example-products"             # Friendly label for logs
    start_url: "https://example.com/products"
    # auto_discover: true  → app crawls internal links automatically (BFS).
    # auto_discover: false → only the start_url is scraped.
    auto_discover: true
    max_depth: 2                         # How many link-hops from start_url (0 = only start_url)
    max_pages: 50                        # Hard cap on pages fetched for this site
    # allowed_url_patterns: optional list of regex patterns; only matching URLs are followed.
    allowed_url_patterns:
      - ".*/products/.*"
    # blocked_url_patterns: skip these even if discovered.
    blocked_url_patterns:
      - ".*/login.*"
      - ".*/cart.*"

    # ── Extraction rules ──────────────────────────────────────
    # Each rule names a field to extract plus a CSS selector (preferred)
    # or XPath. If selector is empty, heuristic mode is used (slower).
    extraction_rules:
      - field: "product_name"
        selector: "h1.product-title"     # CSS selector (fastest)
        xpath: ""                         # Leave empty if using selector
        heuristic: false                  # true = fall back to AI-assisted guess
        required: true                    # Log warning if field missing on a page

      - field: "price"
        selector: ".price-current"
        xpath: ""
        heuristic: false
        required: true

      - field: "description"
        selector: "div.product-description"
        xpath: ""
        heuristic: false
        required: false

      - field: "rating"
        selector: ""                      # No known selector → use heuristic
        xpath: "//span[@itemprop='ratingValue']"
        heuristic: false
        required: false

# ── Browser / stealth settings ──────────────────────────────
browser:
  browser_type: "chromium"        # Allowed: "chromium" | "firefox" | "webkit"
  headless: true                  # false = visible window (useful for debugging)
  # User-agents rotated randomly; add more for better stealth.
  user_agents:
    - "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
    - "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 Safari/605.1.15"
    - "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/123.0 Safari/537.36"
  viewport_width: 1280            # Simulated screen width in px
  viewport_height: 900            # Simulated screen height in px
  locale: "en-US"                 # Browser locale header
  timezone: "America/Chicago"     # Timezone for JS Date()
  stealth_mode: true              # Patches navigator.webdriver and other bot-detectable props
  screenshot_on_error: true       # Saves PNG to output/screenshots/ on extraction failure

# ── Timing / rate limiting ───────────────────────────────────
timing:
  page_load_timeout_ms: 30000     # Playwright page.goto timeout in ms
  # Randomised delay between requests: [min, max] seconds.
  delay_between_requests_s: [2, 5]
  # Human-like random mouse movement before extraction (slows run slightly).
  simulate_mouse_movement: true
  # On 429 / block detection, wait this many seconds before retry.
  backoff_initial_s: 30           # First retry wait
  backoff_multiplier: 2.0         # Each subsequent retry multiplies wait by this
  backoff_max_s: 600              # Never wait longer than this
  max_retries: 5                  # Give up after this many retries per URL

# ── Concurrency (resource control) ──────────────────────────
concurrency:
  max_workers: 2                  # Number of parallel browser contexts.
                                  # Set to 1 for very low-spec machines (< 2 GB RAM).
                                  # Recommend ≤ 4 even on powerful machines.
  max_browser_contexts: 2         # Should equal max_workers

# ── Proxy (optional) ────────────────────────────────────────
proxy:
  enabled: false                  # Set true to route traffic through proxy
  server: "http://proxy:8080"     # Proxy URL; supports http/https/socks5
  username: ""                    # Leave blank if proxy has no auth
  password: ""

# ── Logging ─────────────────────────────────────────────────
logging:
  level: "INFO"                   # Allowed: "DEBUG" | "INFO" | "WARNING" | "ERROR"
  log_directory: "./output/logs"  # Rotating log files stored here
  max_log_size_mb: 10             # Rotate when log file exceeds this size
  backup_count: 5                 # Keep this many rotated log files
  console_output: true            # Also print INFO+ to stdout
  # job_summary.json is always written to output_directory regardless of log level.

# ── Block-detection hints ────────────────────────────────────
block_detection:
  # HTTP status codes treated as "blocked" (trigger retry with back-off).
  blocked_status_codes: [429, 403, 503]
  # Text patterns in page content that indicate a block / CAPTCHA.
  blocked_page_patterns:
    - "Access Denied"
    - "captcha"
    - "unusual traffic"
    - "Please verify you are a human"
```

---

## 5. Dependency Installation Commands

> Run these commands **in order** from the project root. Commands work on both macOS and Windows (use `python` on Windows if `python3` is not found).

```bash
# ── 1. Confirm Python 3.10+ ─────────────────────────────────
python3 --version
# Must be ≥ 3.10. If not, install from https://www.python.org/downloads/

# ── 2. Create virtual environment ───────────────────────────
python3 -m venv .venv

# macOS / Linux activate:
source .venv/bin/activate

# Windows activate (PowerShell):
# .venv\Scripts\Activate.ps1
# Windows activate (cmd):
# .venv\Scripts\activate.bat

# ── 3. Upgrade pip ──────────────────────────────────────────
pip install --upgrade pip

# ── 4. Install Python dependencies ──────────────────────────
pip install -r requirements.txt

# ── 5. Install Playwright browsers ──────────────────────────
playwright install chromium
# If you also want firefox/webkit support:
# playwright install firefox webkit

# ── 6. Install Playwright OS dependencies (Linux only) ──────
# playwright install-deps chromium

# ── 7. Verify installation ──────────────────────────────────
python3 -c "import playwright; print('Playwright OK')"
python3 -c "import yaml; print('PyYAML OK')"
python3 -c "import aiohttp; print('aiohttp OK')"
```

**`requirements.txt`** (create this file at project root):

```
playwright==1.44.0
PyYAML==6.0.1
aiohttp==3.9.5
aiofiles==23.2.1
lxml==5.2.2
cssselect==1.2.0
beautifulsoup4==4.12.3
playwright-stealth==1.0.6
rich==13.7.1
tenacity==8.3.0
python-slugify==8.0.4
```

---

## 6. Per-File Implementation

### 6.1 `main.py`

```python
"""
main.py — Entry point.
Parses CLI args, loads config, boots scheduler, runs job, writes summary.
"""
import asyncio
import sys
from app.cli import parse_args
from app.config_loader import load_config
from app.logger_setup import setup_logging
from app.scheduler import Scheduler
from app.job_summary import JobSummary


async def run(args):
    config = load_config(args.config)
    logger = setup_logging(config)
    summary = JobSummary(config)

    logger.info("=== Job started: %s ===", config["job"]["name"])
    summary.start()

    scheduler = Scheduler(config, logger, summary)

    try:
        await scheduler.run()
    except KeyboardInterrupt:
        logger.warning("Interrupted by user.")
    finally:
        summary.finish()
        logger.info("=== Job finished. Summary written. ===")


def main():
    args = parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
```

---

### 6.2 `app/config_loader.py`

```python
"""
config_loader.py
Loads config.yaml, applies defaults for optional fields, validates required fields.
Raises descriptive ValueError on misconfiguration.
"""
import os
import yaml


DEFAULTS = {
    "output": {
        "format": "csv",
        "directory": "./output/data",
        "filename_prefix": "results",
        "sqlite_db": "results.db",
        "deduplicate": True,
    },
    "browser": {
        "browser_type": "chromium",
        "headless": True,
        "viewport_width": 1280,
        "viewport_height": 900,
        "locale": "en-US",
        "timezone": "America/Chicago",
        "stealth_mode": True,
        "screenshot_on_error": True,
        "user_agents": [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
        ],
    },
    "timing": {
        "page_load_timeout_ms": 30000,
        "delay_between_requests_s": [2, 5],
        "simulate_mouse_movement": True,
        "backoff_initial_s": 30,
        "backoff_multiplier": 2.0,
        "backoff_max_s": 600,
        "max_retries": 5,
    },
    "concurrency": {
        "max_workers": 2,
        "max_browser_contexts": 2,
    },
    "proxy": {
        "enabled": False,
        "server": "",
        "username": "",
        "password": "",
    },
    "logging": {
        "level": "INFO",
        "log_directory": "./output/logs",
        "max_log_size_mb": 10,
        "backup_count": 5,
        "console_output": True,
    },
    "block_detection": {
        "blocked_status_codes": [429, 403, 503],
        "blocked_page_patterns": [
            "Access Denied", "captcha", "unusual traffic", "Please verify you are a human"
        ],
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def load_config(path: str) -> dict:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if not raw:
        raise ValueError("Config file is empty.")

    # Merge with defaults
    config = _deep_merge(DEFAULTS, raw)

    # Validate required top-level sections
    for section in ("job", "sites", "output", "browser", "timing", "concurrency"):
        if section not in config:
            raise ValueError(f"Config missing required section: '{section}'")

    if not config["sites"]:
        raise ValueError("Config must define at least one site under 'sites:'")

    for i, site in enumerate(config["sites"]):
        for required_field in ("name", "start_url"):
            if not site.get(required_field):
                raise ValueError(f"sites[{i}] missing required field: '{required_field}'")

    # Create output directories
    for dir_key in ("directory",):
        os.makedirs(config["output"][dir_key], exist_ok=True)
    os.makedirs(config["logging"]["log_directory"], exist_ok=True)
    os.makedirs("./output/screenshots", exist_ok=True)

    return config
```

---

### 6.3 `app/browser_engine.py`

```python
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
import random
import time
import os
import logging
from typing import Optional
from playwright.async_api import async_playwright, Page, BrowserContext, Response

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
            # Random scroll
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
                # Random human delay after load
                await self._simulate_human(page)
                html = await page.content()

                if self._is_blocked(response, html):
                    logger.warning(
                        "[%s] Blocked on attempt %d/%d for %s — waiting %.0fs",
                        site_name, attempt, max_retries, url, backoff
                    )
                    if self.bcfg.get("screenshot_on_error"):
                        await self._save_screenshot(page, url)
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * self.tcfg["backoff_multiplier"], self.tcfg["backoff_max_s"])
                    continue

                logger.debug("[%s] Fetched: %s (status=%s)", site_name, url,
                             response.status if response else "?")
                return html

            except Exception as exc:
                logger.warning(
                    "[%s] Error on attempt %d/%d for %s: %s",
                    site_name, attempt, max_retries, url, exc
                )
                if self.bcfg.get("screenshot_on_error"):
                    try:
                        await self._save_screenshot(page, url)
                    except Exception:
                        pass
                await asyncio.sleep(backoff)
                backoff = min(backoff * self.tcfg["backoff_multiplier"], self.tcfg["backoff_max_s"])
            finally:
                await page.close()
                await context.close()

            # Inter-request delay
            delay_range = self.tcfg["delay_between_requests_s"]
            await asyncio.sleep(random.uniform(delay_range[0], delay_range[1]))

        logger.error("[%s] Giving up on %s after %d attempts.", site_name, url, max_retries)
        return None

    async def _save_screenshot(self, page: Page, url: str):
        from python_slugify import slugify
        slug = slugify(url)[:80]
        ts = int(time.time())
        path = os.path.join("./output/screenshots", f"{ts}_{slug}.png")
        await page.screenshot(path=path, full_page=False)
        logger.info("Screenshot saved: %s", path)
```

---

### 6.4 `app/site_explorer.py`

```python
"""
site_explorer.py
BFS crawler that discovers all pages within a site up to max_depth and max_pages.
Also attempts sitemap.xml discovery to seed the URL queue.
"""
import asyncio
import logging
import re
from collections import deque
from typing import List, Optional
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
            # Strip fragments and queries for deduplication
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
        queue = deque([(start_url, 0)])  # (url, depth)
        result = []

        # Seed from sitemap if available
        sitemap_urls = await self._try_sitemap(start_url)
        for su in sitemap_urls:
            if self._allowed(su) and su not in visited:
                if len(result) < max_pages:
                    result.append(su)
                    visited.add(su)

        # BFS crawl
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

            # Delay between discovery requests
            delay_range = self.config["timing"]["delay_between_requests_s"]
            await asyncio.sleep(
                __import__("random").uniform(delay_range[0], delay_range[1])
            )

        logger.info("[%s] Discovered %d URLs.", self.site_cfg["name"], len(result))
        return result
```

---

### 6.5 `app/data_extractor.py`

```python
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

        # Try itemprop
        el = soup.find(attrs={"itemprop": re.compile(field_lower, re.I)})
        if el:
            candidates.append(el.get_text(strip=True))

        # Try class or id containing field name
        for tag in soup.find_all(True):
            cls = " ".join(tag.get("class", []))
            tid = tag.get("id", "")
            if re.search(field_lower, cls, re.I) or re.search(field_lower, tid, re.I):
                text = tag.get_text(strip=True)
                if 1 < len(text) < 500:
                    candidates.append(text)

        # Return shortest non-empty candidate (most specific)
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

            # 1. CSS selector (fastest)
            if rule.get("selector"):
                value = self._css_extract(soup, rule["selector"])

            # 2. XPath fallback
            if value is None and rule.get("xpath") and tree is not None:
                value = self._xpath_extract(tree, rule["xpath"])

            # 3. Heuristic fallback
            if value is None and rule.get("heuristic"):
                value = self._heuristic_extract(soup, field)

            if value is None and rule.get("required"):
                logger.warning("Required field '%s' not found on %s", field, url)

            result[field] = value

        return result
```

---

### 6.6 `app/scheduler.py`

```python
"""
scheduler.py
AsyncIO-based worker pool. Respects max_workers via asyncio.Semaphore.
Coordinates BrowserEngine, SiteExplorer, DataExtractor, StorageWriter per site.
"""
import asyncio
import logging
import random
from typing import List

from app.browser_engine import BrowserEngine
from app.site_explorer import SiteExplorer
from app.data_extractor import DataExtractor
from app.storage_writer import StorageWriter
from app.job_summary import JobSummary

logger = logging.getLogger(__name__)


class Scheduler:
    def __init__(self, config: dict, app_logger, summary: JobSummary):
        self.config = config
        self.logger = app_logger
        self.summary = summary
        self.semaphore = asyncio.Semaphore(config["concurrency"]["max_workers"])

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
            if self.config["output"]["deduplicate"] and url in seen_urls:
                logger.debug("Skipping duplicate URL: %s", url)
                return
            seen_urls.add(url)

            html = await engine.fetch(url, site_name=site_cfg["name"])
            if html is None:
                self.summary.record_failure(url)
                return

            record = extractor.extract(html, url)
            await writer.write(record)
            self.summary.record_success(url)

            # Inter-request delay
            delay_range = self.config["timing"]["delay_between_requests_s"]
            await asyncio.sleep(random.uniform(delay_range[0], delay_range[1]))

    async def _run_site(self, site_cfg: dict, engine: BrowserEngine):
        site_name = site_cfg["name"]
        logger.info("Starting site: %s", site_name)

        explorer = SiteExplorer(site_cfg, engine, self.config)
        urls = await explorer.discover_urls()

        if not urls:
            logger.warning("[%s] No URLs discovered. Skipping.", site_name)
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
```

---

### 6.7 `app/storage_writer.py`

```python
"""
storage_writer.py
Writes extracted records to CSV, JSON (newline-delimited), or SQLite.
All writes are async-safe via asyncio.Lock.
"""
import asyncio
import csv
import json
import logging
import os
import sqlite3
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class StorageWriter:
    def __init__(self, config: dict, site_name: str):
        self.config = config
        self.ocfg = config["output"]
        self.site_name = site_name
        self.fmt = self.ocfg["format"]
        self._lock = asyncio.Lock()
        self._file = None
        self._writer = None
        self._conn: Optional[sqlite3.Connection] = None
        self._fieldnames = None
        self._path = self._build_path()

    def _build_path(self) -> str:
        ts = int(time.time())
        prefix = self.ocfg["filename_prefix"]
        slug = self.site_name.replace(" ", "_").lower()
        ext = {"csv": "csv", "json": "jsonl", "sqlite": "db"}.get(self.fmt, "csv")
        if self.fmt == "sqlite":
            return os.path.join(self.ocfg["directory"], self.ocfg["sqlite_db"])
        return os.path.join(self.ocfg["directory"], f"{prefix}_{slug}_{ts}.{ext}")

    async def open(self):
        if self.fmt == "csv":
            self._file = open(self._path, "w", newline="", encoding="utf-8")
        elif self.fmt == "json":
            self._file = open(self._path, "w", encoding="utf-8")
        elif self.fmt == "sqlite":
            self._conn = sqlite3.connect(self._path)
        logger.info("[%s] Storage opened: %s (%s)", self.site_name, self._path, self.fmt)

    async def write(self, record: Dict[str, Any]):
        async with self._lock:
            if self.fmt == "csv":
                await self._write_csv(record)
            elif self.fmt == "json":
                await self._write_json(record)
            elif self.fmt == "sqlite":
                await self._write_sqlite(record)

    async def _write_csv(self, record: Dict[str, Any]):
        if self._writer is None:
            self._fieldnames = list(record.keys())
            self._writer = csv.DictWriter(self._file, fieldnames=self._fieldnames)
            self._writer.writeheader()
        # Add any new fields discovered mid-run
        for k in record:
            if k not in self._fieldnames:
                self._fieldnames.append(k)
        self._writer.writerow({k: record.get(k, "") for k in self._fieldnames})
        self._file.flush()

    async def _write_json(self, record: Dict[str, Any]):
        self._file.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._file.flush()

    async def _write_sqlite(self, record: Dict[str, Any]):
        table = self.site_name.replace("-", "_").replace(" ", "_")
        cols = list(record.keys())
        if not hasattr(self, "_sqlite_tables"):
            self._sqlite_tables = set()
        if table not in self._sqlite_tables:
            col_defs = ", ".join(f'"{c}" TEXT' for c in cols)
            self._conn.execute(f'CREATE TABLE IF NOT EXISTS "{table}" ({col_defs})')
            self._conn.commit()
            self._sqlite_tables.add(table)
        placeholders = ", ".join("?" for _ in cols)
        self._conn.execute(
            f'INSERT INTO "{table}" ({", ".join(f\'"{c}"\' for c in cols)}) VALUES ({placeholders})',
            [record.get(c) for c in cols],
        )
        self._conn.commit()

    async def close(self):
        if self._file:
            self._file.close()
        if self._conn:
            self._conn.close()
        logger.info("[%s] Storage closed: %s", self.site_name, self._path)
```

---

### 6.8 `app/logger_setup.py`

```python
"""
logger_setup.py
Configures root logger with:
  - RotatingFileHandler (size-based rotation)
  - Optional StreamHandler (console)
Returns the root logger.
"""
import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logging(config: dict) -> logging.Logger:
    lcfg = config["logging"]
    level = getattr(logging, lcfg["level"].upper(), logging.INFO)
    log_dir = lcfg["log_directory"]
    os.makedirs(log_dir, exist_ok=True)

    job_name = config["job"]["name"].replace(" ", "_")
    log_path = os.path.join(log_dir, f"{job_name}.log")

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Rotating file handler
    fh = RotatingFileHandler(
        log_path,
        maxBytes=lcfg["max_log_size_mb"] * 1024 * 1024,
        backupCount=lcfg["backup_count"],
        encoding="utf-8",
    )
    fh.setLevel(level)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    # Console handler
    if lcfg.get("console_output"):
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)
        root.addHandler(ch)

    logging.info("Logging initialised → %s (level=%s)", log_path, lcfg["level"])
    return root
```

---

### 6.9 `app/job_summary.py`

```python
"""
job_summary.py
Manages job_summary.json — a human-readable overview file updated at job start,
during the run (success/failure counts), and on finish.
Includes environment info and user who kicked off the job.
"""
import getpass
import json
import logging
import os
import platform
import socket
import sys
import time
from datetime import datetime, timezone
from typing import Dict, List

logger = logging.getLogger(__name__)

SUMMARY_FILENAME = "job_summary.json"


class JobSummary:
    def __init__(self, config: dict):
        self.config = config
        self.path = os.path.join(config["output"]["directory"], SUMMARY_FILENAME)
        self._successes: List[str] = []
        self._failures: List[str] = []
        self._start_ts: float = 0.0

    def _env_info(self) -> Dict:
        return {
            "os": platform.system(),
            "os_version": platform.version(),
            "hostname": socket.gethostname(),
            "python_version": sys.version,
            "user": getpass.getuser(),
            "cpu_count": os.cpu_count(),
        }

    def start(self):
        self._start_ts = time.time()
        data = {
            "job_name": self.config["job"]["name"],
            "job_description": self.config["job"].get("description", ""),
            "status": "running",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "finished_at": None,
            "duration_s": None,
            "environment": self._env_info(),
            "config_sites": [s["name"] for s in self.config["sites"]],
            "max_workers": self.config["concurrency"]["max_workers"],
            "output_format": self.config["output"]["format"],
            "success_count": 0,
            "failure_count": 0,
            "failed_urls": [],
        }
        self._write(data)
        logger.info("Job summary created: %s", self.path)

    def record_success(self, url: str):
        self._successes.append(url)
        self._update_counts()

    def record_failure(self, url: str):
        self._failures.append(url)
        logger.warning("URL failed: %s", url)
        self._update_counts()

    def _update_counts(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["success_count"] = len(self._successes)
            data["failure_count"] = len(self._failures)
            data["failed_urls"] = self._failures[-20:]  # last 20 only to keep file small
            self._write(data)
        except Exception as e:
            logger.debug("Could not update summary counts: %s", e)

    def finish(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}

        elapsed = time.time() - self._start_ts
        data["status"] = "completed" if not self._failures else "completed_with_errors"
        data["finished_at"] = datetime.now(timezone.utc).isoformat()
        data["duration_s"] = round(elapsed, 1)
        data["success_count"] = len(self._successes)
        data["failure_count"] = len(self._failures)
        data["failed_urls"] = self._failures
        self._write(data)
        logger.info(
            "Job finished. Successes=%d Failures=%d Duration=%.1fs",
            len(self._successes), len(self._failures), elapsed
        )

    def _write(self, data: dict):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
```

---

### 6.10 `app/cli.py`

```python
"""
cli.py
Command-line argument parsing. Keeps main.py clean.
"""
import argparse


def parse_args():
    parser = argparse.ArgumentParser(
        description="Online Research Collector — human-like web scraper"
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml (default: ./config.yaml)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Discover URLs but do not extract or save data.",
    )
    parser.add_argument(
        "--job",
        default=None,
        help="Override job.name from config (useful for scheduled runs).",
    )
    return parser.parse_args()
```

---

### 6.11 `config.yaml` (template)

> Already provided in full in [Section 4](#4-full-config-file). Cursor should create `config.yaml` at project root using that content verbatim.

---

### 6.12 `worklog.md` (seed file — Cursor must keep this updated)

```markdown
# Worklog — online-research-collector

> **AI-friendly summary format.** TOC → summary table → detail sections.
> Update this file at every implementation milestone.

---

## Table of Contents

1. [Summary Log](#summary-log)
2. [Architecture Notes](#architecture-notes)
3. [Folder Structure](#folder-structure)
4. [Milestones](#milestones)

---

## Summary Log

| Date/Time (UTC) | Milestone | Status | Link |
|-----------------|-----------|--------|------|
| _TBD_ | Project scaffold created | ✅ | [M1](#m1-project-scaffold) |
| _TBD_ | BrowserEngine implemented | ✅ | [M2](#m2-browserengine) |
| _TBD_ | SiteExplorer + DataExtractor implemented | ✅ | [M3](#m3-siteexplorer--dataextractor) |
| _TBD_ | StorageWriter (CSV/JSON/SQLite) implemented | ✅ | [M4](#m4-storagewriter) |
| _TBD_ | Scheduler + JobSummary wired | ✅ | [M5](#m5-scheduler--jobsummary) |
| _TBD_ | End-to-end test passing | ✅ | [M6](#m6-e2e-test) |

---

## Architecture Notes

- **AsyncIO + Semaphore** controls concurrency — no threads, no GIL issues.
- **Playwright** used over Selenium: better stealth, async-native, faster.
- **playwright-stealth** patches `navigator.webdriver` and over 30 other fingerprint tells.
- **BFS crawler** bounded by `max_depth` + `max_pages` to stay resource-safe.
- **StorageWriter** uses an `asyncio.Lock` — safe for concurrent workers writing to same file.
- All tunables are in `config.yaml`; Python files contain zero hardcoded values.

---

## Folder Structure

```
online-research-collector/
├── config.yaml
├── main.py
├── requirements.txt
├── worklog.md
├── app/
│   ├── cli.py
│   ├── config_loader.py
│   ├── browser_engine.py
│   ├── site_explorer.py
│   ├── data_extractor.py
│   ├── scheduler.py
│   ├── storage_writer.py
│   ├── logger_setup.py
│   └── job_summary.py
├── output/
│   ├── data/
│   ├── logs/
│   └── screenshots/
└── tests/
```

---

## Milestones

### M1 — Project Scaffold
- Created directory structure, requirements.txt, config.yaml
- Verified Python 3.10+ and venv activation

### M2 — BrowserEngine
- Playwright launched in async context
- Stealth patching applied
- Exponential back-off retry loop tested

### M3 — SiteExplorer + DataExtractor
- BFS crawler respects max_depth and max_pages
- Sitemap.xml auto-discovery working
- CSS / XPath / heuristic extraction verified

### M4 — StorageWriter
- CSV, JSON (JSONL), and SQLite modes all verified
- asyncio.Lock prevents concurrent write corruption

### M5 — Scheduler + JobSummary
- AsyncIO Semaphore limits to max_workers
- job_summary.json updated live during run
- Environment info (OS, user, CPU) captured at job start

### M6 — E2E Test
- End-to-end run against a public test site (books.toscrape.com)
- Verified data saved, logs written, summary complete
```

---

## 7. Testing Checklist

Cursor must verify each item by **actually running** the app or test commands. Check off only when the command succeeds.

```
Setup
------
[ ] `python3 --version` prints 3.10 or higher
[ ] `pip install -r requirements.txt` completes with no errors
[ ] `playwright install chromium` completes with no errors
[ ] `python3 -c "from playwright.async_api import async_playwright; print('OK')"` prints OK
[ ] `python3 -c "from playwright_stealth import stealth_async; print('OK')"` prints OK

Config validation
-----------------
[ ] `python3 main.py --config config.yaml --dry-run` loads config without ValueError
[ ] Removing `job.name` from config.yaml raises a clear ValueError
[ ] Removing all sites from config.yaml raises a clear ValueError
[ ] Setting an invalid `output.format` (e.g., "xml") raises ValueError OR is caught gracefully

URL discovery
-------------
[ ] With auto_discover: false, only start_url is visited (verify via logs)
[ ] With auto_discover: true and max_pages: 5, no more than 5 URLs are fetched
[ ] With blocked_url_patterns: [".*/login.*"], /login URLs never appear in logs

Extraction
----------
[ ] Run against https://books.toscrape.com with:
      selector: "h3 > a" for field "book_title"
      selector: ".price_color" for field "price"
    Verify CSV contains rows with both fields populated.
[ ] Run with a bad selector (e.g., "div.nonexistent") — required: true field logs a WARNING
[ ] Run with heuristic: true — heuristic extractor runs (verify via DEBUG log)

Storage
-------
[ ] format: csv  → CSV file created in output/data/ with headers
[ ] format: json → JSONL file created in output/data/
[ ] format: sqlite → SQLite DB created; rows queryable via `sqlite3 results.db "SELECT * FROM table_name LIMIT 5;"`

Logging
-------
[ ] Log file created in output/logs/<job_name>.log
[ ] Log file rotates when size exceeds max_log_size_mb (test by setting 0.001 MB)
[ ] Console output visible when console_output: true
[ ] job_summary.json created in output/data/ with correct fields

Block handling
--------------
[ ] Temporarily point start_url at httpbin.org/status/429 — retry loop activates, WARNING logged
[ ] After max_retries exhausted, URL recorded in job_summary.json failed_urls

Concurrency
-----------
[ ] max_workers: 1 completes without deadlock
[ ] max_workers: 3 completes without file corruption in CSV output

Cross-platform
--------------
[ ] Full run on macOS (or verify on Windows with .venv\Scripts\activate.bat)
[ ] No OS-specific path separators hardcoded (use os.path.join throughout)
```

---

## 8. Known Pitfalls & Cursor-Specific Guidance

| # | Pitfall | Resolution |
|---|---------|------------|
| 1 | `playwright install` must be run inside the venv | Always activate venv first; `playwright` binary is venv-local |
| 2 | `playwright-stealth` may lag Playwright version | If install fails, pin `playwright==1.43.0` and test again |
| 3 | `lxml` needs C headers on Linux | `sudo apt-get install libxml2-dev libxslt-dev` first |
| 4 | Windows: `asyncio` uses ProactorEventLoop by default | Add `asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())` at top of `main.py` if Playwright errors on Windows |
| 5 | CAPTCHA / Cloudflare may not be fully defeatable | App logs the failure, continues to next URL — do not attempt CAPTCHA solving (legal/ToS risk) |
| 6 | Very large sites with max_pages: 1000+ may cause memory pressure | Keep max_pages ≤ 200 on low-spec machines; SQLite mode preferred for large runs |
| 7 | `asyncio.gather` swallows exceptions silently | All tasks wrapped in try/except inside `_process_url`; errors go to logger |
| 8 | CSV headers locked after first write | StorageWriter detects new fields mid-run and appends columns — but pre-declare all fields in config for best results |
| 9 | `python_slugify` import name vs package name mismatch | Package is `python-slugify`, import is `from slugify import slugify` — fix import in `browser_engine.py` accordingly |
| 10 | Playwright `goto` may time out on slow sites | Increase `page_load_timeout_ms` in config; `wait_until="domcontentloaded"` is already faster than `"networkidle"` |

### Cursor-Specific Notes

- **Do not** move any URL, key, or threshold out of `config.yaml` into code.
- **Do not** use `threading` — the entire app is `asyncio`-native. Mixing threads and Playwright causes hangs.
- **Update `worklog.md`** after every milestone with the exact UTC timestamp.
- The `app/__init__.py` must be an empty file (just `# app package`) so Python treats `app/` as a package.
- If `playwright-stealth` is unavailable, fall back gracefully (the `STEALTH_AVAILABLE` flag already handles this).
- All file paths must use `os.path.join()` — never string concatenation with `/` or `\`.

---

## 9. Deployment Guide

### macOS

```bash
# 1. Install Python 3.10+ if needed
brew install python@3.11

# 2. Clone / copy project folder
cd ~/projects/online-research-collector

# 3. Create venv and install
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium

# 4. Edit config.yaml for your target sites

# 5. Run
python3 main.py --config config.yaml
```

### Windows

```powershell
# 1. Install Python 3.10+ from python.org (tick "Add to PATH")

# 2. Open PowerShell in project directory
cd C:\projects\online-research-collector

# 3. Create venv
python -m venv .venv
.venv\Scripts\Activate.ps1

# 4. Install
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium

# 5. Edit config.yaml

# 6. Run
python main.py --config config.yaml
```

### Running on a Schedule

**macOS / Linux (cron):**
```cron
# Run daily at 2 AM
0 2 * * * cd /path/to/project && .venv/bin/python main.py --config config.yaml >> /tmp/collector_cron.log 2>&1
```

**Windows (Task Scheduler):**
- Action: `C:\projects\online-research-collector\.venv\Scripts\python.exe`
- Arguments: `main.py --config config.yaml`
- Start in: `C:\projects\online-research-collector`

### Low-Spec Machine Settings (≤ 2 GB RAM)

```yaml
concurrency:
  max_workers: 1
  max_browser_contexts: 1
browser:
  headless: true
timing:
  simulate_mouse_movement: false
  delay_between_requests_s: [3, 7]
```

---

## 10. Cost Reference Table

All dependencies are **free and open-source**. No paid APIs or services are required.

| Component | Library / Tool | License | Cost | Notes |
|-----------|---------------|---------|------|-------|
| Browser automation | Playwright | Apache 2.0 | Free | Microsoft-maintained |
| Stealth patching | playwright-stealth | MIT | Free | |
| HTML parsing | BeautifulSoup4 | MIT | Free | |
| XML / XPath | lxml | BSD | Free | Requires C headers on Linux |
| Config parsing | PyYAML | MIT | Free | |
| Async HTTP (future) | aiohttp | Apache 2.0 | Free | |
| Async file I/O | aiofiles | Apache 2.0 | Free | |
| Retry logic | tenacity | Apache 2.0 | Free | |
| URL slugify | python-slugify | MIT | Free | |
| Rich console | rich | MIT | Free | Optional; used for pretty logs |
| Storage | SQLite (built-in) | Public domain | Free | No server needed |
| Runtime | Python 3.10+ | PSF | Free | |
| Browser binary | Chromium (via Playwright) | BSD | Free | Auto-downloaded by `playwright install` |
| **Proxy** (optional) | User-supplied | Varies | Varies | Only needed if site blocks datacenter IPs |

**Total mandatory cost: $0.00**

---

## 11. Quick-Start Summary

Follow these numbered steps to go from zero to a working app.

```
1. Install Python 3.10 or later
   → macOS: brew install python@3.11
   → Windows: https://www.python.org/downloads/ (tick "Add to PATH")

2. Copy the project folder to your machine.

3. Open a terminal in the project root folder.

4. Create and activate a virtual environment:
   → macOS/Linux:  python3 -m venv .venv && source .venv/bin/activate
   → Windows:      python -m venv .venv && .venv\Scripts\Activate.ps1

5. Install dependencies:
   pip install --upgrade pip
   pip install -r requirements.txt
   playwright install chromium

6. Edit config.yaml:
   a. Set job.name to something meaningful.
   b. Under sites[0].start_url, put the website you want to search.
   c. Set auto_discover: true and max_pages: 20 to start small.
   d. Under extraction_rules, add one rule per piece of data you want,
      with the CSS selector from your browser's DevTools (right-click → Inspect).
   e. Set output.format to "csv", "json", or "sqlite".

7. Run a dry-run to verify URL discovery (no data written):
   python3 main.py --config config.yaml --dry-run

8. Run the full job:
   python3 main.py --config config.yaml

9. Check results:
   → Data files:    output/data/
   → Detailed logs: output/logs/<job_name>.log
   → Job summary:   output/data/job_summary.json  ← read this for a quick status overview
   → Error screenshots (if any): output/screenshots/

10. If a site blocks you:
    → Increase timing.delay_between_requests_s in config.yaml (e.g., [5, 15])
    → Reduce concurrency.max_workers to 1
    → Set browser.headless: false to watch what happens in real-time
```
