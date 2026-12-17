"""Environment configuration, loaded from ``.env`` at import time."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TOKEN: str = os.environ["DISCORD_BOT_TOKEN"]

MYSQL: dict[str, str | int] = {
    "host": os.environ["MYSQL_HOST"],
    "port": int(os.environ["MYSQL_PORT"]),
    "user": os.environ["MYSQL_USER"],
    "password": os.environ["MYSQL_PASSWORD"],
    "db": os.environ["MYSQL_DATABASE"],
}

TABLE_PREFIX: str = os.environ.get("WISP_TABLE_PREFIX", "wisp_")


def _optional(name: str) -> str | None:
    """Return an environment setting, or None if it is unset or empty."""
    return os.environ.get(name) or None


GOOGLE_API_KEY: str | None = _optional("GOOGLE_API_KEY")
GOOGLE_CHAT_MODEL: str | None = _optional("GOOGLE_CHAT_MODEL")
GOOGLE_FALLBACK_MODEL: str | None = _optional("GOOGLE_FALLBACK_MODEL")
GOOGLE_VISION_MODEL: str = _optional("GOOGLE_VISION_MODEL") or "gemini-3.6-flash"
GOOGLE_EMBEDDING_MODEL: str = (
    _optional("GOOGLE_EMBEDDING_MODEL") or "gemini-embedding-2"
)
GROQ_API_KEY: str | None = _optional("GROQ_API_KEY")
GROQ_MODEL: str | None = _optional("GROQ_MODEL")
OPENROUTER_API_KEY: str | None = _optional("OPENROUTER_API_KEY")
OPENROUTER_MODEL: str | None = _optional("OPENROUTER_MODEL")
ELECTRONHUB_API_KEY: str | None = _optional("ELECTRONHUB_API_KEY")
ELECTRONHUB_MODEL: str | None = _optional("ELECTRONHUB_MODEL")


def _models(name: str, default: str) -> tuple[str, ...]:
    """Return a comma-separated list of model names, or the default list.

    "none" turns the list off.
    """
    raw = _optional(name) or default
    if raw.strip().lower() == "none":
        return ()
    return tuple(model.strip() for model in raw.split(",") if model.strip())


# Each free model has its own daily allowance, so more models means more
# replies a day. These only take effect when the provider's key is set.
GROQ_EXTRA_MODELS: tuple[str, ...] = _models(
    "GROQ_EXTRA_MODELS",
    "qwen/qwen3.8-27b,openai/gpt-oss-120b,openai/gpt-oss-20b",
)
GOOGLE_EXTRA_MODELS: tuple[str, ...] = _models(
    "GOOGLE_EXTRA_MODELS", "gemini-2.5-flash,gemini-2.5-flash-lite"
)
NVIDIA_API_KEY: str | None = _optional("NVIDIA_API_KEY")
NVIDIA_MODEL: str = _optional("NVIDIA_MODEL") or "meta/llama-3.3-70b-instruct"
SAMBANOVA_API_KEY: str | None = _optional("SAMBANOVA_API_KEY")
SAMBANOVA_MODELS: tuple[str, ...] = _models(
    "SAMBANOVA_MODELS", "gemma-4-31B-it,gpt-oss-120b"
)
CF_IMAGE_WORKER_URL: str | None = _optional("CF_IMAGE_WORKER_URL")
MEMORY_PATH: str = _optional("WISP_MEMORY_PATH") or str(
    Path(__file__).parent / "data" / "memory"
)
