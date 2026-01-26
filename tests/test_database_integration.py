"""Integration tests for database connection and project discovery."""

import pytest
from sqlalchemy import text

from s3d_mcp.utils.config import load_config
from s3d_mcp.utils.database import create_db_engine, list_projects


@pytest.fixture
def config():
    """Load configuration for tests."""
    return load_config()


@pytest.fixture
def db_config(config):
    """Get database configuration."""
    return config.database


@pytest.fixture
def queries_config(config):
    """Get queries configuration."""
    return config.queries


class TestDatabaseConnection:
    """Integration tests for SQL Server connection."""

    def test_connection_to_master_database(self, db_config):
        """Test that we can connect to the master database."""
        engine = create_db_engine(db_config, db_config.default_database)

        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            assert result.fetchone()[0] == 1

    def test_list_projects_returns_list(self, db_config, queries_config):
        """Test that list_projects returns a list of project names."""
        projects = list_projects(db_config, queries_config)

        assert isinstance(projects, list)
        print(f"\nFound {len(projects)} Smart3D projects:")
        for project in projects:
            print(f"  - {project}")

    def test_list_projects_names_are_strings(self, db_config, queries_config):
        """Test that all project names are non-empty strings."""
        projects = list_projects(db_config, queries_config)

        for project in projects:
            assert isinstance(project, str)
            assert len(project) > 0
