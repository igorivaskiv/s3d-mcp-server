# Smart 3D database data model — reference

How a Smart 3D (S3D) project is stored in SQL Server, and how to find the views
and relations needed to answer a question. Everything here was checked against
project `P_24133` on `viesql04\inst_11` (December 2026).

## 1. The databases of a project

A project is registered in a **site database**, which lists the project's own databases. Database names are often **not** `{project}_…`, and a catalog is often **shared** by several projects (see "Site database" below). The `P_24133` names in this table are one example.

| Database | Role | What is inside |
|---|---|---|
| `P_24133_CDB` | Catalog | Reference data: piping specs, parts, codelists. About 800 tables and 23,000 views. |
| `P_24133_CDB_SCHEMA` | Catalog schema (**metadata**) | 38 `IJ*` / `J*_Has_*` tables plus `*InfoView` views. This is what the Metadata Browser reads. |
| `P_24133_MDB` | Model | The 3D model objects. About 800 tables and 23,000 views. |
| `P_24133_RDB` | Reports | **Use this one for queries.** Each interface view (`JNamedItem`, `JRteInsulation`, …) is a `UNION ALL` of the MDB and CDB views. It also has `CL_<Codelist>` views and the `REPORT*` helper functions. |
| `P_24133_RDB_SCHEMA` | Reports schema | Only views, pointing to the same metadata as `CDB_SCHEMA`. |
| `BOR_V14_SDB` | **Site** | The projects of one site and the databases each uses. Shared by several projects. |

### Site database: project → databases

The server has several site databases (`*_SDB`: `bor_v14_sdb`, `OMV_V14_SDB`, `RAG_V14_SDB`, …). In each one:

- `PRJMGTProjectRoot(oid, Name)`: the projects.
- `PRJMGTDatabase(oid, Path, PMSchema)`: `Path` = `SERVER=…;DATABASE=…` of the database, `PMSchema` = its schema database.
- `XDatabaseForModel`, `XDatabaseForCatalog`, `XDatabaseForReports` (`oidOrigin` = project, `oidDestination` = database) link them.

```sql
SELECT p.Name AS Project, x.Kind, d.Path, d.PMSchema
FROM PRJMGTProjectRoot p
JOIN (SELECT oidOrigin, oidDestination, 'Model' AS Kind FROM XDatabaseForModel
      UNION ALL SELECT oidOrigin, oidDestination, 'Catalog' FROM XDatabaseForCatalog
      UNION ALL SELECT oidOrigin, oidDestination, 'Reports' FROM XDatabaseForReports) x ON x.oidOrigin = p.oid
JOIN PRJMGTDatabase d ON d.oid = x.oidDestination;
```

Examples: project `BOR_B-PP4` uses `BOR_BPP4_RDB`, and `BOR_B_Master_V14`, `BOR_B-PP4` and `BGH-Kleinprojekte` share the catalog `BOR_B_V14_CDB` / `BOR_B_V14_CDB_SCHEMA`. The `list_s3d_projects` MCP tool returns this map for all site databases.

Notes:
- RDB views reach other databases with four-part names (`[viesql04\inst_11].[P_24133_MDB].[dbo].…`). From an RDB query you can also read metadata directly, for example `P_24133_CDB_SCHEMA.dbo.ClassInfoView`.
- The `run_s3d_sql_query` MCP tool accepts any database that `list_s3d_projects` lists (reports, model, catalog, schema, site). Normally query the reports database.
- The metadata lookup MCP tools (§6) read the project's catalog schema database from the site database.

## 2. The metadata model (schema database)

S3D is object oriented: **Class → implements → Interfaces → have → Properties**, and
objects are linked by **Relations**. Each interface has its own SQL view, with one row
per object that implements it, keyed by `oid`.

| Concept | Metadata view (in `*_SCHEMA`) | Key columns | Maps to in the RDB/MDB |
|---|---|---|---|
| Class | `ClassInfoView` | `Name` (e.g. `CPMPipeRun`), `UserName` ("Pipe Run"), `CLSID`, `DBViewName` | The class of an object, found from its `oid` (see §3) |
| Interface | `InterfaceInfoView` | `Name` (`IJRteInsulation`), `IID`, `DBViewName` (`JRteInsulation`) | **View `DBViewName`**: one row per object implementing it, PK `Oid` |
| Class → interfaces | `JClass_Implements_JInterfaces` | `oidOrg` = class oid, `oidDst` = interface oid | — |
| Property | `AttributeInfoView` | `InterfaceName`, `Name`, `UserName`, **`DBColumnName`**, `Type`, `UnitsType`, `CodeListTableOID` | A column of the interface view |
| Relation | `RelationInfoView` | `RelationName`, **`DBViewName`** (`X…`), `OriginInterfaceIID`, `DestinationInterfaceIID`, `Origin/DestinationCollectionName`, `*MaxCount` | **View `X<Name>`** with columns `oidOrigin`, `oidDestination` |
| Codelist | `CodelistTableInfoView`, `CodelistValueView` | `TableID`, `Name`, `ValueID`, `ShortStringValue`, `LongStringValue` | RDB view `CL_…(ValueID, ShortStringValue, LongStringValue)`. Usually `CL_<CodelistName>`, but names with spaces vary (`CL_Bolting_requirement`); each view calls `REPORTGetCodelistData('{TableID}')`, so `get_s3d_codelist_values` gives the exact name |

Rules of thumb:
- A **`J…` view is an interface** (property data). An **`X…` view is a relation** (links). A **`CL_…` view is a codelist** (value lookup).
- Property names are not always column names. Check `AttributeInfoView.DBColumnName`: for example, `IJRteInsulation.Material` is stored in column `InsulationMaterial`.
- When `AttributeInfoView.CodeListTableOID` is set, the column holds a `ValueID`. Join it to the codelist. `-1` means *not set*.
- `AttributeInfoView.Type`: `8` = double, `4` = long (often a codelist), `1` = string, `-7` = boolean.
- Units are SI: **lengths are in metres** (verified: insulation thickness `0.03` = 30 mm). Temperature columns have unit type 5 and are presumably kelvin (not verified, since the values were empty). `NPD` is stored in display units, with the unit in `NPDUnitType` (`in`/`mm`).

### Discovery queries (run against `P_24133_CDB_SCHEMA`, or prefix with `P_24133_CDB_SCHEMA.dbo.` from the RDB)

```sql
-- Which class is "Pipe Run"?
SELECT Name, UserName, DBViewName FROM ClassInfoView WHERE UserName LIKE '%Pipe Run%';

-- Which interfaces (= RDB views) does a class implement?
SELECT i.Name, i.DBViewName
FROM ClassInfoView c
JOIN JClass_Implements_JInterfaces ci ON ci.oidOrg = c.oid
JOIN InterfaceInfoView i ON i.oid = ci.oidDst
WHERE c.Name = 'CPMPipeRun';

-- Where is a property stored? (view + column + codelist)
SELECT a.InterfaceName, i.DBViewName, a.Name, a.UserName, a.DBColumnName, a.Type, a.CodeListTableOID
FROM AttributeInfoView a JOIN InterfaceInfoView i ON i.Name = a.InterfaceName
WHERE a.UserName LIKE '%Insulation%' AND a.IsDeleted = 0;

-- Which relations connect an interface to others?
SELECT r.RelationName, r.DBViewName, io.Name AS OriginIface, r.OriginCollectionName,
       id.Name AS DestIface, r.DestinationCollectionName, r.OriginMaxCount, r.DestinationMaxCount
FROM RelationInfoView r
JOIN InterfaceInfoView io ON io.IID = r.OriginInterfaceIID
JOIN InterfaceInfoView id ON id.IID = r.DestinationInterfaceIID
WHERE r.IsDeleted = 0 AND (io.Name = 'IJRtePathRun' OR id.Name = 'IJRtePathRun');
```

## 3. Object identity (`oid`) and class lookup

- Every object has a GUID `oid`. **The first 8 hex digits are the object's `class_id`**: `0001ADC3-…` → `0x1ADC3` = 110019.
- `P_24133_MDB.dbo.COREJPOSchema(class_id, BOClsid, TableName, …)` maps `class_id` to the class CLSID (= `ClassInfoView.CLSID`).
- `P_24133_MDB.dbo.COREBaseClass` holds generic data for every object: `ClassId`, `DateCreated`, `DateLastModified`, `ApprovalStatus`.
- Names live in **`JNamedItem(Oid, ItemName)`**. Names are **not unique**: `30_PP4` is a piping system, but also a report sheet and two snap-ins. Filter by class.

Helper functions in the RDB:

| Function | Purpose |
|---|---|
| `dbo.REPORTLookupClassName(oid)` | Class name, e.g. `CPPipingSystem` |
| `dbo.REPORTGetClassUserNameOfOid(oid)` | Class user name |
| `dbo.GetNameFromClassID(int)`, `dbo.OidToClassID(oid)` | class_id ↔ name |
| `dbo.REPORTGetHierarchyPathByChildOid(oid, 'SystemHierarchy')` | Path such as `P_24133\Neu\N_Piping\30_PP4` |
| `dbo.REPORTGetAllChildrenInHierarchyByOID(...)`, `REPORTGetAllParentsInHierarchy(...)` | Hierarchy traversal |
| `dbo.REPORTGetCodelistData('{TableOID}')` | Values of a codelist (what the `CL_*` views use) |
| `dbo.REPORTConvertNPD`, `REPORTTransformPoint` | Unit and geometry helpers |

The generic relation store is `P_24133_MDB.dbo.CoreRelations(IDOrigin, IDDestination, RelationType, RelationName)`. Normally use the typed `X…` views instead.

## 4. Key classes and relations (piping)

System hierarchy (relation `SystemHierarchy`, view **`XSystemHierarchy`**; `oidOrigin` = parent, `oidDestination` = child):

```
Root / Folder systems
 └─ CPPipingSystem   "Piping System"   e.g. 30_PP4
     └─ CPPipelineSystem  "Pipeline"   e.g. 30LO-901     (interface view JPipelineSystem)
         └─ CPMPipeRun    "Pipe Run"   e.g. 2-Undefined-0132-01HD1S  (JRtePipeRun, JRtePathRun, JRteInsulation, …)
             └─ (features via XPathSpecification) → parts via XPathGeneratedParts
```

