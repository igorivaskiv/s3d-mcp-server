"""Database connection utilities for Smart3D SQL Server."""

import logging
import urllib.parse

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import DatabaseConfig, QueriesConfig
from .exceptions import DBConnectionError, ProjectNotFoundError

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


def get_project_database_name(config: DatabaseConfig, project: str) -> str:
    """Get the database name for a Smart3D project."""
    return config.database_pattern.format(project=project)


def list_projects(config: DatabaseConfig, queries: QueriesConfig) -> list[str]:
    """List available Smart3D projects on the server."""
    engine = create_db_engine(config, config.default_database)
    try:
        with engine.connect() as conn:
            result = conn.execute(text(queries.list_projects))
            databases = [row[0] for row in result]
            # Extract project names by removing _RDB suffix
            projects = [db[:-4] for db in databases]
            logger.info(f"Found {len(projects)} projects on {config.server}")
            return projects
    except Exception as e:
        logger.error(f"Failed to list projects: {e}")
        raise DBConnectionError(f"Failed to list projects on {config.server}: {e}") from e


def validate_project_exists(
    config: DatabaseConfig, queries: QueriesConfig, project: str
) -> bool:
    """Check if a Smart3D project exists on the server."""
    projects = list_projects(config, queries)
    if project not in projects:
        raise ProjectNotFoundError(f"Project '{project}' not found on {config.server}")
    return True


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


