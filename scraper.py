"""
Job Bot — Playwright Career Page Scraper
Uses a real Chromium browser so JS-rendered pages actually load.

FIRST TIME SETUP (run once):
    pip install playwright requests beautifulsoup4 openpyxl
    playwright install chromium
"""

import sys, re, time, random, sqlite3, logging
from datetime import datetime, timedelta
from pathlib import Path

# ── UTF-8 safe logging (fixes Windows cp1252 errors) ────────────────────────
def _make_logger():
    fmt = logging.Formatter("%(asctime)s  %(levelname)s  %(message)s")
    fh  = logging.FileHandler("job_bot.log", encoding="utf-8")
    fh.setFormatter(fmt)
    try:
        sh = logging.StreamHandler(
            open(sys.stdout.fileno(), mode="w", encoding="utf-8", buffering=1))
    except Exception:
        sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    log = logging.getLogger("job_bot")
    log.setLevel(logging.INFO)
    log.addHandler(fh)
    log.addHandler(sh)
    return log

log = _make_logger()

# ── Job title keywords ───────────────────────────────────────────────────────
JOB_KEYWORDS = [
    "qa analyst", "qa engineer", "qa online tester",
    "quality assurance analyst", "quality assurance engineer",
    "test analyst", "test engineer", "digital test engineer",
    "business analyst", "senior business analyst", "digital business analyst",
    "service analyst", "operations analyst", "supply chain analyst",
    "process analyst", "process improvement analyst", "continuous improvement analyst",
]

