"""SQL Server connection helpers."""

import logging
import urllib.parse

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import DatabaseConfig
from .exceptions import DBConnectionError

logger = logging.getLogger(__name__)


def build_connection_uri(config: DatabaseConfig, database: str) -> str:
    """Build SQL Server connection URI from config."""
    trusted = "yes" if config.trusted_connection else "no"
    odbc_str = (
        f"DRIVER={{{config.driver}}};"
        f"SERVER={config.server};"
        f"DATABASE={database};"
        f"Trusted_Connection={trusted};"
    )
    return "mssql+pyodbc:///?odbc_connect=" + urllib.parse.quote_plus(odbc_str)


def create_db_engine(config: DatabaseConfig, database: str) -> Engine:
    """Create SQLAlchemy engine for SQL Server connection."""
    try:
        connection_uri = build_connection_uri(config, database)
        engine = create_engine(connection_uri, use_setinputsizes=False)
        logger.info(f"Created database engine for {config.server}/{database}")
        return engine
    except Exception as e:
        logger.error(f"Failed to create database engine: {e}")
        raise DBConnectionError(f"Failed to connect to {config.server}/{database}: {e}") from e


def fetch_rows(
    config: DatabaseConfig, database: str, sql: str, params: dict | None = None
) -> list[dict]:
    """Run a read-only query and return all rows as dicts (transaction rolled back)."""
    engine = create_db_engine(config, database)
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql), params or {})
            columns = list(result.keys())
            rows = [dict(zip(columns, row)) for row in result]
            conn.rollback()
            return rows
    finally:
        engine.dispose()
