from pydantic_settings import BaseSettings
from pydantic import Field, model_validator
from functools import lru_cache
from typing import Literal
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    # --- App ---
    APP_NAME: str = "Nyra"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = Field(default=False)
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"

    # --- Auth ---
    SECRET_KEY: str = Field(default="", description="JWT signing secret (required)")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 3
    ALGORITHM: str = "HS256"

    @model_validator(mode="after")
    def validate_secret_key(self) -> "Settings":
        if not self.SECRET_KEY or "change-me" in self.SECRET_KEY.lower():
            raise ValueError(
                "SECRET_KEY must be set to a secure random value. "
                "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
            )
        return self

    # --- Database ---
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./nyra.db",
        description="Async SQLAlchemy database URL",
    )

    # --- Redis ---
    REDIS_URL: str = Field(
        default="",
        description="Redis URL for caching and security state (empty = memory-only)",
    )

    # --- Storage ---
    STORAGE_ROOT: str = Field(
        default="./uploads",
        description="Root directory for file uploads",
    )
    TEMP_STORAGE_ROOT: str = Field(
        default="./uploads/temp",
        description="Root directory for temporary files",
    )
    MAX_UPLOAD_SIZE_MB: int = 50

    # --- Background Tasks ---
    MAX_CONCURRENT_TASKS: int = 5

    # --- LiveKit ---
    LIVEKIT_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: str = ""

    # --- Google ---
    GOOGLE_API_KEY: str = ""

    # --- Gmail ---
    GMAIL_USER: str = ""
    GMAIL_APP_PASSWORD: str = ""

    # --- Mem0 ---
    MEM0_API_KEY: str = ""

    # --- CORS ---
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    CORS_ALLOW_HEADERS: list[str] = [
        "Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID",
    ]

    # --- Security ---
    CSRF_SECRET_KEY: str = Field(
        default="",
        description="CSRF token signing key (falls back to SECRET_KEY if empty)",
    )
    TERMINAL_ALLOWED_COMMANDS: list[str] = Field(
        default=["ls", "pwd", "echo", "cat", "wc", "head", "tail", "grep", "find", "date", "whoami", "id"],
        description="Whitelist of allowed terminal commands for the terminal skill",
    )
    TERMINAL_BLOCKED_PATTERNS: list[str] = Field(
        default=[
            "rm -rf", "mkfs", "dd if=", ":(){", "fork bomb",
            "> /dev/", "chmod 777", "wget", "curl", "nc ", "netcat",
            "python -c", "python3 -c", "node -e", "perl -e", "ruby -e",
            "eval(", "exec(", "sudo", "su ", "passwd", "shadow",
            "/etc/passwd", "/etc/shadow", "iptables", "systemctl",
        ],
        description="Patterns to block in terminal commands",
    )
    TERMINAL_TIMEOUT_SECONDS: int = 30
    TERMINAL_MAX_OUTPUT_BYTES: int = 102400


@lru_cache
def get_settings() -> Settings:
    return Settings()
