@echo off
REM ─────────────────────────────────────────────────────────────────
REM  Job Bot — Daily Runner
REM  Run this via Windows Task Scheduler at 8:00 AM every day
REM
REM  SETUP (one time):
REM  1. Open Task Scheduler → Create Basic Task
REM  2. Name: "Job Bot"
REM  3. Trigger: Daily, 8:00 AM
REM  4. Action: Start a Program → Browse to this .bat file
REM  5. Done.
REM ─────────────────────────────────────────────────────────────────

cd /d "%~dp0"

echo [%date% %time%] Job Bot starting... >> runner.log

python scraper.py >> runner.log 2>&1

echo [%date% %time%] Job Bot finished. >> runner.log
echo. >> runner.log
