"""
Job Bot — Direct Career Page Scraper
Scrapes company career pages, deduplicates, and writes new jobs to Excel.
Run daily via Task Scheduler (Windows) or cron (Mac/Linux).
"""

import requests
from bs4 import BeautifulSoup
import sqlite3
import json
import re
import time
import random
from datetime import datetime
from pathlib import Path
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    handlers=[logging.FileHandler("job_bot.log"), logging.StreamHandler()],
)
log = logging.getLogger(__name__)

# ── Your job titles ──────────────────────────────────────────────────────────
JOB_KEYWORDS = [
    "qa analyst",
    "qa engineer",
    "qa online tester",
    "quality assurance analyst",
    "quality assurance engineer",
    "test analyst",
    "test engineer",
    "digital test engineer",
    "business analyst",
    "senior business analyst",
    "digital business analyst",
    "service analyst",
    "operations analyst",
    "supply chain analyst",
    "process analyst",
    "process improvement analyst",
    "continuous improvement analyst",
]

# ── Company career pages ─────────────────────────────────────────────────────
# Each entry: (company_name, careers_url, scrape_strategy)
# Strategies: "greenhouse", "lever", "workday", "smartrecruiters", "taleo",
#             "successfactors", "icims", "nhs", "civil_service", "generic"
COMPANIES = [
    # ── Big Tech ──────────────────────────────────────────────────────────────
    ("Amazon UK",           "https://www.amazon.jobs/en/search?base_query=analyst+qa+test&loc_query=United+Kingdom", "amazon"),
    ("IBM UK",              "https://www.ibm.com/uk-en/employment/#?employment=analyst+qa+test&country=United+Kingdom", "generic"),
    ("BT Group",            "https://careers.bt.com/search-results?keywords=analyst+test+qa&location=United+Kingdom", "generic"),
    ("Microsoft UK",        "https://jobs.microsoft.com/en-us/search?q=analyst+qa+test&lc=United+Kingdom", "microsoft"),
    ("Google UK",           "https://careers.google.com/jobs/results/?q=analyst+qa&location=United+Kingdom", "google"),
    ("Vodafone UK",         "https://careers.vodafone.com/search/?q=analyst+test+qa&locationsearch=United+Kingdom", "generic"),
    ("Virgin Media O2",     "https://careers.virginmediao2.co.uk/search/?q=analyst+qa+test&locationsearch=United+Kingdom", "generic"),
    ("Revolut",             "https://www.revolut.com/careers/#open-positions", "generic"),
    ("Monzo",               "https://monzo.com/careers/", "generic"),
    ("Frontier Developments","https://www.frontier.co.uk/frontier/careers", "generic"),

    # ── Consulting ────────────────────────────────────────────────────────────
    ("Accenture UK",        "https://www.accenture.com/gb-en/careers/jobsearch?jt=analyst+qa+test&ct=United+Kingdom", "generic"),
    ("Capgemini UK",        "https://www.capgemini.com/gb-en/careers/job-search/?country=United+Kingdom&search=analyst+qa+test", "generic"),
    ("Deloitte UK",         "https://apply.deloitte.com/careers/SearchJobs/?523=%5B%22United+Kingdom%22%5D&523_format=912&524=&524_format=913&listFilterMode=1&jobOffset=0&keyword=analyst+qa+test", "generic"),
    ("KPMG UK",             "https://jobs.kpmg.co.uk/search-results?keywords=analyst+qa+test&location=United+Kingdom", "generic"),
    ("PwC UK",              "https://jobs.pwc.co.uk/search-results?keywords=analyst+qa+test&location=United+Kingdom", "generic"),
    ("EY UK",               "https://careers.ey.com/ey/search/#q=analyst+qa+test&t=Jobs&x2=United+Kingdom", "generic"),

    # ── IT Services ───────────────────────────────────────────────────────────
    ("Infosys UK",          "https://www.infosys.com/careers/apply-now.html", "generic"),
    ("TCS UK",              "https://ibegin.tcs.com/iBegin/faces/JobSearch?country=United+Kingdom&keyword=analyst+qa+test", "generic"),
    ("Wipro UK",            "https://careers.wipro.com/careers-home/jobs?keywords=analyst+qa+test&location=United+Kingdom", "generic"),
    ("HCL Technologies",    "https://www.hcltech.com/careers/job-search?keyword=analyst+qa+test&location=United+Kingdom", "generic"),
    ("Cognizant UK",        "https://careers.cognizant.com/global/en/search-results?keywords=analyst+qa+test&location=United+Kingdom", "generic"),

    # ── Finance ───────────────────────────────────────────────────────────────
    ("HSBC UK",             "https://mycareer.hsbc.com/en_GB/external/SearchJobs?1816=%5B%22United+Kingdom%22%5D&1816_format=6020&523=%5B%22analyst+qa+test%22%5D&523_format=6021&listFilterMode=1", "generic"),
    ("Barclays UK",         "https://search.jobs.barclays/search-jobs/analyst+qa+test/United+Kingdom/22545/1/2/6252001/51x5-0x12/0/0/50/2", "generic"),
    ("Lloyds Banking Group","https://jobs.lloydsbankinggrouptalent.com/jobs/search/?query=analyst+qa+test&location=United+Kingdom", "generic"),
    ("NatWest Group",       "https://jobs.natwestgroup.com/jobs/search/?q=analyst+qa+test&l=United+Kingdom", "generic"),

    # ── NHS & Health ──────────────────────────────────────────────────────────
    ("NHS Jobs",            "https://www.jobs.nhs.uk/candidate/search/results?keyword=qa+analyst+business+analyst+test+engineer&location=United+Kingdom&distance=200&language=en", "nhs"),
    ("BUPA UK",             "https://bupauk.wd3.myworkdayjobs.com/bupauk_careers/jobs/search/?q=analyst+qa+test", "workday"),
    ("Spire Healthcare",    "https://spire.wd3.myworkdayjobs.com/en-US/spirecareers/jobs/search/?q=analyst+qa+test", "workday"),
    ("Nuffield Health",     "https://jobs.nuffieldhealth.com/en/listing/?search-keyword=analyst+qa+test", "generic"),

    # ── Retail / Ops ──────────────────────────────────────────────────────────
    ("Sainsbury's",         "https://sainsburys.wd3.myworkdayjobs.com/sainsburys/jobs/search/?q=analyst+qa+test", "workday"),
    ("Tesco",               "https://www.tesco-careers.com/search/?q=analyst+qa+test&location=United+Kingdom", "generic"),

    # ── Defence / Engineering ─────────────────────────────────────────────────
    ("BAE Systems",         "https://www.baesystems.com/en/careers/careers-in-the-uk?keyword=analyst+qa+test&location=United+Kingdom", "generic"),
    ("Rolls-Royce",         "https://careers.rolls-royce.com/jobs/search?q=analyst+qa+test&location=United+Kingdom", "generic"),

    # ── Civil Service Digital ─────────────────────────────────────────────────
    ("Civil Service Jobs",  "https://www.civilservicejobs.service.gov.uk/csr/index.cgi?SID=&pageaction=searchbykey&search_actlist=keyword&keyword=analyst+qa+test&button_submit.x=0&button_submit.y=0&LANGUAGES=1", "civil_service"),
]


