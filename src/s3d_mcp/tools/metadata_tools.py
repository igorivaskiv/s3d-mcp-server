"""Smart 3D metadata lookup tools.

Read the S3D metadata (classes, interfaces, properties, relations, codelists) from the
project's catalog schema database, as registered in the site database. The results tell which
report-database views and columns to use when writing SQL for run_s3d_sql_query:

- interface -> view "J<Name>" (one row per object, key Oid)
- relation  -> view "X<Name>" (oidOrigin, oidDestination)
- codelist  -> view "CL_<Name>" (ValueID, ShortStringValue, LongStringValue)
"""

import logging
import re

from sqlalchemy import text

from ..utils.config import DatabaseConfig
from ..utils.database import create_db_engine
from ..utils.exceptions import DBConnectionError, MetadataNotFoundError
from ..utils.projects import get_project, get_reports_database

logger = logging.getLogger(__name__)

_GUID_RE = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
MAX_LIMIT = 1000

# (server, report database) -> {codelist TableID (upper case): CL_ view name}
_codelist_view_cache: dict[tuple[str, str], dict[str, str]] = {}

# AttributeInfoView.Type holds ODBC SQL type codes.
_ATTRIBUTE_TYPES = {
    1: "string",
    4: "integer",
    5: "smallint",
    7: "float",
    8: "double",
    9: "datetime",
    -7: "boolean",
    0: "object",
    -18: "moniker",
}


def get_schema_database_name(config: DatabaseConfig, project: str) -> str:
    """Return the catalog schema (metadata) database of a project."""
    found = get_project(config, project)
    if not found.catalog_schema_database:
        raise MetadataNotFoundError(
            f"The catalog schema database of project '{found.project}' is not on {config.server}"
        )
    return found.catalog_schema_database


def _check_limit(limit: int) -> int:
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
    return limit


def _like(value: str) -> str:
    """Build a LIKE pattern that matches value anywhere, treating [ literally."""
    return "%" + value.replace("[", "[[]") + "%"


def _query(
    config: DatabaseConfig, project: str, sql: str, params: dict, database: str | None = None
) -> list[dict]:
    """Run a read-only query on the project's schema database (or on the given database)."""
    database = database or get_schema_database_name(config, project)
    engine = create_db_engine(config, database)
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql), params)
            columns = list(result.keys())
            rows = [dict(zip(columns, row)) for row in result]
            conn.rollback()
            return rows
    except Exception as e:
        logger.error(f"Metadata query on {database} failed: {e}")
        raise DBConnectionError(f"Metadata query on {database} failed: {e}") from e
    finally:
        engine.dispose()


def _codelist_views(config: DatabaseConfig, project: str) -> dict[str, str]:
    """Map codelist TableID -> CL_ view name in the report database.

    View names do not follow one rule (spaces kept, replaced by _ or removed), so they are
    read from the view definitions, which call REPORTGetCodelistData('{TableID}').
    Cached per process.
    """
    report_db = get_reports_database(config, project)
    key = (config.server, report_db)
    if key not in _codelist_view_cache:
        rows = _query(
            config, project,
            """SELECT v.name, m.definition FROM sys.views v
               JOIN sys.sql_modules m ON m.object_id = v.object_id
               WHERE v.name LIKE 'CL[_]%' ORDER BY v.name""",
            {}, database=report_db,
        )
        mapping: dict[str, str] = {}
        for row in rows:
            match = _GUID_RE.search(row["definition"] or "")
            if match:
                mapping.setdefault(match.group(0).upper(), row["name"])
        _codelist_view_cache[key] = mapping
    return _codelist_view_cache[key]


def _class_exists(config: DatabaseConfig, project: str, class_name: str) -> None:
    rows = _query(
        config, project,
        "SELECT TOP 1 Name FROM ClassInfoView WHERE Name = :name AND IsDeleted = 0",
        {"name": class_name},
    )
    if not rows:
        raise MetadataNotFoundError(
            f"Class '{class_name}' not found. Use find_s3d_classes to search by name or user name."
        )


def find_classes(config: DatabaseConfig, project: str, search: str, limit: int = 50) -> list[dict]:
    """Find classes whose Name or UserName contains search."""
    sql = f"""
        SELECT TOP ({_check_limit(limit)})
            Name AS ClassName, UserName, Namespace, Description
        FROM ClassInfoView
        WHERE IsDeleted = 0 AND (Name LIKE :s OR UserName LIKE :s)
        ORDER BY CASE WHEN UserName = :exact OR Name = :exact THEN 0 ELSE 1 END, UserName, Name
    """
    return _query(config, project, sql, {"s": _like(search), "exact": search})


def get_class_interfaces(config: DatabaseConfig, project: str, class_name: str) -> list[dict]:
    """List the interfaces a class implements, with their report-DB view names."""
    _class_exists(config, project, class_name)
    sql = """
        SELECT i.Name AS InterfaceName, i.UserName, i.DBViewName AS ViewName,
               (SELECT COUNT(*) FROM AttributeInfoView a
                WHERE a.InterfaceName = i.Name AND a.IsDeleted = 0) AS PropertyCount
        FROM ClassInfoView c
        JOIN JClass_Implements_JInterfaces ci ON ci.oidOrg = c.oid
        JOIN InterfaceInfoView i ON i.oid = ci.oidDst
        WHERE c.Name = :name AND c.IsDeleted = 0 AND i.IsDeleted = 0
        ORDER BY i.Name
    """
    return _query(config, project, sql, {"name": class_name})


