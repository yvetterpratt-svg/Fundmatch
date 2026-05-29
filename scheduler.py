"""Scheduler for automated tasks."""

import os
import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

CRAWL_SCHEDULE = os.getenv("CRAWL_SCHEDULE", "0 9 * * MON")
ARCHIVE_SCHEDULE = os.getenv("ARCHIVE_SCHEDULE", "0 2 * * *")
SIGNAL_SCHEDULE = os.getenv("SIGNAL_SCHEDULE", "0 17 * * FRI")

scheduler = BackgroundScheduler()


def schedule_crawl():
    logger.info(f"🕷️  Scheduled crawl started at {datetime.utcnow()}")


def schedule_archive():
    logger.info(f"📦 Auto-archive task started at {datetime.utcnow()}")


def schedule_signals():
    logger.info(f"📡 Signal digest generation started at {datetime.utcnow()}")


def start_scheduler():
    try:
        crawl_parts = CRAWL_SCHEDULE.split()
        archive_parts = ARCHIVE_SCHEDULE.split()
        signal_parts = SIGNAL_SCHEDULE.split()
        
        scheduler.add_job(
            schedule_crawl,
            CronTrigger(
                minute=int(crawl_parts[0]),
                hour=int(crawl_parts[1]),
                day_of_month=crawl_parts[2] if crawl_parts[2] != '*' else None,
                month=crawl_parts[3] if crawl_parts[3] != '*' else None,
                day_of_week=crawl_parts[4] if crawl_parts[4] != '*' else None,
            ),
            id="crawl_task",
            name="Grant crawl task",
            replace_existing=True,
        )
        
        if not scheduler.running:
            scheduler.start()
            logger.info("✅ Scheduler started successfully")
    except Exception as e:
        logger.error(f"Error starting scheduler: {e}")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler stopped")