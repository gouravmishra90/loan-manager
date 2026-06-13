"""
Configuration loader for the Loan Management System backend.

Priority (highest to lowest):
  1. Environment variables
  2. config.yaml (project root)
  3. Hard-coded defaults

Usage:
    from backend.config import settings
    print(settings.DATABASE_URL)
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List

# Try to import PyYAML — it's optional; fall back gracefully if not installed
try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_CONFIG_FILE = _PROJECT_ROOT / "config.yaml"


def _load_yaml() -> dict:
    """Load config.yaml from the project root if it exists and PyYAML is available."""
    if _YAML_AVAILABLE and _CONFIG_FILE.exists():
        with _CONFIG_FILE.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return data
    return {}


def _get(key: str, yaml_data: dict, default):
    """
    Resolve a config value using priority: env var > yaml > default.
    Handles type coercion for int/bool/list.
    """
    # 1. Environment variable (always a string)
    env_val = os.getenv(key)
    if env_val is not None:
        if isinstance(default, bool):
            return env_val.lower() in ("true", "1", "yes")
        if isinstance(default, int):
            return int(env_val)
        if isinstance(default, list):
            return [s.strip() for s in env_val.split(",")]
        return env_val

    # 2. YAML config file
    yaml_val = yaml_data.get(key)
    if yaml_val is not None:
        return yaml_val

    # 3. Default
    return default


@dataclass
class Settings:
    DATABASE_URL: str
    JWT_SECRET: str
    JWT_EXPIRE_HOURS: int
    RATE_LIMIT_PER_MIN: int
    PORT: int
    DEBUG: bool
    CORS_ORIGINS: List[str]

    def __init__(self):
        yaml_data = _load_yaml()
        self.DATABASE_URL       = _get("DATABASE_URL",       yaml_data, "sqlite:///./loan_management.db")
        self.JWT_SECRET         = _get("JWT_SECRET",         yaml_data, "change-me-in-production")
        self.JWT_EXPIRE_HOURS   = _get("JWT_EXPIRE_HOURS",   yaml_data, 8)
        self.RATE_LIMIT_PER_MIN = _get("RATE_LIMIT_PER_MIN", yaml_data, 100)
        self.PORT               = _get("PORT",               yaml_data, 8000)
        self.DEBUG              = _get("DEBUG",              yaml_data, False)
        self.CORS_ORIGINS       = _get("CORS_ORIGINS",       yaml_data,
                                       ["http://localhost:3000", "http://localhost:8000"])


# Module-level singleton — imported by all other backend modules
settings = Settings()
