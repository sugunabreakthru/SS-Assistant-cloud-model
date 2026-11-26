import json
import logging
import os
import re
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

# Predefined verified schema for Sakthi Sugars MIS_AI database.
# Used when the live SQL Server connection is offline or unreachable (e.g. outside office network / VPN).
_OFFLINE_TABLES: list[dict[str, Any]] = [
    {
        "schema": "dbo",
        "table": "mis_cms_weighment",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "wgt_uid", "type": "INT", "nullable": False},
            {"name": "ReceptionNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "WeightmentNo", "type": "INT", "nullable": True},
            {"name": "ReceptionDate", "type": "DATETIME", "nullable": True},
            {"name": "WeighmentDate", "type": "DATETIME", "nullable": True},
            {"name": "TokenNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "wgt_season", "type": "INT", "nullable": True},
            {"name": "VehicleMOwnerList_UID", "type": "INT", "nullable": True},
            {"name": "GangM_UID", "type": "INT", "nullable": True},
            {"name": "ImportedGang", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Load_PID", "type": "INT", "nullable": True},
            {"name": "RyotM_UID", "type": "INT", "nullable": True},
            {"name": "PlotM_UID", "type": "INT", "nullable": True},
            {"name": "CaneRateM_UID", "type": "INT", "nullable": True},
            {"name": "PlotDistance", "type": "FLOAT", "nullable": True},
            {"name": "AdditionalDistance", "type": "FLOAT", "nullable": True},
            {"name": "TransportRate", "type": "FLOAT", "nullable": True},
            {"name": "Priority", "type": "VARCHAR(20)", "nullable": True},
            {"name": "ReceptionShiftno", "type": "INT", "nullable": True},
            {"name": "BurntCane", "type": "BIT", "nullable": True},
            {"name": "BMTrequired", "type": "VARCHAR(10)", "nullable": True},
            {"name": "TripbasisTransportAmount", "type": "FLOAT", "nullable": True},
            {"name": "InPlatformno", "type": "INT", "nullable": True},
            {"name": "OutPlatformno", "type": "INT", "nullable": True},
            {"name": "InWeightmethod", "type": "VARCHAR(50)", "nullable": True},
            {"name": "OutWeightmethod", "type": "VARCHAR(50)", "nullable": True},
            {"name": "InWeight", "type": "FLOAT", "nullable": True},
            {"name": "OutWeight", "type": "FLOAT", "nullable": True},
            {"name": "BinderWeight", "type": "FLOAT", "nullable": True},
            {"name": "FMatpercentage", "type": "FLOAT", "nullable": True},
            {"name": "Foreignwgtded", "type": "FLOAT", "nullable": True},
            {"name": "NetWeight", "type": "FLOAT", "nullable": True},
            {"name": "Additionalwgt", "type": "FLOAT", "nullable": True},
            {"name": "Tandam", "type": "VARCHAR(20)", "nullable": True},
            {"name": "InDate", "type": "DATETIME", "nullable": True},
            {"name": "OutDate", "type": "DATETIME", "nullable": True},
            {"name": "WeightmentShiftno", "type": "INT", "nullable": True},
            {"name": "StatusID", "type": "INT", "nullable": True},
            {"name": "TripsheetTList_UID", "type": "INT", "nullable": True},
            {"name": "CuttingRate", "type": "FLOAT", "nullable": True},
            {"name": "DieselBunkM_UID", "type": "INT", "nullable": True},
            {"name": "DieselQty", "type": "FLOAT", "nullable": True},
            {"name": "AmtToTransporterAdvicedBySupplier", "type": "FLOAT", "nullable": True},
            {"name": "BrokerCautionDepositRate", "type": "FLOAT", "nullable": True},
            {"name": "BrokerCanePriceT_UID", "type": "INT", "nullable": True},
            {"name": "uym_uid", "type": "INT", "nullable": True},
            {"name": "ryotno", "type": "VARCHAR(50)", "nullable": True},
            {"name": "ryotname", "type": "VARCHAR(150)", "nullable": True},
            {"name": "plotno", "type": "VARCHAR(50)", "nullable": True},
            {"name": "extent", "type": "FLOAT", "nullable": True},
            {"name": "podate", "type": "DATETIME", "nullable": True},
            {"name": "plottype", "type": "VARCHAR(50)", "nullable": True},
            {"name": "divcd", "type": "VARCHAR(20)", "nullable": True},
            {"name": "division", "type": "VARCHAR(100)", "nullable": True},
            {"name": "sectcd", "type": "VARCHAR(20)", "nullable": True},
            {"name": "section", "type": "VARCHAR(100)", "nullable": True},
            {"name": "vil_cd", "type": "VARCHAR(20)", "nullable": True},
            {"name": "village", "type": "VARCHAR(100)", "nullable": True},
            {"name": "taluk", "type": "VARCHAR(100)", "nullable": True},
            {"name": "variety", "type": "VARCHAR(100)", "nullable": True},
            {"name": "PlantRatoon", "type": "VARCHAR(20)", "nullable": True},
            {"name": "pr_date", "type": "DATETIME", "nullable": True},
            {"name": "distance", "type": "FLOAT", "nullable": True},
            {"name": "othermilldistance", "type": "FLOAT", "nullable": True},
            {"name": "vehicleno", "type": "VARCHAR(50)", "nullable": True},
            {"name": "TareWeight", "type": "FLOAT", "nullable": True},
            {"name": "vehtype", "type": "VARCHAR(50)", "nullable": True},
            {"name": "veh_fueltype", "type": "VARCHAR(50)", "nullable": True},
            {"name": "har_size", "type": "VARCHAR(50)", "nullable": True},
            {"name": "plantspacing", "type": "VARCHAR(50)", "nullable": True},
        ],
        "primary_key": ["wgt_uid"],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_Registration",
        "columns": [
            {"name": "COMPANY_CD", "type": "VARCHAR(10)", "nullable": True},
            {"name": "location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "season", "type": "INT", "nullable": True},
            {"name": "PlotM_UID", "type": "INT", "nullable": False},
            {"name": "CaneProcess_UID", "type": "INT", "nullable": True},
            {"name": "DocumentNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "RegisteredDate", "type": "DATETIME", "nullable": True},
            {"name": "UYM_UID", "type": "INT", "nullable": True},
            {"name": "RyotM_UID", "type": "INT", "nullable": True},
            {"name": "PlotNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "PlotType", "type": "VARCHAR(50)", "nullable": True},
            {"name": "VarietyM_UID", "type": "INT", "nullable": True},
            {"name": "OMillPlotcode", "type": "VARCHAR(50)", "nullable": True},
            {"name": "DateOfPlantRatoon", "type": "DATETIME", "nullable": True},
            {"name": "RegisterationPaper", "type": "VARCHAR(50)", "nullable": True},
            {"name": "Addldetails", "type": "VARCHAR(200)", "nullable": True},
            {"name": "FieldName", "type": "VARCHAR(150)", "nullable": True},
            {"name": "PlantRatoon_PID", "type": "INT", "nullable": True},
            {"name": "Distance", "type": "FLOAT", "nullable": True},
            {"name": "Extent", "type": "FLOAT", "nullable": True},
            {"name": "MaturityDate", "type": "DATETIME", "nullable": True},
            {"name": "PhysiologyDate", "type": "DATETIME", "nullable": True},
            {"name": "Soil_PID", "type": "INT", "nullable": True},
            {"name": "Plantspacing_PID", "type": "INT", "nullable": True},
            {"name": "Plantsysid_PID", "type": "INT", "nullable": True},
            {"name": "Nursery_PID", "type": "INT", "nullable": True},
            {"name": "Trail_PID", "type": "INT", "nullable": True},
            {"name": "Intercrop_PID", "type": "INT", "nullable": True},
            {"name": "spltype_PID", "type": "INT", "nullable": True},
            {"name": "Irrigation_PID", "type": "INT", "nullable": True},
            {"name": "Dripflag", "type": "BIT", "nullable": True},
            {"name": "Own_Leased", "type": "VARCHAR(20)", "nullable": True},
            {"name": "PartyBankM_UID", "type": "INT", "nullable": True},
            {"name": "GovtKhataNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "Agreementno", "type": "VARCHAR(50)", "nullable": True},
            {"name": "Clrequiredflag", "type": "BIT", "nullable": True},
            {"name": "BasicDataMList_UID", "type": "INT", "nullable": True},
            {"name": "PlotOverDate", "type": "DATETIME", "nullable": True},
            {"name": "OldUYM_UID", "type": "INT", "nullable": True},
            {"name": "OldPlotID", "type": "INT", "nullable": True},
            {"name": "DivisionM_UID", "type": "INT", "nullable": True},
            {"name": "SectionM_UID", "type": "INT", "nullable": True},
            {"name": "VillageM_UID", "type": "INT", "nullable": True},
            {"name": "CropLoanFeasibility_UID", "type": "INT", "nullable": True},
            {"name": "FertilizerScheduleM_UID", "type": "INT", "nullable": True},
            {"name": "FertilizerPartyM_UID", "type": "INT", "nullable": True},
            {"name": "InsurancePartyM_UID", "type": "INT", "nullable": True},
            {"name": "Insuranceamt", "type": "FLOAT", "nullable": True},
            {"name": "Insuranceno", "type": "VARCHAR(50)", "nullable": True},
            {"name": "Insurancedate", "type": "DATETIME", "nullable": True},
            {"name": "CroploanGenerated", "type": "BIT", "nullable": True},
            {"name": "RowID", "type": "INT", "nullable": True},
            {"name": "CaneProcessStatusID", "type": "INT", "nullable": True},
            {"name": "LandType_PID", "type": "INT", "nullable": True},
            {"name": "Terrian_Road_PID", "type": "INT", "nullable": True},
            {"name": "Ayacutid_PID", "type": "INT", "nullable": True},
            {"name": "Hamlet_UID", "type": "INT", "nullable": True},
            {"name": "Registered_UnitM_UID", "type": "INT", "nullable": True},
            {"name": "PreparedDate", "type": "DATETIME", "nullable": True},
            {"name": "DripType_PID", "type": "INT", "nullable": True},
            {"name": "Zonem_UID", "type": "INT", "nullable": True},
            {"name": "varietycode", "type": "VARCHAR(50)", "nullable": True},
            {"name": "varietyname", "type": "VARCHAR(100)", "nullable": True},
            {"name": "PlantRatoon", "type": "VARCHAR(20)", "nullable": True},
            {"name": "PlantSpacing", "type": "VARCHAR(50)", "nullable": True},
            {"name": "PlantSystem", "type": "VARCHAR(50)", "nullable": True},
            {"name": "SpecialType", "type": "VARCHAR(50)", "nullable": True},
            {"name": "trail", "type": "VARCHAR(50)", "nullable": True},
            {"name": "nursery", "type": "VARCHAR(50)", "nullable": True},
            {"name": "intercrop", "type": "VARCHAR(50)", "nullable": True},
            {"name": "irrigation", "type": "VARCHAR(50)", "nullable": True},
            {"name": "soiltype", "type": "VARCHAR(50)", "nullable": True},
            {"name": "divcd", "type": "VARCHAR(20)", "nullable": True},
            {"name": "division", "type": "VARCHAR(100)", "nullable": True},
            {"name": "sectcd", "type": "VARCHAR(20)", "nullable": True},
            {"name": "section", "type": "VARCHAR(100)", "nullable": True},
            {"name": "vil_cd", "type": "VARCHAR(20)", "nullable": True},
            {"name": "village", "type": "VARCHAR(100)", "nullable": True},
            {"name": "taluk", "type": "VARCHAR(100)", "nullable": True},
        ],
        "primary_key": ["PlotM_UID"],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_Plotwise_Supply",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "season", "type": "VARCHAR(20)", "nullable": True},
            {"name": "PlotNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "PlotM_uid", "type": "INT", "nullable": True},
            {"name": "FarmerNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "Farmer_name", "type": "VARCHAR(150)", "nullable": True},
            {"name": "Division_Name", "type": "VARCHAR(100)", "nullable": True},
            {"name": "Section_Name", "type": "VARCHAR(100)", "nullable": True},
            {"name": "Village_Name", "type": "VARCHAR(100)", "nullable": True},
            {"name": "VarietyName", "type": "VARCHAR(100)", "nullable": True},
            {"name": "PlantRatoon", "type": "VARCHAR(20)", "nullable": True},
            {"name": "Extent", "type": "FLOAT", "nullable": True},
            {"name": "DateOfPlantRatoon", "type": "DATETIME", "nullable": True},
            {"name": "PlotOverDate", "type": "DATETIME", "nullable": True},
            {"name": "Crushed_Qty", "type": "FLOAT", "nullable": True},
            {"name": "Setts_Qty", "type": "FLOAT", "nullable": True},
            {"name": "Diverted_Qty", "type": "FLOAT", "nullable": True},
            {"name": "Total_Qty", "type": "FLOAT", "nullable": True},
            {"name": "Harvester_flag", "type": "VARCHAR(10)", "nullable": True},
            {"name": "SpecialType", "type": "VARCHAR(50)", "nullable": True},
            {"name": "PlantSpacing", "type": "VARCHAR(50)", "nullable": True},
            {"name": "LandType", "type": "VARCHAR(50)", "nullable": True},
            {"name": "SoilType", "type": "VARCHAR(50)", "nullable": True},
            {"name": "IrrigationType", "type": "VARCHAR(50)", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_MD_Registration_Review",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "season", "type": "INT", "nullable": True},
            {"name": "Division_Name", "type": "VARCHAR(100)", "nullable": True},
            {"name": "Section_Name", "type": "VARCHAR(100)", "nullable": True},
            {"name": "Reg_extent", "type": "FLOAT", "nullable": True},
            {"name": "Plant_extent", "type": "FLOAT", "nullable": True},
            {"name": "Ratoon_extent", "type": "FLOAT", "nullable": True},
            {"name": "Bal_extent", "type": "FLOAT", "nullable": True},
            {"name": "Harvested_extent", "type": "FLOAT", "nullable": True},
            {"name": "Est_Yield", "type": "FLOAT", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_FARMER_COUNT_DATA1",
        "columns": [
            {
                        "name": "company_cd",
                        "type": "VARCHAR(3) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": False
            },
            {
                        "name": "location_cd",
                        "type": "VARCHAR(3) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": False
            },
            {
                        "name": "rep_date",
                        "type": "DATETIME",
                        "nullable": True
            },
            {
                        "name": "Group_cd",
                        "type": "VARCHAR(1) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": True
            },
            {
                        "name": "Opening_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "plotover_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "partial_plotover_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "renewal_ratoon_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "renewal_plant_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "new_farmer_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "closing_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "discontined_extent",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "Opening_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "plotover_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "partial_plotover_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "renewal_ratoon_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "renewal_plant_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "new_farmer_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "closing_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "discontined_nos",
                        "type": "DECIMAL(12, 2)",
                        "nullable": False
            },
            {
                        "name": "divcode",
                        "type": "VARCHAR(15) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": False
            },
            {
                        "name": "divname",
                        "type": "VARCHAR(50) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": False
            },
            {
                        "name": "seccode",
                        "type": "VARCHAR(15) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": False
            },
            {
                        "name": "secname",
                        "type": "VARCHAR(50) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": False
            },
            {
                        "name": "empname",
                        "type": "VARCHAR(70) COLLATE \"SQL_Latin1_General_CP1_CI_AS\"",
                        "nullable": False
            }
],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_Target_data",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "season", "type": "INT", "nullable": True},
            {"name": "Target_Type", "type": "VARCHAR(100)", "nullable": True},
            {"name": "Target_Value", "type": "FLOAT", "nullable": True},
            {"name": "Unit", "type": "VARCHAR(50)", "nullable": True},
            {"name": "Target_Date", "type": "DATETIME", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_Setts_Supply_Receipt",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "season", "type": "INT", "nullable": True},
            {"name": "ReceiptNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "ReceiptDate", "type": "DATETIME", "nullable": True},
            {"name": "SupplyDate", "type": "DATETIME", "nullable": True},
            {"name": "Setts_Qty", "type": "FLOAT", "nullable": True},
            {"name": "RyotM_UID", "type": "INT", "nullable": True},
            {"name": "FarmerNo", "type": "VARCHAR(50)", "nullable": True},
            {"name": "FarmerName", "type": "VARCHAR(150)", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_Cane_Divertion",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "season", "type": "INT", "nullable": True},
            {"name": "Divertion_Date", "type": "DATETIME", "nullable": True},
            {"name": "Diverted_Qty", "type": "FLOAT", "nullable": True},
            {"name": "Destination_Mill", "type": "VARCHAR(100)", "nullable": True},
            {"name": "RyotM_UID", "type": "INT", "nullable": True},
            {"name": "PlotNo", "type": "VARCHAR(50)", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_Rainfall_data",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "DocumentDate", "type": "DATETIME", "nullable": True},
            {"name": "Rainfallcms", "type": "FLOAT", "nullable": True},
            {"name": "RainLocation", "type": "VARCHAR(100)", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "MIS_CMS_Plot_DisposalExtent",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Location_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "season", "type": "INT", "nullable": True},
            {"name": "PlotM_UID", "type": "INT", "nullable": True},
            {"name": "Disposal_Type", "type": "VARCHAR(100)", "nullable": True},
            {"name": "Extent", "type": "FLOAT", "nullable": True},
            {"name": "DisposalDate", "type": "DATETIME", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
    {
        "schema": "dbo",
        "table": "Trn_Date_Mst",
        "columns": [
            {"name": "Company_cd", "type": "VARCHAR(10)", "nullable": True},
            {"name": "Trn_Date", "type": "DATETIME", "nullable": True},
            {"name": "FinancialYear", "type": "VARCHAR(50)", "nullable": True},
            {"name": "CrushingSeason", "type": "VARCHAR(50)", "nullable": True},
            {"name": "WeekNo", "type": "INT", "nullable": True},
            {"name": "MonthNo", "type": "INT", "nullable": True},
        ],
        "primary_key": [],
        "foreign_keys": [],
    },
]


class SchemaService:
    """
    Retrieves database metadata from Microsoft SQL Server.

    Also provides lightweight relevance-based schema retrieval
    so that only tables/columns related to a user's question
    are sent to the LLM.
    """

    def __init__(self, engine: Engine | None = None):
        self.engine = engine
        self._cached_schema: dict[str, Any] | None = None

    # ============================================================
    # SCHEMAS
    # ============================================================

    def get_schemas(self) -> list[str]:
        """
        Retrieve available database schemas.
        """

        if self.engine is None:
            return []

        inspector = inspect(self.engine)

        return inspector.get_schema_names()

    # ============================================================
    # TABLES
    # ============================================================

    def get_tables(self) -> list[dict[str, str]]:
        """
        Retrieve all user tables from all schemas.
        """

        if self.engine is None:
            return []

        inspector = inspect(self.engine)

        tables: list[dict[str, str]] = []

        for schema_name in inspector.get_schema_names():

            # Ignore SQL Server system schemas
            if schema_name in {
                "sys",
                "INFORMATION_SCHEMA",
            }:
                continue

            for table_name in inspector.get_table_names(
                schema=schema_name
            ):
                tables.append(
                    {
                        "schema": schema_name,
                        "table": table_name,
                    }
                )

        return tables

    # ============================================================
    # VIEWS
    # ============================================================

    def get_views(self) -> list[dict[str, str]]:
        """
        Retrieve all user views from all schemas.
        """

        if self.engine is None:
            return []

        inspector = inspect(self.engine)

        views: list[dict[str, str]] = []

        for schema_name in inspector.get_schema_names():

            # Ignore SQL Server system schemas
            if schema_name in {
                "sys",
                "INFORMATION_SCHEMA",
            }:
                continue

            for view_name in inspector.get_view_names(
                schema=schema_name
            ):
                views.append(
                    {
                        "schema": schema_name,
                        "view": view_name,
                    }
                )

        return views

    # ============================================================
    # TABLE SCHEMA
    # ============================================================

    def get_table_schema(
        self,
        schema_name: str,
        table_name: str,
    ) -> dict[str, Any]:
        """
        Retrieve detailed metadata for one table.
        """

        if self.engine is None:
            return {}

        inspector = inspect(self.engine)

        columns = inspector.get_columns(
            table_name,
            schema=schema_name,
        )

        primary_key = inspector.get_pk_constraint(
            table_name,
            schema=schema_name,
        )

        foreign_keys = inspector.get_foreign_keys(
            table_name,
            schema=schema_name,
        )

        return {
            "schema": schema_name,
            "table": table_name,

            "columns": [
                {
                    "name": column["name"],
                    "type": str(column["type"]),
                    "nullable": column.get("nullable"),
                }
                for column in columns
            ],

            "primary_key": primary_key.get(
                "constrained_columns",
                [],
            ),

            "foreign_keys": [
                {
                    "columns": fk.get(
                        "constrained_columns",
                        [],
                    ),
                    "references_schema": fk.get(
                        "referred_schema"
                    ),
                    "references_table": fk.get(
                        "referred_table"
                    ),
                    "references_columns": fk.get(
                        "referred_columns",
                        [],
                    ),
                }
                for fk in foreign_keys
            ],
        }

    # ============================================================
    # COMPLETE SCHEMA
    # ============================================================

    @staticmethod
    def _get_offline_schema() -> dict[str, Any]:
        """
        Return the pre-configured offline schema when SQL Server is unreachable.
        Uses verified live_schema.json dump if available, else _OFFLINE_TABLES fallback.
        """
        json_path = os.path.join(os.path.dirname(__file__), "live_schema.json")
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    tables = json.load(f)
                return {
                    "database_connected": False,
                    "offline_mode": True,
                    "schemas": ["dbo"],
                    "tables": tables,
                    "views": [],
                }
            except Exception:
                pass

        return {
            "database_connected": False,
            "offline_mode": True,
            "schemas": ["dbo"],
            "tables": _OFFLINE_TABLES,
            "views": [],
        }

    def get_schema(self, force_refresh: bool = False) -> dict[str, Any]:
        """
        Retrieve the complete database schema (cached after first fetch).
        Falls back to verified offline schema if the database is unreachable.

        This is used by:
            GET /api/schema
        """
        if self._cached_schema is not None and not force_refresh:
            return self._cached_schema

        if self.engine is None:
            self._cached_schema = self._get_offline_schema()
            return self._cached_schema

        try:
            schemas = self.get_schemas()
            tables = self.get_tables()
            views = self.get_views()
            inspector = inspect(self.engine)

            detailed_tables: list[dict[str, Any]] = []

            for table in tables:
                detailed_tables.append(
                    self.get_table_schema(
                        schema_name=table["schema"],
                        table_name=table["table"],
                    )
                )

            detailed_views: list[dict[str, Any]] = []
            for view in views:
                try:
                    columns = inspector.get_columns(
                        view["view"],
                        schema=view["schema"],
                    )
                except Exception as exc:
                    logger.warning(
                        "Could not inspect columns for view %s.%s: %s",
                        view["schema"],
                        view["view"],
                        exc,
                    )
                    columns = []
                detailed_views.append(
                    {
                        **view,
                        "columns": [
                            {
                                "name": column["name"],
                                "type": str(column["type"]),
                                "nullable": column.get("nullable"),
                            }
                            for column in columns
                        ],
                    }
                )

            self._cached_schema = {
                "database_connected": True,
                "schemas": schemas,
                "tables": detailed_tables,
                "views": detailed_views,
            }
            return self._cached_schema
        except Exception as exc:
            logger.warning(
                f"Live database schema inspection failed ({exc}). "
                "Using verified offline Sakthi Sugars schema cache."
            )
            self._cached_schema = self._get_offline_schema()
            return self._cached_schema



    # ============================================================
    # TEXT TOKENIZATION
    # ============================================================

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        """
        Convert text into searchable lowercase tokens.

        Handles:
            total cane crushed
            cane_crushing
            CaneCrushing
            cane-crushing

        Example:
            "Total Cane Crushed 2024"

        becomes:
            {"total", "cane", "crushed", "2024"}
        """

        if not text:
            return set()

        # Handle CamelCase:
        # CaneCrushing -> Cane Crushing
        text = re.sub(
            r"([a-z0-9])([A-Z])",
            r"\1 \2",
            text,
        )

        # Replace separators with spaces
        text = re.sub(
            r"[_\-/]+",
            " ",
            text,
        )

        tokens = re.findall(
            r"[a-zA-Z0-9]+",
            text.lower(),
        )

        # Common question words that don't help
        stop_words = {
            "a",
            "an",
            "the",
            "is",
            "are",
            "was",
            "were",
            "be",
            "been",
            "being",
            "what",
            "which",
            "who",
            "when",
            "where",
            "why",
            "how",
            "many",
            "much",
            "does",
            "do",
            "did",
            "can",
            "could",
            "would",
            "should",
            "show",
            "give",
            "get",
            "me",
            "please",
            "tell",
            "list",
            "find",
            "for",
            "from",
            "with",
            "and",
            "or",
            "of",
            "to",
            "in",
            "on",
            "at",
            "by",
            "as",
            "during",
        }

        return {
            token
            for token in tokens
            if len(token) > 1
            and token not in stop_words
        }

    # ============================================================
    # RELEVANT SCHEMA
    # ============================================================

    def get_relevant_schema(
        self,
        question: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """
        Find the most relevant tables for a user's question.
        Uses table-specific knowledge retriever to select authoritative tables.
        """
        # 1. Prefer KnowledgeRetriever table selection
        try:
            from knowledge_base.knowledge_retriever import knowledge_retriever
            retrieval = knowledge_retriever.retrieve_for_question(question)
            if retrieval.get("matched", False):
                selected_ids = {tid.lower() for tid in retrieval.get("selected_table_ids", [])}
                schema_data = self.get_schema()
                selected_tables = []
                for table in schema_data.get("tables", []):
                    t_name = table.get("table", "").lower()
                    if t_name in selected_ids or t_name.replace("dbo.", "") in selected_ids:
                        selected_tables.append(table)
                if selected_tables:
                    return selected_tables
        except Exception as exc:
            logger.debug(f"KnowledgeRetriever schema selection fallback: {exc}")

        question_tokens = self._tokenize(question)

        if not question_tokens:
            return []

        # Get schema (live or offline cache)
        schema_data = self.get_schema()

        candidates: list[dict[str, Any]] = []

        for table in schema_data.get("tables", []):

            schema_name = table.get(
                "schema",
                "",
            )

            table_name = table.get(
                "table",
                "",
            )

            columns = table.get(
                "columns",
                [],
            )

            # Tokens from table name
            table_tokens = self._tokenize(
                table_name
            )

            score = 0

            matched_table_tokens: set[str] = set()
            matched_column_tokens: set[str] = set()

            # ------------------------------------------------
            # TABLE NAME MATCHING
            # ------------------------------------------------

            for question_token in question_tokens:

                for table_token in table_tokens:

                    # Exact table token
                    if question_token == table_token:

                        score += 10

                        matched_table_tokens.add(
                            question_token
                        )

                    # Partial table token
                    elif (
                        question_token in table_token
                        or table_token in question_token
                    ):

                        score += 5

                        matched_table_tokens.add(
                            question_token
                        )

            # ------------------------------------------------
            # COLUMN NAME MATCHING
            # ------------------------------------------------

            for column in columns:

                column_name = column.get(
                    "name",
                    "",
                )

                column_tokens = self._tokenize(
                    column_name
                )

                for question_token in question_tokens:

                    for column_token in column_tokens:

                        # Exact column token
                        if question_token == column_token:

                            score += 4

                            matched_column_tokens.add(
                                question_token
                            )

                        # Partial column token
                        elif (
                            question_token in column_token
                            or column_token in question_token
                        ):

                            score += 2

                            matched_column_tokens.add(
                                question_token
                            )

            # ------------------------------------------------
            # DOMAIN-SPECIFIC BOOSTING
            # ------------------------------------------------
            t_lower = table_name.lower()
            q_lower = question.lower()

            if any(k in q_lower for k in [
                "crush", "weigh", "cane supply", "cane supplied", "total cane supplied",
                "toal cane supplied", "supplied", "broker", "other mill", "othermill", "oth.mill",
                "registered supply", "unregistered supply", "financial season", "completed season",
                "net weight", "tonnes", "production"
            ]):
                if "weighment" in t_lower:
                    score += 50
                elif "plotwise" in t_lower:
                    if not any(y in q_lower for y in ["yield", "spacing", "harvester", "harvest_flag", "har_flag"]):
                        score = max(0, score - 20)
                    else:
                        score += 15

            if any(k in q_lower for k in ["target", "achievement"]):
                if "target" in t_lower:
                    score += 40
                elif "registration" in t_lower:
                    score += 25

            if any(k in q_lower for k in ["farmer history", "ryot history", "plot history", "farmer performance", "farmer plot", "plots of farmer", "grower history", "unsupplied plots", "no supply"]):
                if "plotwise" in t_lower:
                    score += 55
                elif "weighment" in t_lower:
                    score += 45
                elif "registration" in t_lower:
                    score += 40
                elif "farmer_count" in t_lower:
                    score = max(0, score - 20)
            elif any(k in q_lower for k in ["farmer", "ryot", "grower"]):
                if any(k in q_lower for k in ["closing", "active", "discontinued", "exit", "left", "new farmer"]):
                    if "farmer_count" in t_lower:
                        score += 50
                    elif "registration" in t_lower:
                        score += 15
                elif any(k in q_lower for k in ["registered", "registration", "unit", "division", "section", "village", "how many", "count"]):
                    if "registration" in t_lower:
                        score += 60
                    elif "plotwise" in t_lower:
                        score += 15
                    elif "weighment" in t_lower:
                        score += 15
                    elif "farmer_count" in t_lower:
                        score = max(0, score - 20)
                else:
                    if "registration" in t_lower:
                        score += 45
                    elif "plotwise" in t_lower:
                        score += 25
                    elif "weighment" in t_lower:
                        score += 20
                    elif "farmer_count" in t_lower:
                        score = max(0, score - 20)

            if any(k in q_lower for k in ["village", "villages", "section", "sections", "division", "divisions"]):
                if not any(k in q_lower for k in ["crush", "weigh", "yield", "supply", "rainfall", "rain", "perished"]):
                    if "registration" in t_lower:
                        score += 35

            if any(k in q_lower for k in ["registration", "registered", "acreage", "planted", "extent"]):
                if "registration" in t_lower:
                    score += 40

            if any(k in q_lower for k in ["divert", "diversion"]):
                if "divertion" in t_lower or "diversion" in t_lower:
                    score += 40

            if any(k in q_lower for k in ["sett", "seed"]):
                if "setts" in t_lower:
                    score += 40

            # Balance Area (Standing Crop): MUST prioritize MIS_CMS_Registration and Review table
            if any(k in q_lower for k in ["balance area", "bal_extent", "standing crop", "unharvested", "balance cane", "standing cane"]):
                if "registration" in t_lower and "review" not in t_lower:
                    score += 50
                elif "registration_review" in t_lower or "md_registration" in t_lower:
                    score += 45
                elif "farmer_count" in t_lower:
                    # Closing area is NOT balance area! Suppress farmer_count for balance area
                    score = max(0, score - 30)

            # Closing Area (Closing Extent): MUST prioritize MIS_CMS_FARMER_COUNT_DATA1
            if any(k in q_lower for k in ["closing area", "closing extent"]):
                if "farmer_count" in t_lower:
                    score += 55
                elif "registration_review" in t_lower or "md_registration" in t_lower:
                    score = max(0, score - 15)

            # Disposal / Perished / Loss
            if any(k in q_lower for k in ["disposal", "disposed", "perished", "crop loss", "odextent"]):
                if "disposalextent" in t_lower or "disposal" in t_lower:
                    score += 50

            if any(k in q_lower for k in ["yield", "average yield", "yield slab", "high yield"]):
                if "plotwise" in t_lower:
                    score += 40
                elif "weighment" in t_lower:
                    score += 15

            if any(k in q_lower for k in ["harvest_flag", "harvest_flags", "harvester_flag", "harvester flag", "harvest flag", "harvest flags", "mechanized", "mechanised", "facilitating mechanized", "eligible for mechanized", "machine harvesting", "manual harvesting", "spacing", "4.5"]):
                if "plotwise" in t_lower:
                    score += 45
                elif "registration" in t_lower:
                    score += 20
                elif "weighment" in t_lower:
                    score += 15

            if any(k in q_lower for k in ["drip", "borewell", "irrigation", "crop loan", "fertilizer loan"]):
                if "registration" in t_lower:
                    score += 30
                elif "plotwise" in t_lower:
                    score += 15
                elif "weighment" in t_lower:
                    score += 10

            # Cane Age: Needs MIS_CMS_Registration (RegisteredDate) and mis_cms_weighment (WeighmentDate)
            if any(k in q_lower for k in ["cane age", "age of cane", "average age", "various ages", "age"]):
                if "registration" in t_lower:
                    score += 50
                if "weighment" in t_lower and any(k in q_lower for k in ["crush", "crushed", "weigh", "selected date", "period", "variety"]):
                    score += 55

            if any(k in q_lower for k in ["exit farmer", "discontinued", "left"]):
                if "farmer_count" in t_lower:
                    score += 35
                elif "plotwise" in t_lower:
                    score += 20

            # Unit queries: If query mentions units but NOT diversion, do not boost diversion table
            if ("divertion" in t_lower or "diversion" in t_lower) and not any(k in q_lower for k in ["divert", "diversion"]):
                score = max(0, score - 25)

            # ------------------------------------------------
            # STORE MATCH
            # ------------------------------------------------
            if score > 0:


                candidates.append(
                    {
                        "score": score,
                        "schema": schema_name,
                        "table": table_name,
                        "columns": columns,
                        "primary_key": table.get(
                            "primary_key",
                            [],
                        ),
                        "foreign_keys": table.get(
                            "foreign_keys",
                            [],
                        ),
                        "matched_table_tokens": sorted(
                            matched_table_tokens
                        ),
                        "matched_column_tokens": sorted(
                            matched_column_tokens
                        ),
                    }
                )

        # Highest score first
        candidates.sort(
            key=lambda item: (
                item["score"],
                len(item.get("matched_table_tokens", [])),
                len(item.get("matched_column_tokens", [])),
            ),
            reverse=True,
        )

        return candidates[:top_k]

    # ============================================================
    # RELEVANT SCHEMA CONTEXT FOR QWEN
    # ============================================================

    def build_relevant_schema_context(
        self,
        question: str,
        top_k: int = 5,
    ) -> str:
        """
        Build a compact schema context for Qwen3.

        Only the most relevant tables and their metadata
        are included.
        """

        relevant_tables = self.get_relevant_schema(
            question=question,
            top_k=top_k,
        )

        if not relevant_tables:

            return (
                "No relevant tables were found in the "
                "database schema."
            )

        context_parts: list[str] = []

        context_parts.append(
            "RELEVANT DATABASE SCHEMA:"
        )

        context_parts.append("")

        for table in relevant_tables:
            schema_name = table.get("schema", "")
            table_name = table.get("table", "")
            cols = []
            skip_internal_cols = {
                "ImportedGang", "Priority", "ReceptionShiftno", "BMTrequired", "TripbasisTransportAmount",
                "InPlatformno", "OutPlatformno", "InWeightmethod", "OutWeightmethod", "InWeight", "OutWeight",
                "BinderWeight", "FMatpercentage", "Foreignwgtded", "Additionalwgt", "Tandam", "InDate", "OutDate",
                "WeightmentShiftno", "StatusID", "TripsheetTList_UID", "CuttingRate", "DieselBunkM_UID",
                "AmtToTransporterAdvicedBySupplier", "BrokerCautionDepositRate", "BrokerCanePriceT_UID",
                "distance", "othermilldistance", "TareWeight", "veh_fueltype"
            }
            table_doc = {}
            try:
                from app.schema.excel_metadata_service import excel_metadata_service
                table_doc = excel_metadata_service.get_table_columns(table_name)
            except Exception:
                pass

            for c in table.get("columns", []):
                cname = c.get("name", "")
                if cname in skip_internal_cols:
                    continue
                if (cname.endswith(("_PID", "_UID")) or cname.startswith("uym_")) and cname not in {"PlotM_UID", "RyotM_UID", "PlotM_uid", "wgt_uid"}:
                    continue
                ctype = str(c.get("type", ""))
                # Strip verbose SQL Server collation to conserve tokens
                ctype = re.sub(r'\s+COLLATE\s+"[^"]+"', '', ctype, flags=re.IGNORECASE)
                ctype = re.sub(r'\s+COLLATE\s+\S+', '', ctype, flags=re.IGNORECASE)
                c_meta = table_doc.get(cname.lower())
                c_extra = ""
                if c_meta:
                    desc = c_meta.get("description", "").strip()
                    if desc:
                        short_desc = (desc[:48] + "...") if len(desc) > 51 else desc
                        c_extra = f" /* {short_desc} */"
                cols.append(f"{cname} {ctype}{c_extra}")
            cols_str = ", ".join(cols)
            context_parts.append(f"TABLE {schema_name}.{table_name} ({cols_str})")

            pk = table.get("primary_key", [])
            if pk:
                context_parts.append(f"  PRIMARY KEY: {', '.join(pk)}")

            fks = table.get("foreign_keys", [])
            for fk in fks:
                cols_fk = ", ".join(fk.get("columns", []))
                ref_sch = fk.get("references_schema") or ""
                ref_tbl = fk.get("references_table") or ""
                ref_col = ", ".join(fk.get("references_columns", []))
                ref_obj = f"{ref_sch}.{ref_tbl}" if ref_sch else ref_tbl
                context_parts.append(f"  FK: {cols_fk} -> {ref_obj}({ref_col})")

        return "\n".join(context_parts)
