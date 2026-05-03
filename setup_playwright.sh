#!/usr/bin/env bash
# Install Playwright browsers (run from project root with venv activated).
set -euo pipefail
cd "$(dirname "$0")"
playwright install chromium
