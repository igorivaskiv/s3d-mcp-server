# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MCP (Model Context Protocol) server for Smart3D engineering tool, built with Python and FastMCP. Connects to Microsoft SQL Server databases to expose Smart3D project data to LLMs.

## Commands

```bash
# Install dependencies
uv sync

# Run the MCP server
uv run s3d-mcp

# Run tests
uv run pytest

# Run a single test
uv run pytest tests/test_file.py::test_name -v
```

## Project Structure

```
config.toml            # Configuration file (copy from config.toml.example)
src/s3d_mcp/
├── server.py          # MCP server entry point (tool registration only)
├── tools/             # MCP tool implementations (metadata_tools.py: S3D metadata lookup)
└── utils/
    ├── config.py      # Configuration loader
    ├── connection.py  # SQL Server connection helpers
    ├── projects.py    # Project registry: project -> databases, read from the site DBs (*_SDB)
    ├── database.py    # Data queries (line/equipment lists, free SQL)
    └── exceptions.py  # Custom exceptions
tests/                 # Test files
```

## Configuration

Copy `config.toml.example` to `config.toml` and edit settings:

```toml
[database]
server = "server\\instance"     # SQL Server instance
database_pattern = "{project}_RDB"
trusted_connection = true
driver = "SQL Server"

[logging]
level = "INFO"
```

- Projects and their databases come from the Smart3D site databases (`*_SDB`, found via `sys.databases` in `master`); see `utils/projects.py`. Project names often differ from database names, and catalogs are shared between projects.
- `database_pattern` / `schema_database_pattern` are only a fallback for report databases that no site database registers.

## Smart 3D Data Model

Before writing SQL against Smart 3D databases, read [docs/S3D_DATA_MODEL.md](docs/S3D_DATA_MODEL.md). It covers the 5 project databases, the metadata views, `J…` interface / `X…` relation / `CL_…` codelist views, oid class lookup, and a worked example. Query the project's reports database (from `list_s3d_projects`).

## Architecture Principles

- **server.py**: Contains only MCP tool registrations, delegates to implementations in `tools/`
- **tools/**: Each tool category in separate module (line_tools.py, equipment_tools.py)
- **utils/exceptions.py**: Domain-specific exceptions (`DBConnectionError`, `ProjectNotFoundError`, `LineNotFoundError`, `EquipmentNotFoundError`)
- Use Python `logging` module for all logging

## MCP Tools (Planned)

- Get LineList
- Get EquipmentList
- Find line by name and get all properties
- Find Equipment by Name and get coordinates
