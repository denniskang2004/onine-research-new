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

    fh = RotatingFileHandler(
        log_path,
        maxBytes=lcfg["max_log_size_mb"] * 1024 * 1024,
        backupCount=lcfg["backup_count"],
        encoding="utf-8",
    )
    fh.setLevel(level)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    if lcfg.get("console_output"):
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)
        root.addHandler(ch)

    logging.info("Logging initialised → %s (level=%s)", log_path, lcfg["level"])
    return root
