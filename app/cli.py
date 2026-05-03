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
