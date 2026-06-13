"""Configuration loading for translator.

Loads `.env` (if present) and exposes a `Config` dataclass with defaults
matching `.env.example`. Import `get_config()` to obtain a singleton-ish
instance built from the current environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the project root (directory containing this file).
PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")


_DEFAULT_MODEL_BY_BACKEND = {
    "openrouter": "qwen/qwen-2.5-72b-instruct",
    "claude": "claude-sonnet-4-6",
}


@dataclass
class Config:
    anthropic_api_key: str | None = field(
        default_factory=lambda: os.getenv("ANTHROPIC_API_KEY")
    )
    analyzer_backend: str = field(
        default_factory=lambda: os.getenv("ANALYZER_BACKEND", "openrouter")
    )
    openrouter_api_key: str | None = field(
        default_factory=lambda: os.getenv("OPENROUTER_API_KEY")
    )
    openrouter_base_url: str = field(
        default_factory=lambda: os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    )
    analyzer_model: str = field(
        default_factory=lambda: os.getenv("ANALYZER_MODEL", "")
    )
    inbox_dir: Path = field(
        default_factory=lambda: Path(os.getenv("INBOX_DIR", "./inbox")).expanduser().resolve()
    )
    whisper_bin: str = field(
        default_factory=lambda: os.getenv("WHISPER_BIN", "whisper-cli")
    )
    whisper_model: Path = field(
        default_factory=lambda: Path(
            os.getenv("WHISPER_MODEL", "./models/ggml-large-v3.bin")
        ).resolve()
    )
    db_path: Path = field(
        default_factory=lambda: Path(os.getenv("DB_PATH", "./data/translator.db")).resolve()
    )
    review_dir: Path = field(
        default_factory=lambda: Path(os.getenv("REVIEW_DIR", "./review")).resolve()
    )

    def __post_init__(self) -> None:
        if not self.analyzer_model:
            self.analyzer_model = _DEFAULT_MODEL_BY_BACKEND.get(
                self.analyzer_backend, "claude-sonnet-4-6"
            )

    def ensure_dirs(self) -> None:
        """Create directories that the app expects to exist."""
        self.inbox_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.review_dir.mkdir(parents=True, exist_ok=True)


def get_config() -> Config:
    """Return a fresh Config built from the current environment."""
    return Config()
