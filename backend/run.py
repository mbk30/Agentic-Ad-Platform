"""
Entry point: initializes the database (seeding demo campaigns on first
run only, so restarting the server doesn't wipe live state), starts the
background scheduler, and serves the API.

Run with:  python3 run.py
"""

import os
from app.db import DB_PATH, init_db
from app.seed import run as seed_run, backfill as seed_backfill
from app import scheduler
from app.app import app

if __name__ == "__main__":
    first_run = not os.path.exists(DB_PATH)
    init_db()
    if first_run:
        seed_run(fresh=False)
    else:
        seed_backfill()  # repairs an older database in place; no-op once clean
    scheduler.start()
    print(f"Agentic Hyperlocal Ad Activation API -- http://0.0.0.0:5001  (db: {DB_PATH})")
    app.run(host="0.0.0.0", port=5001, debug=False, use_reloader=False)
