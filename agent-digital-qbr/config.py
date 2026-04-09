import os
from pathlib import Path

from dotenv import load_dotenv


ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_PATH)


def get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


API_URL = get_required_env("API_URL")
CSAT_API_URL = get_required_env("CSAT_API_URL")
API_KEY = get_required_env("API_KEY")
TEAM_GPS_CACHE_TTL_SECONDS = int(os.getenv("TEAM_GPS_CACHE_TTL_SECONDS", "300"))
GAMMA_API_KEY = get_required_env("GAMMA_API_KEY")
