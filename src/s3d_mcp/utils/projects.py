"""Smart 3D project registry.

Every Smart 3D site database (*_SDB) lists its projects and the databases each one uses:
PRJMGTProjectRoot (projects) -> XDatabaseForModel / XDatabaseForCatalog / XDatabaseForReports
-> PRJMGTDatabase (Path = model/catalog/reports database, PMSchema = its schema database).

Project names do not always match database names (project "BOR_B-PP4" uses BOR_BPP4_RDB),
and catalogs are often shared between projects, so database names are resolved here.
Report databases that no site database registers are added from database_pattern.
"""

import logging
import re
import time
from dataclasses import asdict, dataclass

from .config import DatabaseConfig
from .connection import fetch_rows
from .exceptions import DBConnectionError, ProjectNotFoundError

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 300

_SITE_PROJECTS_SQL = """
SELECT p.Name AS Project, x.Kind, d.Path, d.PMSchema
FROM PRJMGTProjectRoot p
JOIN (SELECT oidOrigin, oidDestination, 'Model' AS Kind FROM XDatabaseForModel
      UNION ALL SELECT oidOrigin, oidDestination, 'Catalog' FROM XDatabaseForCatalog
      UNION ALL SELECT oidOrigin, oidDestination, 'Reports' FROM XDatabaseForReports) x
  ON x.oidOrigin = p.oid
JOIN PRJMGTDatabase d ON d.oid = x.oidDestination
"""

_CONN_PART_RE = re.compile(r"(SERVER|DATABASE)\s*=\s*([^;]*)", re.IGNORECASE)


@dataclass(frozen=True)
class ProjectDatabases:
    """The databases of one Smart 3D project. None means unknown or not on this server."""

    project: str
    site_database: str | None
    reports_database: str | None
    reports_schema_database: str | None
    model_database: str | None
    catalog_database: str | None
    catalog_schema_database: str | None
    available: bool  # the reports database exists on the configured server

    def databases(self) -> list[str]:
        """All known databases of the project."""
        names = (
            self.reports_database, self.reports_schema_database, self.model_database,
            self.catalog_database, self.catalog_schema_database, self.site_database,
        )
        return [n for n in names if n]

    def to_dict(self) -> dict:
        return asdict(self)


# server (lower case) -> (time built, {project name: ProjectDatabases})
_cache: dict[str, tuple[float, dict[str, ProjectDatabases]]] = {}


def _parse_connection(value: str | None) -> tuple[str | None, str | None]:
    """Return (server, database) from 'SERVER=...;DATABASE=...'."""
    parts = {k.upper(): v.strip() for k, v in _CONN_PART_RE.findall(value or "")}
    return parts.get("SERVER"), parts.get("DATABASE")


def _build_registry(config: DatabaseConfig) -> dict[str, ProjectDatabases]:
    try:
        existing_rows = fetch_rows(config, config.default_database, "SELECT name FROM sys.databases")
    except Exception as e:
        raise DBConnectionError(f"Failed to list databases on {config.server}: {e}") from e
    existing = {r["name"].lower(): r["name"] for r in existing_rows}
    server = config.server.lower()

    def local_db(conn_value: str | None) -> str | None:
        """Database name as it exists on the configured server, else None."""
        db_server, db_name = _parse_connection(conn_value)
        if not db_name or (db_server and db_server.lower() != server):
            return None
        return existing.get(db_name.lower())

    registry: dict[str, ProjectDatabases] = {}
    site_dbs = sorted(n for k, n in existing.items() if k.endswith("_sdb"))
    for site_db in site_dbs:
        try:
            rows = fetch_rows(config, site_db, _SITE_PROJECTS_SQL)
        except Exception as e:
            logger.warning(f"Skipping site database {site_db}: {e}")
            continue
        by_project: dict[str, dict] = {}
        for row in rows:
            by_project.setdefault(row["Project"], {})[row["Kind"]] = row
        for name, kinds in by_project.items():
            reports, model, catalog = kinds.get("Reports"), kinds.get("Model"), kinds.get("Catalog")
            reports_db = local_db(reports and reports["Path"])
            project = ProjectDatabases(
                project=name,
                site_database=site_db,
                reports_database=reports_db,
                reports_schema_database=local_db(reports and reports["PMSchema"]),
                model_database=local_db(model and model["Path"]),
                catalog_database=local_db(catalog and catalog["Path"]),
                catalog_schema_database=local_db(
                    (catalog and catalog["PMSchema"]) or (model and model["PMSchema"])
                ),
                available=reports_db is not None,
            )
            if name in registry and registry[name].available and not project.available:
                continue
            if name in registry:
                logger.warning(f"Project '{name}' is registered in more than one site database")
            registry[name] = project

    # Report databases no site database registers: derive the project from database_pattern.
    prefix, _, suffix = config.database_pattern.partition("{project}")
    claimed = {p.reports_database.lower() for p in registry.values() if p.reports_database}
    for key, db_name in existing.items():
        if key in claimed or not (key.startswith(prefix.lower()) and key.endswith(suffix.lower())):
            continue
        name = db_name[len(prefix):len(db_name) - len(suffix)] if suffix else db_name[len(prefix):]
        if not name or name in registry:
            continue
        registry[name] = ProjectDatabases(
            project=name,
            site_database=None,
            reports_database=db_name,
            reports_schema_database=existing.get(f"{key}_schema"),
            model_database=None,
            catalog_database=None,
            catalog_schema_database=existing.get(
                config.schema_database_pattern.format(project=name).lower()
            ),
            available=True,
        )

    logger.info(f"Project registry: {len(registry)} projects from {len(site_dbs)} site databases")
    return registry


def get_project_registry(config: DatabaseConfig, refresh: bool = False) -> dict[str, ProjectDatabases]:
    """Return {project name: ProjectDatabases}, cached for CACHE_TTL_SECONDS."""
    key = config.server.lower()
    cached = _cache.get(key)
    if refresh or not cached or time.monotonic() - cached[0] > CACHE_TTL_SECONDS:
        _cache[key] = (time.monotonic(), _build_registry(config))
    return _cache[key][1]


def get_project(config: DatabaseConfig, project: str) -> ProjectDatabases:
    """Look up a project by name (case-insensitive)."""
    registry = get_project_registry(config)
    found = registry.get(project) or next(
        (p for name, p in registry.items() if name.lower() == project.lower()), None
    )
    if not found:
        raise ProjectNotFoundError(
            f"Project '{project}' not found on {config.server}. Use list_s3d_projects to see projects."
        )
    return found


def get_reports_database(config: DatabaseConfig, project: str) -> str:
    """The reports database to query for a project."""
    found = get_project(config, project)
    if not found.reports_database:
        raise ProjectNotFoundError(
            f"The reports database of project '{found.project}' is not on {config.server}"
        )
    return found.reports_database


def get_known_databases(config: DatabaseConfig) -> dict[str, str]:
    """{lower-case name: name} of every database that belongs to a project (incl. site DBs)."""
    known: dict[str, str] = {}
    for project in get_project_registry(config).values():
        for name in project.databases():
            known[name.lower()] = name
    return known
