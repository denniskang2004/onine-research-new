# Worklog — online-research-collector

> **AI-friendly summary format.** TOC → summary table → detail sections.
> Update this file at every implementation milestone.

---

## Table of Contents

1. [Summary Log](#summary-log)
2. [Architecture Notes](#architecture-notes)
3. [Folder Structure](#folder-structure)
4. [Milestones](#milestones)
5. [Configuring a new website](#configuring-a-new-website)

---

## Summary Log

| Date/Time (UTC) | Milestone | Status | Link |
|-----------------|-----------|--------|------|
| 2026-05-03T00:00:00Z | Project scaffold created | Done | [M1](#m1-project-scaffold) |
| 2026-05-03T00:00:00Z | BrowserEngine implemented | Done | [M2](#m2-browserengine) |
| 2026-05-03T00:00:00Z | SiteExplorer + DataExtractor implemented | Done | [M3](#m3-siteexplorer--dataextractor) |
| 2026-05-03T00:00:00Z | StorageWriter (CSV/JSON/SQLite) implemented | Done | [M4](#m4-storagewriter) |
| 2026-05-03T00:00:00Z | Scheduler + JobSummary wired | Done | [M5](#m5-scheduler--jobsummary) |
| 2026-05-03T00:00:00Z | Initial tests + config validation | Done | [M6](#m6-tests) |
| 2026-05-03T12:00:00Z | User guide: configuring a new site in `config.yaml` | Done | [§5](#configuring-a-new-website) |
| 2026-05-03T12:30:00Z | Public Git remote: initial push to GitHub | Done | [M7](#m7-public-repository) |

---

## Architecture Notes

- **AsyncIO + Semaphore** controls concurrency — no threads, no GIL issues.
- **Playwright** used over Selenium: better stealth, async-native, faster.
- **playwright-stealth** patches `navigator.webdriver` and other fingerprint tells when installed.
- **BFS crawler** bounded by `max_depth` + `max_pages` to stay resource-safe.
- **StorageWriter** uses an `asyncio.Lock` — safe for concurrent workers writing to same file.
- **Dry-run** runs URL discovery only; no extract/save and no second pass over URLs after discovery.
- **`--job`** overrides `job.name` after config load (log filenames + summary metadata).
- **`output.format`** validated in `config_loader` (`csv` | `json` | `sqlite`).
- All tunables are in `config.yaml`; Python avoids hardcoded thresholds.
- Step-by-step instructions for adding a new target site are in [Configuring a new website](#configuring-a-new-website).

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

- Created directory structure, requirements.txt, config.yaml, setup_playwright scripts, `.cursor/rules` for worklog updates.

### M2 — BrowserEngine

- Playwright launched in async context; stealth optional; exponential back-off retry loop; screenshots via `slugify` (python-slugify).

### M3 — SiteExplorer + DataExtractor

- BFS crawler respects max_depth and max_pages; sitemap.xml seeding; CSS / XPath / heuristic extraction.

### M4 — StorageWriter

- CSV (dynamic headers), JSONL, and SQLite modes; asyncio.Lock for writes.

### M5 — Scheduler + JobSummary

- AsyncIO Semaphore limits to max_workers; `seen_urls` guarded by lock; job_summary.json updated during run; Windows `SelectorEventLoop` policy in `main.py`.

### M6 — Tests

- Unit tests for config_loader, data_extractor, storage_writer, site_explorer helpers (no live browser in default test run).

### Config template tweak

- `allowed_url_patterns` default uses `.*/products.*` so `https://example.com/products` matches (`.*/products/.*` excluded the bare `/products` path).

<a id="m7-public-repository"></a>

### M7 — Public repository

- Initialized git on `main`, committed project sources, pushed to [denniskang2004/onine-research-new](https://github.com/denniskang2004/onine-research-new.git) (`origin`).

---

## Configuring a new website

End-user steps for adding a target (example: **www.whitepages.com**) under `sites:` in `config.yaml`.

### 1. Compliance and scope

Before changing config: review the site’s **Terms of Service**, **robots.txt**, and whether the data is **personal or directory** data. Many people-search sites restrict automation; this app does not solve CAPTCHA or logins—it drives a normal browser only.

### 2. Add a `sites:` block

| Field | Purpose |
|--------|---------|
| `name` | Short label for logs and outputs (e.g. `whitepages-sample`). |
| `start_url` | First page to open (`https://...`), often a specific results or category URL—not necessarily the homepage. |
| `auto_discover` | `false` if only fixed URLs matter; `true` to follow internal links (BFS). |
| `max_depth` / `max_pages` | Start conservative (e.g. `max_depth: 1`, `max_pages: 10`). |
| `allowed_url_patterns` | Regex list of URLs **allowed** to be followed; empty means same-domain links may all qualify (risky on large sites). |
| `blocked_url_patterns` | Regex for paths to skip (e.g. `.*login.*`, account/checkout). |
| `extraction_rules` | One rule per output field (`field`, `selector`, `xpath`, `heuristic`, `required`). |

Example shape (replace URLs and selectors with real, permitted targets):

```yaml
sites:
  - name: "whitepages-sample"
    start_url: "https://www.whitepages.com/some/path/you-actually-need"
    auto_discover: false
    max_depth: 0
    max_pages: 20
    allowed_url_patterns:
      - "^https://www\\.whitepages\\.com/your-allowed-path.*"
    blocked_url_patterns:
      - ".*/login.*"
      - ".*/account.*"
    extraction_rules:
      - field: "title"
        selector: "h1"
        xpath: ""
        heuristic: false
        required: false
```

### 3. Choosing CSS selectors

1. Open `start_url` in the browser.
2. Right-click the text to capture → **Inspect**.
3. In DevTools, right-click the node → **Copy** → **Copy selector** (or shorten manually).
4. Put that string in `selector:` for the matching `field:`.

Prefer CSS; use `xpath:` when CSS is awkward. Use `heuristic: true` only as a fallback. Set `required: true` to get log warnings when a field is missing.

### 4. Browser and timing

While debugging: `browser.headless: false`. If throttled, increase `timing.delay_between_requests_s` and set `concurrency.max_workers: 1`.

### 5. Validate and run

- Dry-run (discovery only, no extract/save in current design):  
  `PYTHONPATH=. python main.py --config config.yaml --dry-run`
- Full run:  
  `PYTHONPATH=. python main.py --config config.yaml`

Inspect `output/data/`, `output/logs/<job_name>.log`, `output/data/job_summary.json`, and `output/screenshots/` on errors.

### 6. Blocks and retries

If the site rate-limits or shows block pages, adjust delays and workers in `config.yaml` only—do not rely on bypassing their protections.
