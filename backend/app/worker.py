"""Persistent database-backed scan worker. Run separately from the API process."""
import time
from sqlalchemy import select
from .config import settings
from .database import SessionLocal
from .models import Scan
from .main import execute_scan


def claim_next_scan() -> int | None:
    db = SessionLocal()
    try:
        # PostgreSQL locks prevent multiple workers from claiming the same queue item.
        scan = db.scalar(select(Scan).where(Scan.status == "queued").order_by(Scan.created_at).with_for_update(skip_locked=True))
        if not scan: return None
        scan.status = "claimed"; db.commit()
        return scan.id
    finally:
        db.close()


def run() -> None:
    while True:
        scan_id = claim_next_scan()
        if scan_id is None:
            time.sleep(settings.worker_poll_seconds)
            continue
        execute_scan(scan_id)


if __name__ == "__main__":
    run()
