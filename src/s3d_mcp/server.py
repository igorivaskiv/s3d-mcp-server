"""S3D MCP Server - Main entry point."""

import logging

from fastmcp import FastMCP

from .tools import metadata_tools
from .utils.config import load_config
from .utils.database import get_area_list, get_equipment_list, get_instrument_list, get_line_list, get_unit_list, list_project_databases, run_sql_query

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Load configuration
config = load_config()

mcp = FastMCP("S3D MCP Server")


@mcp.tool()
def list_s3d_projects() -> list[dict]:
    """List the Smart3D projects on the server and the databases each one uses.

    Projects and databases are read from the Smart3D site databases (*_SDB). Project names
    do not always match database names, and catalogs are often shared between projects.

    Returns:
        List of project (name to pass to other tools), site_database, reports_database
        (query this one with run_s3d_sql_query), reports_schema_database, model_database,
        catalog_database, catalog_schema_database (metadata) and available (reports database
        exists on this server). A database is null when it is not on this server.
    """
    return list_project_databases(config.database)


@mcp.tool()
def get_s3d_line_list(project: str) -> list[dict]:
    """Get list of all pipeline lines in a Smart3D project.

    Args:
        project: Smart3D project name (use list_s3d_projects to get available projects)

    Returns:
        List of lines with Area, Unit, PipeSystem, LineName, FluidSystem, FluidCode, DateCreated, DateLastMidified
    """
    return get_line_list(config.database, config.queries, project)


@mcp.tool()
def get_s3d_equipment_list(project: str) -> list[dict]:
    """Get list of all equipment in a Smart3D project.

    Args:
        project: Smart3D project name (use list_s3d_projects to get available projects)

    Returns:
        List of equipment with Name, Description, X, Y, Z coordinates, Area, Unit, DateCreated, DateLastModified, oid, Path
    """
    return get_equipment_list(config.database, config.queries, project)


@mcp.tool()
def get_s3d_instrument_list(project: str) -> list[dict]:
    """Get list of all instruments in a Smart3D project.

    Args:
        project: Smart3D project name (use list_s3d_projects to get available projects)

    Returns:
        List of instruments with Name, PipeLineName, PipingClassName, NPD, Area, Unit, DateCreated, DateLastModified, oid, FullSystemPath
    """
    return get_instrument_list(config.database, config.queries, project)


@mcp.tool()
def get_s3d_area_list(project: str) -> list[dict]:
    """Get list of all areas in a Smart3D project.

    Args:
        project: Smart3D project name (use list_s3d_projects to get available projects)

    Returns:
        List of areas with AreaName
    """
    return get_area_list(config.database, config.queries, project)


@mcp.tool()
def get_s3d_unit_list(project: str) -> list[dict]:
    """Get list of all units in a Smart3D project.

    Args:
        project: Smart3D project name (use list_s3d_projects to get available projects)

    Returns:
        List of units with UnitName, ParentAreaName
    """
    return get_unit_list(config.database, config.queries, project)


@mcp.tool()
def run_s3d_sql_query(database: str, query: str, max_rows: int = 1000) -> dict:
    """Run a free-form read-only SQL query on a Smart3D database.

    Only a single SELECT (or WITH ... SELECT) statement is allowed; statements that
    modify data or schema are rejected and the transaction is always rolled back.

    Args:
        database: Any database of a project as listed by list_s3d_projects, normally its
            reports_database, e.g. "P_24133_RDB"
        query: SQL SELECT statement, e.g. "SELECT TOP 10 * FROM JNamedItem"
        max_rows: Maximum number of rows to return (default 1000)

    Returns:
        Dict with database, columns, rows (list of dicts), row_count and truncated flag
    """
    return run_sql_query(config.database, config.queries, database, query, max_rows)



# --- Metadata lookup tools -------------------------------------------------
# Use these to find which report-DB views/columns hold the data before writing
# SQL for run_s3d_sql_query. In the {project}_RDB database:
#   interface -> view J<Name> (key Oid), relation -> view X<Name> (oidOrigin, oidDestination),
#   codelist -> view CL_<Name> (ValueID, ShortStringValue, LongStringValue).


