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
        self._lock: Optional[asyncio.Lock] = None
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
        self._lock = asyncio.Lock()
        if self.fmt == "csv":
            self._file = open(self._path, "w", newline="", encoding="utf-8")
        elif self.fmt == "json":
            self._file = open(self._path, "w", encoding="utf-8")
        elif self.fmt == "sqlite":
            self._conn = sqlite3.connect(self._path)
        logger.info("[%s] Storage opened: %s (%s)", self.site_name, self._path, self.fmt)

    async def write(self, record: Dict[str, Any]):
        if self._lock is None:
            self._lock = asyncio.Lock()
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
            self._writer = csv.DictWriter(
                self._file,
                fieldnames=self._fieldnames,
                extrasaction="ignore",
            )
            self._writer.writeheader()
        for k in record:
            if k not in self._fieldnames:
                self._fieldnames.append(k)
        self._writer.fieldnames = self._fieldnames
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
        quoted_cols = ", ".join(f'"{c}"' for c in cols)
        self._conn.execute(
            f'INSERT INTO "{table}" ({quoted_cols}) VALUES ({placeholders})',
            [record.get(c) for c in cols],
        )
        self._conn.commit()

    async def close(self):
        if self._file:
            self._file.close()
        if self._conn:
            self._conn.close()
        logger.info("[%s] Storage closed: %s", self.site_name, self._path)
