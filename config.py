import os
from urllib.parse import urlparse, urlunparse
from dotenv import load_dotenv

load_dotenv()


class Config:
    # ----------------- SECRET KEY -----------------
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-key-change-in-production")

    # ----------------- DATABASE CONFIGURATION -----------------
    database_url = os.getenv("DATABASE_URL")

    if database_url:
        # 1️⃣ Fix old postgres scheme
        if database_url.startswith("postgres://"):
            database_url = database_url.replace(
                "postgres://", "postgresql+psycopg://", 1
            )

        # 2️⃣ Ensure psycopg v3 driver is used
        if database_url.startswith("postgresql://"):
            database_url = database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )

        # 3️⃣ Ensure SSL for Supabase
        if "supabase.co" in database_url:
            parsed = urlparse(database_url)

            query = parsed.query
            if "sslmode=" not in query:
                query = f"{query}&sslmode=require" if query else "sslmode=require"

            database_url = urlunparse((
                parsed.scheme,
                parsed.netloc,
                parsed.path,
                parsed.params,
                query,
                parsed.fragment
            ))

    # ✅ Final SQLAlchemy DB URI
    SQLALCHEMY_DATABASE_URI = database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ----------------- SQLALCHEMY ENGINE OPTIONS -----------------
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": 5,
        "max_overflow": 10,
    }

    # ----------------- EMAIL CONFIGURATION -----------------
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() in ("true", "1", "yes")
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER")

    # ----------------- ADMIN -----------------
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")

    # ----------------- CACHE -----------------
    CACHE_TYPE = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT = 300

    # ----------------- SUPABASE (OPTIONAL) -----------------
    SUPABASE_URL = os.getenv(
        "SUPABASE_URL", "https://xavwsbdwaztchqakfiyc.supabase.co"
    )
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")
