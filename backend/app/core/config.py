# Application settings loaded from .env via pydantic-settings (Source: ARCH.md §8/§9, API-CONTRACTS.md §4)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database (DSN scheme must be postgresql+asyncpg)
    DATABASE_URL: str

    # JWT / security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Google OAuth
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str

    # Resend (transactional email)
    RESEND_API_KEY: str
    FROM_EMAIL: str

    # Adzuna job search API (https://developer.adzuna.com) — used to pull country-specific
    # postings (e.g. India). Optional: when either credential is blank the Adzuna scraper
    # simply yields no jobs instead of erroring.
    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""
    # Comma-separated Adzuna country codes to scrape (e.g. "in" for India, "gb", "us").
    ADZUNA_COUNTRIES: str = "in"

    # Company career pages pulled directly via their ATS (Applicant Tracking System) public
    # APIs — keyless. Each value is a comma-separated list of board tokens (the company slug in
    # the careers URL). Add or remove companies here to control which career pages are scraped.
    # Greenhouse:  https://boards-api.greenhouse.io/v1/boards/{token}/jobs
    # Lever:       https://api.lever.co/v0/postings/{token}
    GREENHOUSE_COMPANIES: str = (
        "databricks,okta,highradius,postman,gitlab,twilio,groww,rubrik,airbnb,"
        "elastic,druva,datadog,coinbase,mongodb,cloudflare,stripe,figma"
    )
    LEVER_COMPANIES: str = "spotify,meesho"

    # Big companies whose careers page runs on Workday, as "tenant:datacenter:site" triples.
    # Read all three from a company's Workday careers URL: https://<tenant>.<dc>.myworkdayjobs.com/<site>
    WORKDAY_TENANTS: str = (
        "adobe:wd5:external_experienced,"
        "citi:wd5:2,"
        "mastercard:wd1:CorporateCareers,"
        "salesforce:wd12:External_Career_Site,"
        "nvidia:wd5:NVIDIAExternalCareerSite,"
        "broadcom:wd1:External_Career"
    )

    # Companies on SmartRecruiters (keyless) — the company identifier from the careers URL.
    SMARTRECRUITERS_COMPANIES: str = "Visa,BoschGroup"
    # Companies on Ashby (keyless) — the job-board token from jobs.ashbyhq.com/<token>.
    ASHBY_COMPANIES: str = "openai,ramp,vanta,linear"

    # JSearch (RapidAPI) — aggregates Google for Jobs (LinkedIn/Indeed/Glassdoor/Naukri/etc.).
    # Get a free key at https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch and paste it here.
    # Free tier ≈ 200 requests/month, so JSearch runs on a slow schedule (JSEARCH_INTERVAL_HOURS)
    # and each query in JSEARCH_QUERIES costs one request per run.
    JSEARCH_API_KEY: str = ""
    JSEARCH_QUERIES: str = "software developer jobs in India,fresher jobs in India,data analyst jobs in India"
    JSEARCH_COUNTRY: str = "in"
    JSEARCH_INTERVAL_HOURS: int = 12

    # Frontend / environment
    FRONTEND_URL: str
    ENVIRONMENT: str = "development"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