@mcp.tool()
def find_s3d_classes(project: str, search: str, limit: int = 50) -> list[dict]:
    """Find Smart3D object classes (object types) by name or user name.

    Start here to turn a term like "Pipe Run" or "Pipeline" into a class name
    (e.g. CPMPipeRun, CPPipelineSystem). Exact matches are listed first.

    Args:
        project: Smart3D project name, e.g. "P_24133"
        search: Text contained in the class name or user name
        limit: Maximum number of results (default 50)

    Returns:
        List of ClassName, UserName, Namespace, Description
    """
    return metadata_tools.find_classes(config.database, project, search, limit)


@mcp.tool()
def get_s3d_class_interfaces(project: str, class_name: str) -> list[dict]:
    """List the interfaces (property groups) a class implements.

    Each interface is a view in the {project}_RDB database (ViewName, e.g. JRteInsulation)
    with one row per object, joined on Oid. Use find_s3d_properties to see its columns.

    Args:
        project: Smart3D project name, e.g. "P_24133"
        class_name: Exact class name from find_s3d_classes, e.g. "CPMPipeRun"

    Returns:
        List of InterfaceName, UserName, ViewName, PropertyCount
    """
    return metadata_tools.get_class_interfaces(config.database, project, class_name)


@mcp.tool()
def find_s3d_properties(
    project: str,
    search: str | None = None,
    interface_name: str | None = None,
    class_name: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """Find properties (attributes) and where they are stored. Give at least one filter.

    Property names often differ from column names: query ViewName.ColumnName.
    When CodelistView is set, the column holds a ValueID: join CL_<Name>.ValueID to get
    the text (-1 means not set). Lengths are stored in metres.

    Args:
        project: Smart3D project name, e.g. "P_24133"
        search: Text contained in the property name, user name or column name, e.g. "Insulation"
        interface_name: Exact interface name, e.g. "IJRteInsulation"
        class_name: Exact class name: only properties of interfaces this class implements
        limit: Maximum number of results (default 100)

    Returns:
        List of InterfaceName, ViewName, PropertyName, UserName, ColumnName, DataType,
        UnitsType, ReadOnly, CodelistName, CodelistView
    """
    return metadata_tools.find_properties(
        config.database, project, search, interface_name, class_name, limit
    )


@mcp.tool()
def find_s3d_relations(
    project: str,
    class_name: str | None = None,
    interface_name: str | None = None,
    search: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """Find relations that link objects. Give at least one filter.

    Each relation is a view in the {project}_RDB database (ViewName, e.g. XSystemHierarchy)
    with columns oidOrigin and oidDestination. The origin side implements OriginInterface,
    the destination side DestinationInterface. MaxCount -1 means many.
    Example: XSystemHierarchy.oidOrigin = parent system, oidDestination = child.

    Args:
        project: Smart3D project name, e.g. "P_24133"
        class_name: Exact class name: relations on any interface this class implements
        interface_name: Exact interface name on either side, e.g. "IJRtePathRun"
        search: Text contained in the relation name, user name or view name
        limit: Maximum number of results (default 100)

    Returns:
        List of RelationName, UserName, ViewName, OriginInterface, OriginCollection,
        OriginMinCount, OriginMaxCount, DestinationInterface, DestinationCollection,
        DestinationMinCount, DestinationMaxCount
    """
    return metadata_tools.find_relations(
        config.database, project, class_name, interface_name, search, limit
    )


@mcp.tool()
def get_s3d_codelist_values(project: str, codelist_name: str) -> dict:
    """Get the values of a codelist (lookup table for coded property values).

    Args:
        project: Smart3D project name, e.g. "P_24133"
        codelist_name: Exact codelist name, as CodelistName from find_s3d_properties,
            e.g. "InsulationMaterial". Similar names are suggested if it is not found.

    Returns:
        Dict with CodelistName, CodelistView (the {project}_RDB view to join on ValueID),
        ParentCodelist, ChildCodelist and Values (ValueID, ShortStringValue,
        LongStringValue, ParentValueID)
    """
    return metadata_tools.get_codelist_values(config.database, project, codelist_name)


def main():
    """Run the MCP server."""
    logger.info("Starting S3D MCP Server")
    mcp.run()


if __name__ == "__main__":
    main()