def find_properties(
    config: DatabaseConfig,
    project: str,
    search: str | None = None,
    interface_name: str | None = None,
    class_name: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """Find properties by name/user name, interface and/or class."""
    if not (search or interface_name or class_name):
        raise ValueError("Give at least one of search, interface_name or class_name")
    if class_name:
        _class_exists(config, project, class_name)

    where = ["a.IsDeleted = 0"]
    params: dict = {}
    if search:
        where.append("(a.Name LIKE :s OR a.UserName LIKE :s OR a.DBColumnName LIKE :s)")
        params["s"] = _like(search)
    if interface_name:
        where.append("a.InterfaceName = :iface")
        params["iface"] = interface_name
    if class_name:
        where.append("""a.InterfaceName IN (
            SELECT ii.Name FROM ClassInfoView c
            JOIN JClass_Implements_JInterfaces ci ON ci.oidOrg = c.oid
            JOIN InterfaceInfoView ii ON ii.oid = ci.oidDst
            WHERE c.Name = :cls)""")
        params["cls"] = class_name

    sql = f"""
        SELECT TOP ({_check_limit(limit)})
            a.InterfaceName, i.DBViewName AS ViewName, a.Name AS PropertyName, a.UserName,
            a.DBColumnName AS ColumnName, a.Type, a.UnitsType, a.ReadOnly,
            t.Name AS CodelistName, t.TableID AS CodelistTableID
        FROM AttributeInfoView a
        LEFT JOIN InterfaceInfoView i ON i.Name = a.InterfaceName AND i.IsDeleted = 0
        LEFT JOIN CodelistTableInfoView t ON t.TableID = a.CodeListTableOID AND t.IsDeleted = 0
        WHERE {' AND '.join(where)}
        ORDER BY a.InterfaceName, a.Name
    """
    rows = _query(config, project, sql, params)
    views = _codelist_views(config, project) if any(r["CodelistTableID"] for r in rows) else {}
    for row in rows:
        type_code = row.pop("Type")
        table_id = row.pop("CodelistTableID")
        row["DataType"] = _ATTRIBUTE_TYPES.get(type_code, f"type {type_code}")
        row["CodelistView"] = views.get(str(table_id).upper()) if table_id else None
    return rows


def find_relations(
    config: DatabaseConfig,
    project: str,
    class_name: str | None = None,
    interface_name: str | None = None,
    search: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """Find relations by class, interface and/or relation name."""
    if not (class_name or interface_name or search):
        raise ValueError("Give at least one of class_name, interface_name or search")
    if class_name:
        _class_exists(config, project, class_name)

    where = ["r.IsDeleted = 0"]
    params: dict = {}
    if search:
        where.append("(r.RelationName LIKE :s OR r.UserName LIKE :s OR r.DBViewName LIKE :s)")
        params["s"] = _like(search)
    if interface_name:
        where.append("(io.Name = :iface OR id.Name = :iface)")
        params["iface"] = interface_name
    if class_name:
        class_ifaces = """(
            SELECT ii.IID FROM ClassInfoView c
            JOIN JClass_Implements_JInterfaces ci ON ci.oidOrg = c.oid
            JOIN InterfaceInfoView ii ON ii.oid = ci.oidDst
            WHERE c.Name = :cls)"""
        where.append(
            f"(r.OriginInterfaceIID IN {class_ifaces} OR r.DestinationInterfaceIID IN {class_ifaces})"
        )
        params["cls"] = class_name

    sql = f"""
        SELECT TOP ({_check_limit(limit)})
            r.RelationName, r.UserName, r.DBViewName AS ViewName,
            io.Name AS OriginInterface, r.OriginCollectionName AS OriginCollection,
            r.OriginMinCount, r.OriginMaxCount,
            id.Name AS DestinationInterface, r.DestinationCollectionName AS DestinationCollection,
            r.DestinationMinCount, r.DestinationMaxCount
        FROM RelationInfoView r
        LEFT JOIN InterfaceInfoView io ON io.IID = r.OriginInterfaceIID AND io.IsDeleted = 0
        LEFT JOIN InterfaceInfoView id ON id.IID = r.DestinationInterfaceIID AND id.IsDeleted = 0
        WHERE {' AND '.join(where)}
        ORDER BY r.RelationName
    """
    return _query(config, project, sql, params)


def get_codelist_values(config: DatabaseConfig, project: str, codelist_name: str) -> dict:
    """Return the values of a codelist, by exact codelist name."""
    rows = _query(
        config, project,
        """SELECT TableID, Name, ParentTableName, ChildTableName FROM CodelistTableInfoView
           WHERE Name = :name AND IsDeleted = 0""",
        {"name": codelist_name},
    )
    if not rows:
        similar = _query(
            config, project,
            """SELECT TOP 20 Name FROM CodelistTableInfoView
               WHERE Name LIKE :s AND IsDeleted = 0 ORDER BY Name""",
            {"s": _like(codelist_name)},
        )
        hint = f" Similar codelists: {', '.join(r['Name'] for r in similar)}" if similar else ""
        raise MetadataNotFoundError(f"Codelist '{codelist_name}' not found.{hint}")

    table = rows[0]
    values = _query(
        config, project,
        """SELECT ValueID, ShortStringValue, LongStringValue, ParentValueID
           FROM CodelistValueView
           WHERE TableID = :tid AND IsDeleted = 0
           ORDER BY SortIndex, ValueID""",
        {"tid": table["TableID"]},
    )
    return {
        "CodelistName": table["Name"],
        "CodelistView": _codelist_views(config, project).get(str(table["TableID"]).upper()),
        "ParentCodelist": table["ParentTableName"],
        "ChildCodelist": table["ChildTableName"],
        "Values": values,
    }