DB_PATH = Path("jobs.db")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-GB,en;q=0.9",
}


# ── Database ─────────────────────────────────────────────────────────────────

def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS seen_jobs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id      TEXT UNIQUE,
            company     TEXT,
            title       TEXT,
            location    TEXT,
            url         TEXT,
            salary      TEXT,
            posted_date TEXT,
            found_date  TEXT
        )
    """)
    con.commit()
    return con


def is_new(con, job_id: str) -> bool:
    row = con.execute("SELECT 1 FROM seen_jobs WHERE job_id=?", (job_id,)).fetchone()
    return row is None


def save_job(con, job: dict):
    con.execute("""
        INSERT OR IGNORE INTO seen_jobs
            (job_id, company, title, location, url, salary, posted_date, found_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        job["job_id"], job["company"], job["title"], job["location"],
        job["url"], job.get("salary", ""), job.get("posted_date", ""),
        datetime.now().strftime("%Y-%m-%d"),
    ))
    con.commit()


# ── Keyword match ─────────────────────────────────────────────────────────────

def title_matches(title: str) -> bool:
    title_lower = title.lower()
    return any(kw in title_lower for kw in JOB_KEYWORDS)


# ── Generic scraper ───────────────────────────────────────────────────────────

def fetch_page(url: str) -> BeautifulSoup | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        r.raise_for_status()
        return BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        log.warning(f"Failed to fetch {url}: {e}")
        return None