# ── Companies: (name, url, css_selector_to_wait_for) ────────────────────────
COMPANIES = [
    ("Amazon UK",            "https://www.amazon.jobs/en/search?base_query=analyst+qa+test&loc_query=United+Kingdom",                        "div.job-tile, li.job-tile"),
    ("IBM UK",               "https://www.ibm.com/uk-en/employment/#?employment=analyst+qa+test",                                            None),
    ("BT Group",             "https://careers.bt.com/search-results?keywords=analyst+test+qa&location=United+Kingdom",                       "li.article"),
    ("Microsoft UK",         "https://jobs.microsoft.com/en-us/search?q=analyst+qa+test&lc=United+Kingdom",                                  "div.ms-List-cell"),
    ("Google UK",            "https://www.google.com/about/careers/applications/jobs/results/?q=analyst+qa&location=United+Kingdom",          "li.lLd3Je"),
    ("Vodafone UK",          "https://careers.vodafone.com/search/?q=analyst+test+qa&locationsearch=United+Kingdom",                         None),
    ("Virgin Media O2",      "https://careers.virginmediao2.co.uk/search/?q=analyst+qa+test",                                                None),
    ("Revolut",              "https://www.revolut.com/careers/",                                                                              None),
    ("Monzo",                "https://monzo.com/careers/",                                                                                    None),
    ("Frontier Developments","https://www.frontier.co.uk/careers",                                                                           None),
    ("Accenture UK",         "https://www.accenture.com/gb-en/careers/jobsearch?jt=analyst+qa+test&ct=United+Kingdom",                       None),
    ("Capgemini UK",         "https://www.capgemini.com/gb-en/careers/job-search/?country=United+Kingdom&search=analyst+qa+test",             "div.job-list"),
    ("Deloitte UK",          "https://apply.deloitte.com/careers/SearchJobs/?523=%5B%22United+Kingdom%22%5D&keyword=analyst+qa+test",         "li.opportunity"),
    ("KPMG UK",              "https://jobs.kpmg.co.uk/search-results?keywords=analyst+qa+test&location=United+Kingdom",                      None),
    ("PwC UK",               "https://jobs.pwc.co.uk/search-results?keywords=analyst+qa+test&location=United+Kingdom",                       None),
    ("EY UK",                "https://careers.ey.com/ey/search/#q=analyst+qa+test&t=Jobs&x2=United+Kingdom",                                None),
    ("Infosys UK",           "https://www.infosys.com/careers/apply-now.html",                                                               None),
    ("TCS UK",               "https://www.tcs.com/careers/global-job-opportunities?keyword=analyst+qa+test&location=United+Kingdom",          None),
    ("Wipro UK",             "https://careers.wipro.com/careers-home/jobs?keywords=analyst+qa+test&location=United+Kingdom",                 "div.job-item"),
    ("HCL Technologies",     "https://www.hcltech.com/careers/global-job-search",                                                            None),
    ("Cognizant UK",         "https://careers.cognizant.com/uki-en/jobs/search-results?keywords=analyst+qa+test",                            "li.job-result"),
    ("HSBC UK",              "https://mycareer.hsbc.com/en_GB/external/SearchJobs?keyword=analyst+qa+test&location=United+Kingdom",           None),
    ("Barclays UK",          "https://search.jobs.barclays/search-jobs?keywords=analyst+qa+test&location=United+Kingdom",                    "li.job-result"),
    ("Lloyds Banking Group", "https://www.lloydsbankinggroup.com/careers/search-jobs.html?keyword=analyst+qa+test",                          None),
    ("NatWest Group",        "https://jobs.natwestgroup.com/search/?q=analyst+qa+test&location=United+Kingdom",                              None),
    ("Standard Chartered",   "https://scb.taleo.net/careersection/external/jobsearch.ftl?lang=en",                                           None),
    ("Deutsche Bank UK",     "https://careers.db.com/professionals/search-roles/#/professional/results?location=United+Kingdom&keyword=analyst", None),
    ("JPMorgan UK",          "https://careers.jpmorgan.com/us/en/jobs?search=analyst+qa+test&location=United+Kingdom",                       None),
    ("Goldman Sachs UK",     "https://www.goldmansachs.com/careers/search.html#q=analyst+qa+test&location=United+Kingdom",                   None),
    ("Citibank UK",          "https://jobs.citi.com/search-jobs/analyst+qa+test/United+Kingdom/287/1/2/",                                    None),
    ("Santander UK",         "https://www.santander.com/en/careers",                                                                         None),
    ("Nationwide",           "https://jobs.nationwide.co.uk/search-results?keywords=analyst+qa+test",                                        None),
    ("Starling Bank",        "https://www.starlingbank.com/careers/",                                                                         None),
    ("Wise",                 "https://www.wise.jobs/search/?q=analyst+qa+test&location=United+Kingdom",                                      None),
    ("Checkout.com",         "https://www.checkout.com/careers",                                                                              None),
    ("NHS Jobs",             "https://www.jobs.nhs.uk/candidate/search/results?keyword=qa+analyst+business+analyst+test+engineer&location=United+Kingdom&distance=200", "li.nhsuk-list-panel__item, article.vacancy"),
    ("BUPA UK",              "https://bupauk.wd3.myworkdayjobs.com/en-US/bupauk_careers/jobs?q=analyst+qa+test",                             "li.css-1q2dra3"),
    ("Spire Healthcare",     "https://spire.wd3.myworkdayjobs.com/en-US/Spire_External/jobs?q=analyst+qa+test",                              "li.css-1q2dra3"),
    ("Nuffield Health",      "https://jobs.nuffieldhealth.com/en/listing/?search-keyword=analyst+qa+test",                                   None),
    ("Sainsbury's",          "https://sainsburys.wd3.myworkdayjobs.com/en-US/sainsburys/jobs?q=analyst+qa+test",                             "li.css-1q2dra3"),
    ("Tesco",                "https://www.tesco-careers.com/search/?q=analyst+qa+test&location=United+Kingdom",                              None),
    ("BAE Systems",          "https://www.baesystems.com/en/careers/careers-in-the-uk",                                                      None),
    ("Rolls-Royce",          "https://careers.rolls-royce.com/jobs/search?q=analyst+qa+test&location=United+Kingdom",                        None),
    ("Civil Service Jobs",   "https://www.civilservicejobs.service.gov.uk/csr/index.cgi?pageaction=searchbykey&search_actlist=keyword&keyword=analyst+qa+test", "div.search-results-job-box"),
    ("SAP UK",               "https://jobs.sap.com/search/?q=analyst+qa+test&locationsearch=United+Kingdom",                                 None),
    ("Blue Yonder UK",       "https://careers.blueyonder.com/global/en/search-results?keywords=analyst+qa+test&location=United+Kingdom",      None),
    ("Manhattan Associates", "https://www.manh.com/company/careers",                                                                         None),
    ("Kinaxis",              "https://www.kinaxis.com/en/careers",                                                                           None),
    ("o9 Solutions",         "https://o9solutions.com/about/careers/",                                                                        None),
    ("Oracle UK",            "https://careers.oracle.com/jobs/#en/sites/jobsearch/jobs?keyword=analyst+qa+test&location=United+Kingdom",      None),
    ("Infor UK",             "https://www.infor.com/about/careers",                                                                          None),
    ("Anaplan",              "https://www.anaplan.com/careers/",                                                                              None),
    ("Coupa Software",       "https://www.coupa.com/company/careers",                                                                        None),
    ("e2open",               "https://www.e2open.com/company/careers/",                                                                       None),

    # ── Consulting / Outsourcing ──────────────────────────────────────────────
    ("PA Consulting",            "https://www.paconsulting.com/careers/",                        None),
    ("Oliver Wyman",             "https://www.oliverwyman.com/careers.html",                     None),
    ("FTI Consulting",           "https://www.fticonsulting.com/careers",                        None),
    ("Roland Berger",            "https://www.rolandberger.com/en/Careers/",                     None),
    ("Alvarez & Marsal",         "https://www.alvarezandmarsal.com/careers",                     None),
    ("Kearney",                  "https://www.kearney.com/careers",                              None),
    ("L.E.K. Consulting",        "https://www.lek.com/careers",                                  None),
    ("Serco",                    "https://www.serco.com/careers",                                None),
    ("Capita",                   "https://www.capita.com/working-at-capita",                     None),
    ("Mitie Group",              "https://careers.mitie.com/",                                   None),
    ("Elixirr International",    "https://www.elixirr.com/en-gb/careers/",                       None),
    ("FRP Advisory",             "https://www.frpadvisory.com/careers/",                         None),
    ("Triad Group",              "https://www.triad.co.uk/careers/",                             None),
    # ── Tech / IT Services ────────────────────────────────────────────────────
    ("Fujitsu UK",               "https://careers.fujitsu.com/global/en/",                       None),
    ("Computacenter",            "https://www.computacenter.com/uk/careers",                     None),
    ("DXC Technology",           "https://careers.dxc.com/global/en/",                           None),
    ("Sage Group",               "https://www.sage.com/en-gb/company/careers/",                  None),
    ("AVEVA",                    "https://www.aveva.com/en/careers/",                            None),
    ("Softcat",                  "https://www.softcat.com/careers",                              None),
    ("Kainos Group",             "https://www.kainos.com/careers",                               None),
    ("Bytes Technology",         "https://www.bytes.co.uk/about/careers",                        None),
    ("CGI UK",                   "https://www.cgi.com/en/careers",                               None),
    ("Atos UK",                  "https://atos.net/en/careers",                                  None),
    ("Sopra Steria",             "https://www.soprasteria.co.uk/careers",                        None),
    ("Version 1",                "https://www.version1.com/careers/",                            None),
    ("Civica",                   "https://www.civica.com/en-gb/careers/",                        None),
    ("AND Digital",              "https://and.digital/join-us/",                                 None),
    ("IRIS Software Group",      "https://www.iris.co.uk/company/careers/",                      None),
    ("Mimecast",                 "https://www.mimecast.com/company/careers/",                    None),
    ("NCC Group",                "https://www.nccgroup.com/uk/careers/",                         None),
    ("GB Group",                 "https://www.gbgplc.com/en/careers/",                           None),
    ("Aptitude Software",        "https://www.aptitudesoftware.com/company/careers/",            None),
    ("K3 Business Technology",   "https://www.k3btg.com/careers/",                               None),
    ("SysGroup",                 "https://www.sysgroup.com/careers",                             None),
    ("Learning Technologies Group","https://ltg.com/careers/",                                  None),
    ("Unisys UK",                "https://www.unisys.com/careers/",                              None),
    ("Concentrix UK",            "https://careers.concentrix.com/",                              None),
    ("Teleperformance UK",       "https://jobs.teleperformance.co.uk/",                          None),
    # ── Finance / Fintech ─────────────────────────────────────────────────────
    ("Experian",                 "https://www.experianplc.com/careers",                          None),
    ("Investec",                 "https://www.investec.com/en_gb/careers.html",                  None),
    ("Rothschild & Co",          "https://www.rothschildandco.com/en/careers/",                  None),
    ("Close Brothers",           "https://www.closebrothers.com/careers",                        None),
    ("Hargreaves Lansdown",      "https://www.hl.co.uk/about-us/careers",                        None),
    ("Virgin Money",             "https://uk.virginmoney.com/careers/",                          None),
    ("Atom Bank",                "https://www.atombank.co.uk/about-us/careers",                  None),
    ("OakNorth Bank",            "https://www.oaknorth.co.uk/resources/careers/",                None),
    ("Worldpay",                 "https://careers.worldpay.com/",                                None),
    ("Finastra",                 "https://www.finastra.com/careers",                             None),
    ("Temenos",                  "https://www.temenos.com/careers/",                             None),
    ("Funding Circle",           "https://www.fundingcircle.com/uk/about-us/careers/",           None),
    ("GoCardless",               "https://gocardless.com/careers/",                              None),
    ("London Stock Exchange Group","https://www.lseg.com/en/careers",                           None),
    ("Nomura International",     "https://www.nomura.com/careers/",                              None),
    ("IG Group",                 "https://www.iggroup.com/careers",                              None),
    ("Vanquis Banking Group",    "https://www.vanquisbank.co.uk/careers/",                       None),
    ("Rathbones Group",          "https://www.rathbones.com/careers",                            None),
    ("Marex Group",              "https://www.marex.com/careers/",                               None),
    ("Ashmore Group",            "https://www.ashmoregroup.com/careers",                         None),
    ("Direct Line Group",        "https://careers.directlinegroup.co.uk/",                       None),
    # ── Engineering / Supply Chain ────────────────────────────────────────────
    ("Arup",                     "https://www.arup.com/careers/",                                None),
    ("Atkins (AtkinsRealis)",    "https://careers.atkinsrealis.com/",                            None),
    ("WSP UK",                   "https://www.wsp.com/en-gb/careers",                            None),
    ("AECOM",                    "https://aecom.com/careers/",                                   None),
    ("Mott MacDonald",           "https://www.mottmac.com/careers",                              None),
    ("Turner & Townsend",        "https://www.turnerandtownsend.com/en/careers/",                None),
    ("Balfour Beatty",           "https://www.balfourbeatty.com/careers",                        None),
    ("Jacobs",                   "https://careers.jacobs.com/",                                  None),
    ("Ramboll UK",               "https://uk.ramboll.com/careers",                               None),
    ("Waterman Group",           "https://www.watermangroup.com/careers",                        None),
    ("Kier Group",               "https://www.kier.co.uk/careers/",                              None),
    ("Ashtead Group",            "https://www.ashtead-group.com/careers/",                       None),
    ("Intertek",                 "https://www.intertek.com/careers/",                            None),
    # ── Logistics / Supply Chain ──────────────────────────────────────────────
    ("DHL UK",                   "https://careers.dhl.com/global/en",                            None),
    ("XPO Logistics",            "https://www.xpo.com/en-gb/careers",                            None),
    ("Wincanton",                "https://www.wincanton.co.uk/careers/",                         None),
    ("Ocado Group",              "https://careers.ocado.com/",                                   None),
    ("Royal Mail Group",         "https://jobs.royalmail.com/",                                  None),
    ("Network Rail",             "https://www.networkrail.co.uk/careers/",                       None),
    ("Transport for London",     "https://jobs.tfl.gov.uk/",                                     None),
    ("DPD UK",                   "https://www.dpd.co.uk/content/about_dpd/careers.jsp",          None),
    ("Mobico Group",             "https://www.mobico.com/careers",                               None),
    # ── Retail / Supply Chain ─────────────────────────────────────────────────
    ("John Lewis Partnership",   "https://www.jlpjobs.com/",                                    None),
    ("Marks & Spencer",          "https://jobs.marksandspencer.com/",                            None),
    ("ASDA",                     "https://www.asda.jobs/",                                       None),
    ("Morrisons",                "https://www.morrisons.jobs/",                                  None),
    # ── Defence / Research ────────────────────────────────────────────────────
    ("QinetiQ",                  "https://www.qinetiq.com/en/careers",                           None),
    ("Thales UK",                "https://www.thalesgroup.com/en/global/jobs",                   None),
    ("Leidos UK",                "https://www.leidos.com/careers",                               None),
    ("Ultra Electronics",        "https://www.ultra.group/careers",                              None),
    # ── Healthcare ────────────────────────────────────────────────────────────
    ("AXA Health UK",            "https://careers.axa.co.uk/",                                   None),
    ("Priory Group",             "https://www.priorygroup.com/working-for-us",                   None),
    ("Practice Plus Group",      "https://practiceplusgroup.com/careers/",                       None),
    # ── FMCG / Ops ───────────────────────────────────────────────────────────
    ("Reckitt Benckiser",        "https://careers.reckitt.com/",                                 None),
    ("Compass Group",            "https://careers.compass-group.co.uk/",                         None),
    # ── Legal ─────────────────────────────────────────────────────────────────
    ("Freshfields",              "https://www.freshfields.com/en-gb/careers/",                   None),
    ("Linklaters",               "https://www.linklaters.com/en/careers",                        None),
    ("Clifford Chance",          "https://www.cliffordchance.com/careers.html",                  None),
    ("Allen & Overy",            "https://www.allenovery.com/en-gb/global/careers",              None),
    ("Hogan Lovells",            "https://careers.hoganlovells.com/",                            None),
    ("Herbert Smith Freehills",  "https://www.herbertsmithfreehills.com/careers",                None),
    ("Norton Rose Fulbright",    "https://www.nortonrosefulbright.com/en-gb/careers",            None),
    ("Pinsent Masons",           "https://www.pinsentmasons.com/careers",                        None),

]

