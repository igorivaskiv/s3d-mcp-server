"""Custom exceptions for S3D MCP server."""


class S3DMCPError(Exception):
    """Base exception for S3D MCP server."""


class DBConnectionError(S3DMCPError):
    """Raised when database connection fails."""


class ProjectNotFoundError(S3DMCPError):
    """Raised when the specified Smart3D project is not found."""


class LineNotFoundError(S3DMCPError):
    """Raised when a line is not found in the project."""


class EquipmentNotFoundError(S3DMCPError):
    """Raised when equipment is not found in the project."""


class ReadOnlyQueryError(S3DMCPError):
    """Raised when a free-form SQL query is not a read-only SELECT statement."""


class MetadataNotFoundError(S3DMCPError):
    """Raised when a class, codelist or other metadata item is not found."""
