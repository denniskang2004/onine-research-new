"""Tests for app.storage_writer."""
import asyncio
import csv
import json
import os
import sqlite3
import tempfile
import unittest

from app.storage_writer import StorageWriter


def _base_config(tmpdir: str, fmt: str) -> dict:
    return {
        "output": {
            "format": fmt,
            "directory": tmpdir,
            "filename_prefix": "results",
            "sqlite_db": "test_results.db",
            "deduplicate": True,
        }
    }


class TestStorageWriter(unittest.TestCase):
    def test_csv_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _base_config(tmp, "csv")
            w = StorageWriter(cfg, "site-a")

            async def run():
                await w.open()
                await w.write({"_url": "https://a", "f1": "v1"})
                await w.write({"_url": "https://b", "f1": "v2", "f2": "x"})
                await w.close()

            asyncio.run(run())
            files = [f for f in os.listdir(tmp) if f.endswith(".csv")]
            self.assertEqual(len(files), 1)
            path = os.path.join(tmp, files[0])
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["f1"], "v1")

    def test_jsonl_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _base_config(tmp, "json")
            w = StorageWriter(cfg, "site-a")

            async def run():
                await w.open()
                await w.write({"a": 1})
                await w.close()

            asyncio.run(run())
            files = [f for f in os.listdir(tmp) if f.endswith(".jsonl")]
            self.assertEqual(len(files), 1)
            with open(os.path.join(tmp, files[0]), encoding="utf-8") as f:
                line = f.readline()
            self.assertEqual(json.loads(line)["a"], 1)

    def test_sqlite_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _base_config(tmp, "sqlite")
            w = StorageWriter(cfg, "site-a")

            async def run():
                await w.open()
                await w.write({"_url": "https://x", "k": "v"})
                await w.close()

            asyncio.run(run())
            db_path = os.path.join(tmp, "test_results.db")
            self.assertTrue(os.path.isfile(db_path))
            con = sqlite3.connect(db_path)
            try:
                cur = con.execute('SELECT COUNT(*) FROM "site_a"')
                self.assertEqual(cur.fetchone()[0], 1)
            finally:
                con.close()


if __name__ == "__main__":
    unittest.main()
