"""Daily review, for cron:  python -m app.daily [ar|tr]"""
import sys

from . import ai, db, service

if __name__ == "__main__":
    db.init()
    try:
        print(ai.daily(db.connect(), "tr" if "tr" in sys.argv[1:] else "ar"))
    except service.AppError as e:
        sys.exit(e.ar)
