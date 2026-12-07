"""Configuration loader for S3D MCP server."""

import logging
import tomllib
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path(__file__).parent.parent.parent.parent / "config.toml"


@dataclass
class DatabaseConfig:
    """Database configuration settings."""

    server: str
    default_database: str
    database_pattern: str
    trusted_connection: bool
    driver: str
    schema_database_pattern: str = "{project}_CDB_SCHEMA"


@dataclass
class LoggingConfig:
    """Logging configuration settings."""

    level: str


@dataclass
class QueriesConfig:
    """SQL queries configuration."""

    line_list: str
    equipment_list: str
    instrument_list: str
    area_list: str
    unit_list: str


@dataclass
class Config:
    """Application configuration."""

    database: DatabaseConfig
    logging: LoggingConfig
    queries: QueriesConfig


def load_config(config_path: Path | None = None) -> Config:
    """Load configuration from TOML file."""
    path = config_path or DEFAULT_CONFIG_PATH

    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    logger.info(f"Loading configuration from {path}")

    with open(path, "rb") as f:
        data = tomllib.load(f)

    db_config = DatabaseConfig(
        server=data["database"]["server"],
        default_database=data["database"]["default_database"],
        database_pattern=data["database"]["database_pattern"],
        trusted_connection=data["database"]["trusted_connection"],
        driver=data["database"]["driver"],
        schema_database_pattern=data["database"].get(
            "schema_database_pattern", "{project}_CDB_SCHEMA"
        ),
    )

    logging_config = LoggingConfig(
        level=data["logging"]["level"],
    )

    queries_config = QueriesConfig(
        line_list=data["queries"]["line_list"],
        equipment_list=data["queries"]["equipment_list"],
        instrument_list=data["queries"]["instrument_list"],
        area_list=data["queries"]["area_list"],
        unit_list=data["queries"]["unit_list"],
    )

    return Config(database=db_config, logging=logging_config, queries=queries_config)
