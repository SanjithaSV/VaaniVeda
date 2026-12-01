import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = BASE_DIR / ".env"

# Explicitly load backend/.env into environment variables via python-dotenv
# (existing OS environment variables take precedence when override=False)
load_dotenv(dotenv_path=ENV_FILE_PATH, override=False)

_PLACEHOLDER_PREFIXES = ("your_", "replace_", "changeme", "paste_", "sk-xxx", "<your")


def is_api_key_set(value: str | None) -> bool:
    """Returns True only if a non-empty, non-placeholder API key is present."""
    if not value:
        return False
    cleaned = value.strip()
    if len(cleaned) < 8:
        return False
    lower = cleaned.lower()
    return not any(lower.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VaaniVeda Ambient Clinical Scribe"
    app_env: str = "development"
    database_url: str = f"sqlite:///{(BASE_DIR / 'vaaniveda.db').as_posix()}"
    audio_storage_dir: str = str(BASE_DIR / "storage" / "audio")
    max_audio_size_mb: int = 50
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Speech-to-Text configuration
    stt_provider: str = "auto"  # auto | faster_whisper | openai_whisper | indic_whisper | none
    whisper_model_size: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_batch_size: int = 8
    indic_whisper_model_id: str = "ai4bharat/indicwav2vec-hindi"

    # LLM configuration: auto | gemini | openai | groq | ollama | local_nlp
    llm_provider: str = "auto"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def audio_dir_path(self) -> Path:
        p = Path(self.audio_storage_dir)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def get_secret_values(self) -> List[str]:
        """Returns configured secret values strictly for internal redaction (never log or expose)."""
        candidates = [
            self.gemini_api_key,
            self.openai_api_key,
            self.groq_api_key,
            os.getenv("GEMINI_API_KEY", ""),
            os.getenv("OPENAI_API_KEY", ""),
            os.getenv("GROQ_API_KEY", ""),
        ]
        return [c.strip() for c in candidates if c and len(c.strip()) >= 8]


settings = Settings()
