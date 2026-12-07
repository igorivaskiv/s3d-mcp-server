"""Database connection utilities for Smart3D SQL Server."""

import logging
import re
from typing import Any

from sqlalchemy import text

from .config import DatabaseConfig, QueriesConfig
from .connection import build_connection_uri, create_db_engine  # noqa: F401 (re-exported)
from .exceptions import DBConnectionError, ProjectNotFoundError, ReadOnlyQueryError
from .projects import get_known_databases, get_project_registry, get_reports_database

logger = logging.getLogger(__name__)


def get_project_database_name(config: DatabaseConfig, project: str) -> str:
    """Get the reports database name for a Smart3D project (from the site databases)."""
    return get_reports_database(config, project)


def list_projects(config: DatabaseConfig) -> list[str]:
    """List the Smart3D projects whose reports database is on the server."""
    return sorted(p.project for p in get_project_registry(config).values() if p.available)


def list_project_databases(config: DatabaseConfig) -> list[dict]:
    """List all Smart3D projects registered on the server with their databases."""
    registry = get_project_registry(config)
    return [registry[name].to_dict() for name in sorted(registry, key=str.lower)]


def get_line_list(
    config: DatabaseConfig, queries: QueriesConfig, project: str
) -> list[dict]:
    """Get list of all pipeline lines in a Smart3D project.

    Args:
        config: Database configuration
        queries: SQL queries configuration
        project: Smart3D project name

    Returns:
        List of dicts with line information (Area, Unit, PipeSystem, LineName, etc.)
    """
    database = get_project_database_name(config, project)
    engine = create_db_engine(config, database)

    try:
        with engine.connect() as conn:
            result = conn.execute(text(queries.line_list))
            columns = result.keys()
            lines = [dict(zip(columns, row)) for row in result]
            logger.info(f"Found {len(lines)} lines in project {project}")
            return lines
    except Exception as e:
        logger.error(f"Failed to get line list from {project}: {e}")
        raise DBConnectionError(f"Failed to get line list from {project}: {e}") from e


def get_equipment_list(
    config: DatabaseConfig, queries: QueriesConfig, project: str
) -> list[dict]:
    """Get list of all equipment in a Smart3D project.

    Args:
        config: Database configuration
        queries: SQL queries configuration
        project: Smart3D project name

    Returns:
        List of dicts with equipment information (Name, Description, X, Y, Z, etc.)
    """
    database = get_project_database_name(config, project)
    engine = create_db_engine(config, database)

    try:
        with engine.connect() as conn:
            result = conn.execute(text(queries.equipment_list))
            columns = result.keys()
            equipment = [dict(zip(columns, row)) for row in result]
            logger.info(f"Found {len(equipment)} equipment items in project {project}")
            return equipment
    except Exception as e:
        logger.error(f"Failed to get equipment list from {project}: {e}")
        raise DBConnectionError(f"Failed to get equipment list from {project}: {e}") from e


def get_instrument_list(
    config: DatabaseConfig, queries: QueriesConfig, project: str
) -> list[dict]:
    """Get list of all instruments in a Smart3D project.

    Args:
        config: Database configuration
        queries: SQL queries configuration
        project: Smart3D project name

    Returns:
        List of dicts with instrument information (Name, PipeLineName, PipingClassName, NPD, etc.)
    """
    database = get_project_database_name(config, project)
    engine = create_db_engine(config, database)

    try:
        with engine.connect() as conn:
            result = conn.execute(text(queries.instrument_list))
            columns = result.keys()
            instruments = [dict(zip(columns, row)) for row in result]
            logger.info(f"Found {len(instruments)} instruments in project {project}")
            return instruments
    except Exception as e:
        logger.error(f"Failed to get instrument list from {project}: {e}")
        raise DBConnectionError(f"Failed to get instrument list from {project}: {e}") from e


def get_area_list(
    config: DatabaseConfig, queries: QueriesConfig, project: str
) -> list[dict]:
    """Get list of all areas in a Smart3D project.

    Args:
        config: Database configuration
        queries: SQL queries configuration
        project: Smart3D project name

    Returns:
        List of dicts with area information (ItemName)
    """
    database = get_project_database_name(config, project)
    engine = create_db_engine(config, database)

    try:
        with engine.connect() as conn:
            result = conn.execute(text(queries.area_list))
            columns = result.keys()
            areas = [dict(zip(columns, row)) for row in result]
            logger.info(f"Found {len(areas)} areas in project {project}")
            return areas
    except Exception as e:
        logger.error(f"Failed to get area list from {project}: {e}")
        raise DBConnectionError(f"Failed to get area list from {project}: {e}") from e


