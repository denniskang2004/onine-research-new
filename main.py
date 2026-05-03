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
    if getattr(args, "job", None):
        config["job"]["name"] = args.job

    logger = setup_logging(config)
    summary = JobSummary(config)

    logger.info("=== Job started: %s ===", config["job"]["name"])
    summary.start()

    scheduler = Scheduler(config, logger, summary, dry_run=args.dry_run)

    try:
        await scheduler.run()
    except KeyboardInterrupt:
        logger.warning("Interrupted by user.")
    finally:
        summary.finish()
        logger.info("=== Job finished. Summary written. ===")


def main():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    args = parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
