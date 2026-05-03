"""Tests for app.config_loader."""
import os
import tempfile
import unittest

from app.config_loader import load_config


class TestConfigLoader(unittest.TestCase):
    def test_load_minimal_valid(self):
        yaml_content = """
job:
  name: "t"
  description: "d"
sites:
  - name: "s"
    start_url: "https://example.com"
output: {}
browser: {}
timing: {}
concurrency: {}
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            path = f.name
        try:
            cfg = load_config(path)
            self.assertEqual(cfg["job"]["name"], "t")
            self.assertEqual(cfg["output"]["format"], "csv")
        finally:
            os.unlink(path)

    def test_missing_job_name_raises(self):
        yaml_content = """
job:
  description: "d"
sites:
  - name: "s"
    start_url: "https://example.com"
output: {}
browser: {}
timing: {}
concurrency: {}
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            path = f.name
        try:
            with self.assertRaises(ValueError) as ctx:
                load_config(path)
            self.assertIn("job.name", str(ctx.exception))
        finally:
            os.unlink(path)

    def test_empty_sites_raises(self):
        yaml_content = """
job:
  name: "t"
sites: []
output: {}
browser: {}
timing: {}
concurrency: {}
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            path = f.name
        try:
            with self.assertRaises(ValueError) as ctx:
                load_config(path)
            self.assertIn("sites", str(ctx.exception))
        finally:
            os.unlink(path)

    def test_invalid_output_format_raises(self):
        yaml_content = """
job:
  name: "t"
sites:
  - name: "s"
    start_url: "https://example.com"
output:
  format: xml
browser: {}
timing: {}
concurrency: {}
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            path = f.name
        try:
            with self.assertRaises(ValueError) as ctx:
                load_config(path)
            self.assertIn("format", str(ctx.exception))
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
