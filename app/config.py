from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    database_url: str
    aws_region: str = "us-east-1"
    s3_bucket: str
    bedrock_model_id: str = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"

    gmail_credentials_file: Path = BASE_DIR / "secrets/credentials.json"
    gmail_token_file: Path = BASE_DIR / "secrets/token.json"
    gmail_query: str = "has:attachment filename:pdf -from:me"
    gmail_lookback_days: int = 30
    gmail_max_messages: int = 100

    match_window_days: int = 30      # only this much purchase history goes to the LLM
    amount_tolerance_pct: float = 2.0
    max_candidates: int = 40
    max_pages: int = 3               # pages rendered / sent to the LLM
    auto_approve_min_confidence: float = 0.8   # bulk "process all": min AI confidence to auto-approve (0 = off)
    company_name: str = "Our Company"


settings = Settings()