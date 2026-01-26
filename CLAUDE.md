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
├── tools/             # MCP tool implementations
└── utils/
    ├── config.py      # Configuration loader
    ├── database.py    # SQL Server connection utilities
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

- Database pattern: `{project}_RDB` (e.g., `PoeStd_RDB` for project `PoeStd`)
- Use `master` database for project discovery via `sys.databases`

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
