"""S3D MCP Server - Main entry point."""

import logging

from fastmcp import FastMCP

from .utils.config import load_config
from .utils.database import get_area_list, get_equipment_list, get_instrument_list, get_line_list, get_unit_list, list_projects

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Load configuration
config = load_config()

mcp = FastMCP("S3D MCP Server")


@mcp.tool()
def list_s3d_projects() -> list[str]:
    """List all available Smart3D projects on the server.

    Returns a list of project names that can be used with other tools.
    """
    return list_projects(config.database, config.queries)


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


def main():
    """Run the MCP server."""
    logger.info("Starting S3D MCP Server")
    mcp.run()


if __name__ == "__main__":
    main()
