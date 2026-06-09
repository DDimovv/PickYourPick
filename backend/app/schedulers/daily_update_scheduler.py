from apscheduler.schedulers.background import BackgroundScheduler

from app.core.mongo_database import create_mongo_indexes, get_mongo_db
from app.importers.opendota_updater import opendota_updater


scheduler = BackgroundScheduler()


def run_scheduled_opendota_update() -> None:
    create_mongo_indexes()

    mongo_db = get_mongo_db()

    opendota_updater.run_daily_update(
        mongo_db=mongo_db,
    )


def start_daily_update_scheduler() -> None:
    if scheduler.running:
        return

    scheduler.add_job(
        run_scheduled_opendota_update,
        trigger="cron",
        hour=3,
        minute=0,
        id="daily_opendota_update",
        replace_existing=True,
    )

    scheduler.start()


def stop_daily_update_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown()