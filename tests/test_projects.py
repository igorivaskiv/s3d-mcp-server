"""Tests for the project registry built from the Smart3D site databases."""

import pytest

from s3d_mcp.utils.config import load_config
from s3d_mcp.utils.database import list_project_databases, list_projects, run_sql_query
from s3d_mcp.utils.exceptions import ProjectNotFoundError
from s3d_mcp.utils.projects import (
    _parse_connection,
    get_known_databases,
    get_project,
    get_reports_database,
)


@pytest.fixture(scope="module")
def config():
    return load_config()


class TestParseConnection:
    def test_parses_server_and_database(self):
        assert _parse_connection(r"SERVER=viesql04\inst_11;DATABASE=P_24133_RDB") == (
            r"viesql04\inst_11",
            "P_24133_RDB",
        )

    def test_empty(self):
        assert _parse_connection(None) == (None, None)


class TestRegistryIntegration:
    def test_project_from_site_database(self, config):
        project = get_project(config.database, "BOR_B_Master_V14")
        assert project.site_database.lower() == "bor_v14_sdb"
        assert project.reports_database == "BOR_B_Master_V14_RDB"
        assert project.model_database == "BOR_B_Master_V14_MDB"
        assert project.catalog_database == "BOR_B_V14_CDB"
        assert project.catalog_schema_database == "BOR_B_V14_CDB_SCHEMA"
        assert project.available

    def test_project_name_differs_from_database_name(self, config):
        assert get_reports_database(config.database, "BOR_B-PP4") == "BOR_BPP4_RDB"

    def test_lookup_is_case_insensitive(self, config):
        assert get_project(config.database, "p_24133").project == "P_24133"

    def test_unknown_project(self, config):
        with pytest.raises(ProjectNotFoundError):
            get_project(config.database, "NoSuchProject")

    def test_list_projects(self, config):
        projects = list_projects(config.database)
        assert {"P_24133", "BOR_B_Master_V14", "BOR_B-PP4"} <= set(projects)

    def test_list_project_databases(self, config):
        rows = {r["project"]: r for r in list_project_databases(config.database)}
        assert rows["P_24133"]["catalog_schema_database"] == "P_24133_CDB_SCHEMA"

    def test_known_databases_include_all_kinds(self, config):
        known = get_known_databases(config.database)
        for name in ("p_24133_rdb", "p_24133_mdb", "bor_b_v14_cdb_schema", "bor_v14_sdb"):
            assert name in known

    def test_sql_query_on_catalog_database(self, config):
        result = run_sql_query(
            config.database, config.queries, "BOR_B_V14_CDB", "SELECT TOP 1 ItemName FROM JNamedItem"
        )
        assert result["database"] == "BOR_B_V14_CDB"