def scrape_generic(company: str, url: str) -> list[dict]:
    """
    Fallback scraper — looks for common job listing patterns:
    <a> tags whose text matches job keywords, job card divs, etc.
    """
    soup = fetch_page(url)
    if not soup:
        return []

    jobs = []
    # Try common patterns: anchors with job-like text
    for a in soup.find_all("a", href=True):
        text = a.get_text(strip=True)
        if not text or len(text) < 5 or len(text) > 200:
            continue
        if not title_matches(text):
            continue
        href = a["href"]
        if not href.startswith("http"):
            from urllib.parse import urljoin
            href = urljoin(url, href)
        job_id = f"{company}::{text}::{href}"
        jobs.append({
            "job_id":      job_id,
            "company":     company,
            "title":       text,
            "location":    "UK",
            "url":         href,
            "salary":      extract_salary(a),
            "posted_date": "",
        })
    return deduplicate_local(jobs)


def extract_salary(tag) -> str:
    """Try to find a salary near a job title tag."""
    parent = tag.find_parent()
    if not parent:
        return ""
    text = parent.get_text(" ", strip=True)
    m = re.search(r"£[\d,]+\s*[-–]\s*£[\d,]+|£[\d,]+(?:k|,000)?", text, re.I)
    return m.group(0) if m else ""