def get_unit_list(
    config: DatabaseConfig, queries: QueriesConfig, project: str
) -> list[dict]:
    """Get list of all units in a Smart3D project.

    Args:
        config: Database configuration
        queries: SQL queries configuration
        project: Smart3D project name

    Returns:
        List of dicts with unit information (UnitName)
    """
    database = get_project_database_name(config, project)
    engine = create_db_engine(config, database)

    try:
        with engine.connect() as conn:
            result = conn.execute(text(queries.unit_list))
            columns = result.keys()
            units = [dict(zip(columns, row)) for row in result]
            logger.info(f"Found {len(units)} units in project {project}")
            return units
    except Exception as e:
        logger.error(f"Failed to get unit list from {project}: {e}")
        raise DBConnectionError(f"Failed to get unit list from {project}: {e}") from e




# Keywords that indicate a statement which modifies data, schema or server state.
_FORBIDDEN_SQL_KEYWORDS = (
    "INSERT", "UPDATE", "DELETE", "MERGE", "TRUNCATE", "DROP", "ALTER", "CREATE",
    "GRANT", "REVOKE", "DENY", "EXEC", "EXECUTE", "INTO", "BACKUP", "RESTORE",
    "DBCC", "SHUTDOWN", "KILL", "OPENROWSET", "OPENDATASOURCE", "OPENQUERY",
    "BULK", "RECONFIGURE", "USE", "SETUSER", "WAITFOR",
)
_FORBIDDEN_SQL_RE = re.compile(r"\b(" + "|".join(_FORBIDDEN_SQL_KEYWORDS) + r")\b", re.IGNORECASE)
_SQL_STRIP_RE = re.compile(
    r"'(?:[^']|'')*'"  # string literals
    r"|\[[^\]]*\]"  # bracketed identifiers
    r'|"[^"]*"'  # quoted identifiers
    r"|--[^\n]*"  # line comments
    r"|/\*.*?\*/",  # block comments
    re.DOTALL,
)


def validate_read_only_query(query: str) -> None:
    """Ensure a SQL query is a single read-only SELECT statement.

    Raises:
        ReadOnlyQueryError: If the query is empty, has multiple statements,
            does not start with SELECT/WITH, or contains a modifying keyword.
    """
    stripped = _SQL_STRIP_RE.sub(" ", query).strip().rstrip(";").strip()
    if not stripped:
        raise ReadOnlyQueryError("Query is empty")
    if ";" in stripped:
        raise ReadOnlyQueryError("Only a single SQL statement is allowed")
    first_word = stripped.split(None, 1)[0].upper()
    if first_word not in ("SELECT", "WITH"):
        raise ReadOnlyQueryError("Only SELECT (or WITH ... SELECT) queries are allowed")
    match = _FORBIDDEN_SQL_RE.search(stripped)
    if match:
        raise ReadOnlyQueryError(f"Keyword '{match.group(1).upper()}' is not allowed in read-only queries")


def _to_jsonable(value: Any) -> Any:
    """Convert DB values that are not JSON friendly (e.g. binary) to strings."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "0x" + bytes(value).hex().upper()
    return value


def run_sql_query(
    config: DatabaseConfig,
    queries: QueriesConfig,
    database: str,
    query: str,
    max_rows: int = 1000,
) -> dict:
    """Run a free-form read-only SQL query against a Smart3D database.

    Args:
        config: Database configuration
        queries: SQL queries configuration
        database: Name of any database of a project, as listed by list_project_databases
            (reports, model, catalog, schema or site database), e.g. P_24133_RDB
        query: A single SELECT statement
        max_rows: Maximum number of rows to return

    Returns:
        Dict with database, columns, rows (list of dicts), row_count and truncated flag
    """
    validate_read_only_query(query)
    if max_rows < 1:
        raise ValueError("max_rows must be at least 1")

    known = get_known_databases(config)
    if database.lower() not in known:
        raise ProjectNotFoundError(
            f"Database '{database}' is not a Smart3D project database on {config.server}"
        )
    database = known[database.lower()]

    engine = create_db_engine(config, database)
    try:
        with engine.connect() as conn:
            try:
                result = conn.execute(text(query))
                columns = list(result.keys())
                fetched = result.fetchmany(max_rows + 1)
            finally:
                # Never persist anything, even if validation was bypassed somehow.
                conn.rollback()
    except Exception as e:
        logger.error(f"Failed to run query on {database}: {e}")
        raise DBConnectionError(f"Failed to run query on {database}: {e}") from e
    finally:
        engine.dispose()

    truncated = len(fetched) > max_rows
    rows = [
        {col: _to_jsonable(val) for col, val in zip(columns, row)}
        for row in fetched[:max_rows]
    ]
    logger.info(f"Query on {database} returned {len(rows)} rows (truncated={truncated})")
    return {
        "database": database,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
    }
