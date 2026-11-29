"""A read-only health and usage summary for admins: what is running, and what has happened in the last day."""
import time
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Activity, Item, User, utcnow
from .security import require_admin

router = APIRouter(prefix="/api/ops", dependencies=[Depends(require_admin)])
STARTED = time.monotonic()


def count(db: Session, *where) -> int:
    return db.scalar(select(func.count()).select_from(Activity).where(*where)) or 0


@router.get("")
def operations(db: Session = Depends(get_db)) -> dict:
    since = utcnow() - timedelta(hours=24)
    try:
        db.execute(text("select 1"))
        database = "ok"
    except Exception:  # the page must still load when the database is the thing that is down
        database = "down"
    return {
        "version": get_settings().APP_VERSION,  # the commit the running image was built from
        "uptime_seconds": int(time.monotonic() - STARTED),
        "database": database,
        "users": db.scalar(select(func.count()).select_from(User)),
        "items": db.scalar(select(func.count()).select_from(Item)),
        "low_stock": db.scalar(select(func.count()).select_from(Item).where(Item.quantity <= Item.reorder_level)),
        "last_24_hours": {
            "sign_ins": count(db, Activity.action == "sign_in", Activity.created_at >= since),
            "failed_sign_ins": count(db, Activity.action == "sign_in_failed", Activity.created_at >= since),
            "active_users": db.scalar(
                select(func.count(func.distinct(Activity.user_id))).where(
                    Activity.action == "sign_in", Activity.created_at >= since
                )
            )
            or 0,
            "stock_movements": count(db, Activity.action.in_(["stock_in", "stock_out"]), Activity.created_at >= since),
        },
    }
