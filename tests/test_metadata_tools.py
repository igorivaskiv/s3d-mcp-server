"""Tests for the Smart 3D metadata lookup tools."""

import pytest

from s3d_mcp.tools import metadata_tools as m
from s3d_mcp.utils.config import load_config
from s3d_mcp.utils.exceptions import MetadataNotFoundError, ProjectNotFoundError

PROJECT = "P_24133"


@pytest.fixture(scope="module")
def db():
    return load_config().database


class TestInputValidation:
    """Argument and project checks, before any metadata query."""

    @pytest.mark.parametrize("project", ["P_24133;DROP", "a b", "x]", ""])
    def test_rejects_unknown_project(self, db, project):
        with pytest.raises(ProjectNotFoundError):
            m.get_schema_database_name(db, project)

    def test_schema_database_name(self, db):
        assert m.get_schema_database_name(db, PROJECT) == "P_24133_CDB_SCHEMA"

    def test_schema_database_of_shared_catalog(self, db):
        assert m.get_schema_database_name(db, "BOR_B_Master_V14") == "BOR_B_V14_CDB_SCHEMA"

    def test_requires_a_filter(self, db):
        with pytest.raises(ValueError):
            m.find_properties(db, PROJECT)
        with pytest.raises(ValueError):
            m.find_relations(db, PROJECT)

    def test_rejects_bad_limit(self, db):
        with pytest.raises(ValueError):
            m.find_classes(db, PROJECT, "Pipe", limit=0)


class TestMetadataIntegration:
    """Integration tests against the P_24133 schema database."""

    def test_metadata_for_project_with_shared_catalog(self, db):
        rows = m.find_properties(db, "BOR_B_Master_V14", interface_name="IJRteInsulation")
        assert "CL_InsulationMaterial" in {r["CodelistView"] for r in rows}

    def test_find_classes(self, db):
        rows = m.find_classes(db, PROJECT, "Pipe Run")
        assert "CPMPipeRun" in {r["ClassName"] for r in rows}

    def test_get_class_interfaces(self, db):
        rows = m.get_class_interfaces(db, PROJECT, "CPMPipeRun")
        views = {r["InterfaceName"]: r["ViewName"] for r in rows}
        assert views["IJRteInsulation"] == "JRteInsulation"
        assert views["IJRtePipeRun"] == "JRtePipeRun"

    def test_unknown_class_raises(self, db):
        with pytest.raises(MetadataNotFoundError):
            m.get_class_interfaces(db, PROJECT, "Pipe Run")

    def test_find_properties_maps_columns_and_codelists(self, db):
        rows = m.find_properties(db, PROJECT, interface_name="IJRteInsulation")
        by_name = {r["PropertyName"]: r for r in rows}
        assert by_name["Material"]["ColumnName"] == "InsulationMaterial"
        assert by_name["Material"]["CodelistView"] == "CL_InsulationMaterial"
        assert by_name["Thickness"]["DataType"] == "double"
        assert by_name["Thickness"]["CodelistView"] is None

    def test_find_properties_by_class(self, db):
        rows = m.find_properties(db, PROJECT, search="Insulation", class_name="CPMPipeRun")
        assert {r["ViewName"] for r in rows} == {"JRteInsulation"}

    def test_find_relations(self, db):
        rows = m.find_relations(db, PROJECT, class_name="CPPipelineSystem", search="SystemHierarchy")
        rel = next(r for r in rows if r["RelationName"] == "SystemHierarchy")
        assert rel["ViewName"] == "XSystemHierarchy"
        assert rel["OriginInterface"] == "IJDesignParent"
        assert rel["DestinationInterface"] == "IJSystemChild"

    def test_get_codelist_values(self, db):
        result = m.get_codelist_values(db, PROJECT, "InsulationPurpose")
        assert result["CodelistView"] == "CL_InsulationPurpose"
        values = {v["ValueID"]: v["ShortStringValue"] for v in result["Values"]}
        assert values[4] == "H"

    def test_codelist_view_name_with_spaces(self, db):
        result = m.get_codelist_values(db, PROJECT, "Bolting requirement")
        assert result["CodelistView"] == "CL_Bolting_requirement"

    def test_unknown_codelist_suggests_similar(self, db):
        with pytest.raises(MetadataNotFoundError, match="Similar codelists"):
            m.get_codelist_values(db, PROJECT, "Insulation")