def deduplicate_local(jobs: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for j in jobs:
        if j["job_id"] not in seen:
            seen.add(j["job_id"])
            unique.append(j)
    return unique


# ── NHS Jobs scraper ──────────────────────────────────────────────────────────

def scrape_nhs(company: str, url: str) -> list[dict]:
    soup = fetch_page(url)
    if not soup:
        return []
    jobs = []
    for card in soup.select("li.nhsuk-list-panel__item, article.vacancy, div.vacancy-details, .nhsuk-card"):
        title_el = card.select_one("h2 a, h3 a, .vacancy-title a, a[href*='/candidate/']")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        if not title_matches(title):
            continue
        href = title_el.get("href", "")
        if href and not href.startswith("http"):
            href = "https://www.jobs.nhs.uk" + href
        loc_el = card.select_one(".location, .nhsuk-body-s, span.location")
        location = loc_el.get_text(strip=True) if loc_el else "UK"
        sal_el = card.select_one(".salary, .pay-range")
        salary = sal_el.get_text(strip=True) if sal_el else ""
        date_el = card.select_one(".closing-date, time, .date")
        posted = date_el.get_text(strip=True) if date_el else ""
        job_id = f"NHS::{title}::{href}"
        jobs.append({
            "job_id":      job_id,
            "company":     "NHS",
            "title":       title,
            "location":    location,
            "url":         href,
            "salary":      salary,
            "posted_date": posted,
        })
    return deduplicate_local(jobs)


# ── Civil Service scraper ─────────────────────────────────────────────────────

def scrape_civil_service(company: str, url: str) -> list[dict]:
    soup = fetch_page(url)
    if not soup:
        return []
    jobs = []
    for row in soup.select("div.search-results-job-box, li.search-result, .vacancy"):
        title_el = row.select_one("a.job-title, h3 a, h2 a, a")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        if not title_matches(title):
            continue
        href = title_el.get("href", "")
        if href and not href.startswith("http"):
            href = "https://www.civilservicejobs.service.gov.uk" + href
        loc_el = row.select_one(".location, .department")
        location = loc_el.get_text(strip=True) if loc_el else "UK"
        sal_el = row.select_one(".salary, .pay")
        salary = sal_el.get_text(strip=True) if sal_el else ""
        job_id = f"CivilService::{title}::{href}"
        jobs.append({
            "job_id":      job_id,
            "company":     "Civil Service",
            "title":       title,
            "location":    location,
            "url":         href,
            "salary":      salary,
            "posted_date": "",
        })
    return deduplicate_local(jobs)


# ── Workday scraper ───────────────────────────────────────────────────────────

def scrape_workday(company: str, url: str) -> list[dict]:
    """
    Workday uses a JSON API — extract base URL and call the API endpoint.
    """
    # Convert /jobs/ page URL to API endpoint
    base = re.sub(r"/jobs/.*", "", url)
    api_url = base + "/jobs/5/refreshFacet?target=JOB_SEGMENTS_DISPLAY_FACET"
    # Simpler: use the search endpoint
    search_url = re.sub(r"/jobs/search.*", "/jobs/search?phaseCode=", url)
    # Fall back to generic
    return scrape_generic(company, url)


# ── Amazon scraper ────────────────────────────────────────────────────────────

def scrape_amazon(company: str, url: str) -> list[dict]:
    soup = fetch_page(url)
    if not soup:
        return []
    jobs = []
    for card in soup.select("div.job-tile, li.job-tile"):
        title_el = card.select_one("h3.job-title a, a.job-title")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        if not title_matches(title):
            continue
        href = title_el.get("href", "")
        if href and not href.startswith("http"):
            href = "https://www.amazon.jobs" + href
        loc_el = card.select_one(".location-icon+span, .job-location")
        location = loc_el.get_text(strip=True) if loc_el else "UK"
        job_id = f"Amazon::{title}::{href}"
        jobs.append({
            "job_id":      job_id,
            "company":     "Amazon UK",
            "title":       title,
            "location":    location,
            "url":         href,
            "salary":      "",
            "posted_date": "",
        })
    return deduplicate_local(jobs)


# ── Google scraper ────────────────────────────────────────────────────────────

def scrape_google(company: str, url: str) -> list[dict]:
    # Google Careers uses a JS-rendered SPA — fall back to generic
    # For proper results, use their Jobs API or scrape with a browser
    return scrape_generic(company, url)


# ── Microsoft scraper ─────────────────────────────────────────────────────────

def scrape_microsoft(company: str, url: str) -> list[dict]:
    return scrape_generic(company, url)


# ── Strategy router ───────────────────────────────────────────────────────────

STRATEGY_MAP = {
    "amazon":        scrape_amazon,
    "google":        scrape_google,
    "microsoft":     scrape_microsoft,
    "workday":       scrape_workday,
    "nhs":           scrape_nhs,
    "civil_service": scrape_civil_service,
    "generic":       scrape_generic,
}


# ── Main run ──────────────────────────────────────────────────────────────────

def run():
    log.info("=" * 60)
    log.info(f"Job Bot starting — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    con = init_db()
    all_new_jobs = []

    for company, url, strategy in COMPANIES:
        log.info(f"Scraping {company} ({strategy})…")
        scrape_fn = STRATEGY_MAP.get(strategy, scrape_generic)
        try:
            jobs = scrape_fn(company, url)
        except Exception as e:
            log.error(f"Error scraping {company}: {e}")
            jobs = []

        new_for_company = 0
        for job in jobs:
            if is_new(con, job["job_id"]):
                save_job(con, job)
                all_new_jobs.append(job)
                new_for_company += 1

        log.info(f"  → {len(jobs)} found, {new_for_company} new")
        time.sleep(random.uniform(1.5, 3.5))  # polite delay

    log.info(f"Total new jobs today: {len(all_new_jobs)}")
    if all_new_jobs:
        from excel_writer import append_to_excel
        append_to_excel(all_new_jobs)
    else:
        log.info("No new jobs found — nothing written to Excel.")

    con.close()
    log.info("Done.")


if __name__ == "__main__":
    run()
