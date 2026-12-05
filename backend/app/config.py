from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT / ".env.example", ROOT / ".env.local", ROOT / ".env.services"), extra="ignore"
    )
    database_url: str
    dealpilot_live_database_url: str = ""
    dealpilot_transaction_pool_port: int | None = None
    supabase_url: str
    supabase_publishable_key: str
    groq_api_key: str = ""
    groq_primary_model: str
    groq_reasoning_model: str
    groq_light_model: str
    deepgram_api_key: str = ""
    deepgram_tts_enabled: bool = False
    telegram_followup_delivery: bool = False
    deepgram_tts_model: str = "flux-sravani-te"
    deepgram_tts_english_model: str = "aura-2-thalia-en"
    deepgram_stt_model: str = "nova-3"
    telegram_voice_language: Literal["te", "en-IN", "multi"] = "te"
    telegram_customer_bot_token: str = ""
    telegram_owner_bot_token: str = ""
    telegram_owner_user_id: str = ""
    waha_webhook_hmac_secret: str = ""
    waha_connected: bool = False
    calendar_enabled: bool = False
    google_calendar_id: str = ""
    google_oauth_token_file: str = ".secrets/google-token.json"
    razorpay_test_enabled: bool = False
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    waha_base_url: str = "http://localhost:3001"
    waha_api_key: str = ""
    celery_broker_url: str = ""
    redis_url: str = ""
    business_code: str = "GODAVARI_EVENTS"


@lru_cache
def settings():
    return Settings()
