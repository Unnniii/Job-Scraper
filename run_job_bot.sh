#!/bin/bash
# ─────────────────────────────────────────────────────────────────
# Job Bot — Daily Runner (Mac / Linux)
#
# SETUP (one time):
#   chmod +x run_job_bot.sh
#   crontab -e
#   Add this line (runs every day at 8:00 AM):
#   0 8 * * * /full/path/to/job_bot/run_job_bot.sh >> /full/path/to/job_bot/runner.log 2>&1
# ─────────────────────────────────────────────────────────────────

cd "$(dirname "$0")"
echo "[$(date)] Job Bot starting..."
python3 scraper.py
echo "[$(date)] Job Bot finished."
