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

    if not config["job"].get("name"):
        raise ValueError("Config missing required field: job.name")

    if not config["sites"]:
        raise ValueError("Config must define at least one site under 'sites:'")

    fmt = config["output"].get("format", "csv")
    if fmt not in ("csv", "json", "sqlite"):
        raise ValueError(
            f"Invalid output.format: {fmt!r}. Allowed: 'csv', 'json', 'sqlite'."
        )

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