The Area → Unit → System levels use the same `XSystemHierarchy` view; see the `line_list` query in `config.toml`.

| From | Relation view | To | Notes |
|---|---|---|---|
| parent system | `XSystemHierarchy` | child system / pipeline / run | origin = parent |
| pipe run (`IJRtePathRun`) | `XPathRunUsesSpec` | piping spec (`JDPipeSpec.SpecName`) | 1 spec per run |
| pipe run (`IJDesignParent`) | `XPathSpecification` | path features (`IJRtePathFeat`) | |
| feature | `XPathGeneratedParts` | parts: `CPMPipeOccur` (pipe), `CPRtePipeComponentOcc`, `CPRtePipeInstrumentOcc` | |
| feature | `XUserSpecifiedFeatureSpec`, `XUserSpecifiedParts` | spec / catalog part chosen by the user | |
| pipe spec | `XSpecDefinesAllowableNpd`, `XPipeSpecContainsPartSpecs`, … | catalog rules | catalog side |

Useful interface views for a pipe run (`CPMPipeRun` implements 39 interfaces):

| View | Columns |
|---|---|
| `JRtePipeRun` | `NPD`, `NPDUnitType`, `FlowDirection`, `MinSlope`, `ScheduleOverride`, `PipeRunType` |
| `JRteInsulation` | `IsInsulated`, `InsulationPurpose` → `CL_InsulationPurpose`, `InsulationMaterial` → `CL_InsulationMaterial`, `InsulationThickness` (m), `InsulationTemperature` |
| `JRtePipeRunInsulation`, `JHeatTracingInfo`, `JCoatingInfo`, `JRteTesting`, `JProcessDataInfo` | Further run properties |

Codelist values seen in this project: `CL_InsulationMaterial` 12000 = `E`, 12001 = `H` (project-specific); `CL_InsulationPurpose` 4 = `H` (Thermal Insulation), 1 = Undefined, 2 = None.

## 5. Worked example — pipelines of piping system `30_PP4`, with their pipe runs and insulation

Run on `P_24133_RDB`. It returns 242 pipe runs across 52 pipelines.

```sql
SELECT
    ps.ItemName                        AS PipingSystem,
    pl.ItemName                        AS Pipeline,
    pr.ItemName                        AS PipeRun,
    sp.SpecName                        AS PipingSpec,
    run.NPD, run.NPDUnitType,
    ins.IsInsulated,
    clP.ShortStringValue               AS InsulationPurpose,
    clM.ShortStringValue               AS InsulationMaterial,
    clM.LongStringValue                AS InsulationMaterialDesc,
    ins.InsulationThickness * 1000.0   AS InsulationThickness_mm
FROM JNamedItem ps
JOIN XSystemHierarchy h1 ON h1.oidOrigin = ps.oid
JOIN JNamedItem pl       ON pl.oid = h1.oidDestination
JOIN JPipelineSystem pls ON pls.oid = pl.oid              -- child must be a pipeline
JOIN XSystemHierarchy h2 ON h2.oidOrigin = pl.oid
JOIN JRtePipeRun run     ON run.oid = h2.oidDestination   -- grandchild must be a pipe run
JOIN JNamedItem pr       ON pr.oid = run.oid
LEFT JOIN XPathRunUsesSpec rs ON rs.oidOrigin = run.oid
LEFT JOIN JDPipeSpec sp       ON sp.oid = rs.oidDestination
LEFT JOIN JRteInsulation ins  ON ins.oid = run.oid
LEFT JOIN CL_InsulationMaterial clM ON clM.ValueID = ins.InsulationMaterial
LEFT JOIN CL_InsulationPurpose  clP ON clP.ValueID = ins.InsulationPurpose
WHERE ps.ItemName = '30_PP4'
  AND dbo.REPORTLookupClassName(ps.oid) = 'CPPipingSystem'   -- names are not unique
ORDER BY pl.ItemName, pr.ItemName;
```

## 6. How to answer a new question

Each step has an MCP tool; the SQL in §2 does the same by hand.

1. Find the **classes** involved: `find_s3d_classes(project, "Pipe Run")` → `CPMPipeRun`.
2. See their **interfaces** (= views): `get_s3d_class_interfaces(project, "CPMPipeRun")`.
3. Find the **properties** asked for: `find_s3d_properties(project, search="Insulation", class_name="CPMPipeRun")`. This gives the view, the column, the data type and the codelist view.
4. Find the **relation views** that connect the classes: `find_s3d_relations(project, class_name=..., search=...)`. Check direction: origin/destination interfaces.
5. Decode coded values: `get_s3d_codelist_values(project, "InsulationMaterial")`.
6. Write the query in the **RDB** and run it with `run_s3d_sql_query`: join `J…` views on `oid`, `X…` views on `oidOrigin`/`oidDestination`, and `CL_…` views on `ValueID`. Filter names by class, and convert units (m → mm).
