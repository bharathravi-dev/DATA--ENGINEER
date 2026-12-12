"""Configuration: load a JSON file, apply environment-variable overrides, return a typed object."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


class ConfigError(Exception):
    """Raised when the configuration is missing or invalid."""


@dataclass(frozen=True)
class PipelineConfig:
    orders_path: Path
    customers_path: Path
    db_path: Path
    rejects_path: Path
    summary_path: Path
    reject_threshold: float = 0.05
    valid_statuses: tuple = ("DELIVERED", "SHIPPED", "CANCELLED", "PENDING")
    date_formats: tuple = ("%Y-%m-%d",)
    log_level: str = "INFO"
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str | Path, env: dict | None = None) -> "PipelineConfig":
        """Read the config file. Relative paths are resolved against the config file's folder.

        Environment variables override file values:
          ETL_LOG_LEVEL, ETL_REJECT_THRESHOLD, ETL_DB_PATH
        """
        env = os.environ if env is None else env
        path = Path(path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as e:
            raise ConfigError(f"config file not found: {path}") from e
        except json.JSONDecodeError as e:
            raise ConfigError(f"config file is not valid JSON: {path} ({e})") from e

        if "ETL_LOG_LEVEL" in env:
            raw["log_level"] = env["ETL_LOG_LEVEL"]
        if "ETL_REJECT_THRESHOLD" in env:
            raw["reject_threshold"] = float(env["ETL_REJECT_THRESHOLD"])
        if "ETL_DB_PATH" in env:
            raw["db_path"] = env["ETL_DB_PATH"]

        required = ["orders_path", "customers_path", "db_path", "rejects_path", "summary_path"]
        missing = [k for k in required if k not in raw]
        if missing:
            raise ConfigError(f"config is missing required keys: {missing}")

        base = path.parent
        known = {f for f in cls.__dataclass_fields__ if f != "extra"}
        unknown = {k: v for k, v in raw.items() if k not in known}
        if unknown:
            raise ConfigError(f"unknown config keys (typo?): {sorted(unknown)}")

        threshold = float(raw.get("reject_threshold", 0.05))
        if not 0 <= threshold <= 1:
            raise ConfigError(f"reject_threshold must be between 0 and 1, got {threshold}")

        return cls(
            orders_path=(base / raw["orders_path"]).resolve(),
            customers_path=(base / raw["customers_path"]).resolve(),
            db_path=(base / raw["db_path"]).resolve(),
            rejects_path=(base / raw["rejects_path"]).resolve(),
            summary_path=(base / raw["summary_path"]).resolve(),
            reject_threshold=threshold,
            valid_statuses=tuple(s.upper() for s in raw.get("valid_statuses", cls.valid_statuses)),
            date_formats=tuple(raw.get("date_formats", cls.date_formats)),
            log_level=str(raw.get("log_level", "INFO")).upper(),
        )
