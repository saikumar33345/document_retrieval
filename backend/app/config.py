from os import getenv
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", encoding="utf-8-sig")


def database_url() -> str:
    value = getenv("DATABASE_URL", "").strip()
    if not value.startswith("postgresql+psycopg2://"):
        raise RuntimeError("Set DATABASE_URL to a postgresql+psycopg2 URL in backend/.env.")
    return value


def frontend_origins() -> list[str]:
    origins = getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [origin.strip() for origin in origins.split(",") if origin.strip()]