DB_PATH = Path("jobs.db")

# ── Database ──────────────────────────────────────────────────────────────────
def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS seen_jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT UNIQUE, company TEXT, title TEXT, location TEXT,
        url TEXT, salary TEXT, posted_date TEXT, found_date TEXT)""")
    con.commit()
    return con

def is_new(con, job_id):
    return con.execute("SELECT 1 FROM seen_jobs WHERE job_id=?", (job_id,)).fetchone() is None

def save_job(con, job):
    con.execute("""INSERT OR IGNORE INTO seen_jobs
        (job_id,company,title,location,url,salary,posted_date,found_date)
        VALUES (?,?,?,?,?,?,?,?)""",
        (job["job_id"], job["company"], job["title"], job["location"],
         job["url"], job.get("salary",""), job.get("posted_date",""),
         datetime.now().strftime("%Y-%m-%d")))
    con.commit()

# ── Helpers ───────────────────────────────────────────────────────────────────
def title_matches(title):
    return any(kw in title.lower().strip() for kw in JOB_KEYWORDS)

def is_recent(s):
    if not s or not s.strip(): return True
    l = s.lower().strip()
    if any(w in l for w in ["today","just now","hour","minute","yesterday","1 day ago"]): return True
    m = re.search(r"(\d+)\s+days?\s+ago", l)
    if m: return int(m.group(1)) <= 1
    today = datetime.now().date()
    for fmt in ["%Y-%m-%d","%d/%m/%Y","%d %B %Y","%B %d, %Y","%d %b %Y","%b %d, %Y","%d-%m-%Y"]:
        try:
            return datetime.strptime(s.strip(), fmt).date() >= today - timedelta(days=1)
        except ValueError: continue
    return True

def dedupe(jobs):
    seen, out = set(), []
    for j in jobs:
        if j["job_id"] not in seen:
            seen.add(j["job_id"]); out.append(j)
    return out

# ── Browser scraper ───────────────────────────────────────────────────────────
def scrape(page, company, url, wait_sel=None):
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if wait_sel:
            try: page.wait_for_selector(wait_sel, timeout=8000)
            except: pass
        try: page.wait_for_load_state("networkidle", timeout=8000)
        except: pass

        anchors = page.eval_on_selector_all("a[href]", """
            els => els.map(el => ({
                text: el.innerText.trim(),
                href: el.href,
                parent: (el.closest('li,article,div.job,div.vacancy,div.card') || el.parentElement || el).innerText.trim()
            }))
        """)

        jobs = []
        for a in anchors:
            text = (a.get("text") or "").strip()
            if not text or len(text) < 5 or len(text) > 200: continue
            if not title_matches(text): continue
            href = a.get("href","")
            if not href or href.startswith("mailto"): continue
            pt = a.get("parent","")
            sal = re.search(r"£[\d,]+(?:\s*[-\u2013]\s*£[\d,]+)?(?:k|,000)?", pt, re.I)
            dat = re.search(
                r"\b(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
                r"today|yesterday|\d+\s+days?\s+ago|\d+\s+hours?\s+ago|"
                r"\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4})\b",
                pt, re.I)
            jobs.append({
                "job_id":      f"{company}::{text}::{href}",
                "company":     company,
                "title":       text,
                "location":    "UK",
                "url":         href,
                "salary":      sal.group(0) if sal else "",
                "posted_date": dat.group(0) if dat else "",
            })
        return dedupe(jobs)
    except Exception as e:
        log.warning(f"  Error on {company}: {e}")
        return []

# ── Main ──────────────────────────────────────────────────────────────────────
def run():
    from playwright.sync_api import sync_playwright
    log.info("=" * 60)
    log.info(f"Job Bot starting -- {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    con = init_db()
    all_new = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True,
            args=["--no-sandbox","--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            locale="en-GB", viewport={"width":1280,"height":900})
        ctx.set_extra_http_headers({"Accept-Language":"en-GB,en;q=0.9"})
        page = ctx.new_page()

        for company, url, sel in COMPANIES:
            log.info(f"Scraping {company}...")
            jobs = scrape(page, company, url, sel)
            new_c = old_c = 0
            for job in jobs:
                if not is_recent(job.get("posted_date","")): old_c += 1; continue
                if is_new(con, job["job_id"]):
                    save_job(con, job); all_new.append(job); new_c += 1
            log.info(f"  -> {len(jobs)} found, {new_c} new, {old_c} skipped (too old)")
            time.sleep(random.uniform(1.5, 3.0))

        browser.close()

    log.info(f"Total new jobs: {len(all_new)}")
    if all_new:
        from excel_writer import append_to_excel
        append_to_excel(all_new)
        log.info("Written to Jobs_Found.xlsx")
    else:
        log.info("No new jobs -- nothing written to Excel.")
    con.close()
    log.info("Done.")

if __name__ == "__main__":
    run()
