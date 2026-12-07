"""Tests for the free-form read-only SQL query tool."""

import pytest

from s3d_mcp.utils.config import load_config
from s3d_mcp.utils.database import run_sql_query, validate_read_only_query
from s3d_mcp.utils.exceptions import ProjectNotFoundError, ReadOnlyQueryError

TEST_DATABASE = "P_24133_RDB"


class TestValidateReadOnlyQuery:
    """Unit tests for query validation (no database needed)."""

    @pytest.mark.parametrize(
        "query",
        [
            "select top 10 * from JNamedItem;",
            "SELECT ItemName FROM JNamedItem WHERE ItemName = 'DELETE ME'",
            "WITH x AS (SELECT oid FROM JNamedItem) SELECT * FROM x",
            "SELECT [Update] FROM t -- drop table t",
            "SELECT DateLastModified, UpdatedBy FROM t",
        ],
    )
    def test_allows_select(self, query):
        validate_read_only_query(query)

    @pytest.mark.parametrize(
        "query",
        [
            "",
            "   ;  ",
            "DELETE FROM JNamedItem",
            "UPDATE JNamedItem SET ItemName = 'x'",
            "SELECT 1; DROP TABLE JNamedItem",
            "SELECT * INTO newtable FROM JNamedItem",
            "EXEC sp_who",
            "WITH x AS (SELECT 1 a) DELETE FROM JNamedItem",
            "SELECT * FROM OPENROWSET('SQLNCLI', 'x', 'SELECT 1')",
        ],
    )
    def test_rejects_non_read_only(self, query):
        with pytest.raises(ReadOnlyQueryError):
            validate_read_only_query(query)


class TestRunSqlQueryIntegration:
    """Integration tests against a real Smart3D database."""

    @pytest.fixture
    def config(self):
        return load_config()

    def test_select_top_10_from_jnameditem(self, config):
        result = run_sql_query(
            config.database, config.queries, TEST_DATABASE, "select top 10 * from JNamedItem;"
        )

        assert result["database"] == TEST_DATABASE
        assert result["row_count"] == 10
        assert len(result["rows"]) == 10
        assert result["truncated"] is False
        assert "ItemName" in result["columns"]

    def test_max_rows_truncates(self, config):
        result = run_sql_query(
            config.database, config.queries, TEST_DATABASE,
            "select top 10 * from JNamedItem", max_rows=3,
        )

        assert result["row_count"] == 3
        assert result["truncated"] is True

    def test_unknown_database_raises(self, config):
        with pytest.raises(ProjectNotFoundError):
            run_sql_query(config.database, config.queries, "NoSuchDb_RDB", "SELECT 1")
