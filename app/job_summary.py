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
            data["failed_urls"] = self._failures[-20:]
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
            len(self._successes),
            len(self._failures),
            elapsed,
        )

    def _write(self, data: dict):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
