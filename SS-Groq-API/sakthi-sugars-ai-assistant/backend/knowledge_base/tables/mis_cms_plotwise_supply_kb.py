"""
Table Knowledge Base: dbo.MIS_CMS_Plotwise_Supply
Authoritative plot-level agricultural yield per acre, disposal breakdown, and mechanized harvesting eligibility.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_Plotwise_Supply",
    "table_identifier": "mis_cms_plotwise_supply",
    "purpose": "Plot-level agricultural survey records tracking cane yield per acre (Crushed_Qty / Extent in Tonnes/Acre), plot disposal breakdown across crushed, diverted, and seed setts quantities, high-yield farmers (>40T/acre), and field eligibility for mechanized harvesting (Harvester_flag = 'H').",
    "primary_key": [],
    "foreign_keys": [],
    "row_granularity": "One row per surveyed sugarcane plot per season.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code: 'SNR' (Unit 1), 'SGA' (Unit 2), 'MOD' (Unit 4)."},
        "season": {"type": "VARCHAR(20)", "nullable": True, "description": "Operating season (values: '2022', '2023', '2024', '2025'). Stored as VARCHAR text."},
        "DivCode": {"type": "VARCHAR(20)", "nullable": True, "description": "Division code."},
        "Division_Name": {"type": "VARCHAR(100)", "nullable": True, "description": "Division name (e.g. 'BHAVANI', 'SAKTHINAGAR')."},
        "SecCode": {"type": "VARCHAR(20)", "nullable": True, "description": "Section code."},
        "Section_Name": {"type": "VARCHAR(100)", "nullable": True, "description": "Section name."},
        "FarmerNo": {"type": "VARCHAR(50)", "nullable": True, "description": "Farmer code number. In this table it is FarmerNo (NOT ryotno)."},
        "Farmer_name": {"type": "VARCHAR(150)", "nullable": True, "description": "Farmer name. In this table it is Farmer_name (NOT ryotname)."},
        "PlotM_uid": {"type": "INT", "nullable": True, "description": "Surrogate master plot ID."},
        "PlotNo": {"type": "VARCHAR(50)", "nullable": True, "description": "Plot identifier."},
        "PlotType": {"type": "VARCHAR(50)", "nullable": True, "description": "Plot type ('REGISTERED', etc.)."},
        "DateOfPlantRatoon": {"type": "DATETIME", "nullable": True, "description": "Planting or ratoon crop initiation date."},
        "PlotOverDate": {"type": "DATETIME", "nullable": True, "description": "Harvest completion date."},
        "Extent": {"type": "FLOAT", "nullable": True, "description": "Plot area in ACRES."},
        "PlantRatoon": {"type": "VARCHAR(20)", "nullable": True, "description": "Crop cycle ('P' for Plant, 'R-1', 'R-2', etc.)."},
        "VarietyName": {"type": "VARCHAR(100)", "nullable": True, "description": "Sugarcane variety name."},
        "Crushed_Qty": {"type": "FLOAT", "nullable": True, "description": "Sugarcane delivered for mill crushing in Tonnes."},
        "Diverted_Qty": {"type": "FLOAT", "nullable": True, "description": "Sugarcane diverted to other mills in Tonnes."},
        "Setts_Qty": {"type": "FLOAT", "nullable": True, "description": "Sugarcane cut for seed setts in Tonnes."},
        "Total_Qty": {"type": "FLOAT", "nullable": True, "description": "Total plot disposal (Crushed + Diverted + Setts) in Tonnes."},
        "Harvester_flag": {"type": "VARCHAR(10)", "nullable": True, "description": "Mechanized harvester eligibility flag: 'H' = Harvester eligible, 'M' = Manual only. Verified value is 'H'."},
        "PlantSpacing": {"type": "VARCHAR(50)", "nullable": True, "description": "Row planting spacing text (e.g. '4.5 FEET', '5 FEET', 'PIT')."},
        "SpecialType": {"type": "VARCHAR(50)", "nullable": True, "description": "Special harvest classification ('Mechanical-Harvest' vs 'Manual-Harvest')."},
        "soiltype": {"type": "VARCHAR(50)", "nullable": True, "description": "Soil type."},
        "irrigation": {"type": "VARCHAR(50)", "nullable": True, "description": "Irrigation type."},
    },

    "business_terms": [
        "plotwise yield", "average yield", "yield per acre", "tonnes per acre", "high yield", "consistently high yields",
        "yield slab", "plot disposal", "crushed qty", "diverted qty", "setts qty",
        "mechanized harvesting", "harvester_flag", "eligible for mechanized harvesting", "spacing >= 4.5 ft",
        "sectionwise figures - cane supplied - extent - avg yield"
    ],

    "verified_metrics": {
        "average_yield_per_acre": "ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) in Tonnes/Acre",
        "total_crushed_qty": "SUM(P.Crushed_Qty) in Tonnes",
        "total_diverted_qty": "SUM(P.Diverted_Qty) in Tonnes",
        "total_setts_qty": "SUM(P.Setts_Qty) in Tonnes",
        "total_plot_disposal": "SUM(P.Total_Qty) in Tonnes",
        "plot_crop_age_days": "DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))) in Days",
        "avg_crop_age_days": "ROUND(AVG(DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))) * 1.0), 0) in Days",
        "mechanized_eligible_field_count": "COUNT(DISTINCT P.PlotNo) WHERE P.Harvester_flag = 'H'",
    },

    "valid_filters": [
        "Location_cd ('SNR', 'SGA', 'MOD')",
        "season ('2022', '2023', '2024', '2025')",
        "Division_Name / DivCode",
        "Section_Name / SecCode",
        "FarmerNo", "Harvester_flag ('H', 'M')",
        "PlantSpacing"
    ],

    "aggregation_rules": [
        "AVERAGE YIELD: SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0) in Tonnes/Acre.",
        "COUNTING FIELDS / PLOTS: COUNT(DISTINCT P.PlotNo).",
        "YIELD SLAB GROUPING: Calculate plot yield (Crushed_Qty / NULLIF(Extent, 0)) in a CTE first. Aggregate functions are forbidden in GROUP BY (SQL Server Error 144).",
        "CANE AGE VS CROP TYPE (CRITICAL): NEVER confuse Age with Crop Type (PlantRatoon)! PlantRatoon ('P', 'R-1', 'R-2', etc.) is Crop Type (Plant vs Ratoon). Cane Age is the duration in DAYS calculated from DateOfPlantRatoon to PlotOverDate (or GETDATE()). When the user asks for age, cane age, or Variety - Age - Yield Slab, calculate and return age in DAYS (e.g. ROUND(AVG(DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))) * 1.0), 0) AS AvgAgeInDays) or age slabs based on days ('< 300 Days', '300-360 Days', '> 360 Days'). NEVER return Plant or Ratoon for Age!",
        "FARMER COLUMNS: Column names are FarmerNo and Farmer_name (NOT ryotno or ryotname).",
    ],

    "common_mistakes": [
        "USING CROP TYPE (PlantRatoon) AS AGE: PlantRatoon ('P', 'R-1', 'R-2') is Crop Type, NOT Age! Age must be calculated in DAYS from DateOfPlantRatoon.",
        "AUTHORITATIVE FOR COMBINED CANE SUPPLY + EXTENT + YIELD: When questions ask for Cane Supplied, Extent, and Yield together (e.g. past 5 years cane supplied, extent and yield of the 3 units), ALWAYS query dbo.MIS_CMS_Plotwise_Supply! It contains both Crushed_Qty and Extent at the plot level, giving accurate mathematical yields without inflated acreages. Do NOT query mis_cms_weighment or MIS_CMS_Registration for Yield.",
        "USING WRONG FARMER COLUMNS: Writing ryotno instead of FarmerNo, or ryotname instead of Farmer_name.",
        "ERROR 144 IN GROUP BY: Placing SUM(Crushed_Qty) in CASE inside GROUP BY. Use a CTE instead.",
        "WRONG HARVESTER FLAG: Writing Harvester_flag = '1' or 'Y'. The verified database value is 'H'.",
    ],

    "sql_examples": [
        {
            "description": "Past 5 Financial Years Cane Supplied, Extent, and Yield of the 3 Units",
            "sql": "SELECT CASE WHEN MONTH(P.DateOfPlantRatoon) >= 4 THEN CONCAT(YEAR(P.DateOfPlantRatoon), '-', RIGHT(CAST(YEAR(P.DateOfPlantRatoon) + 1 AS VARCHAR(4)), 2)) ELSE CONCAT(YEAR(P.DateOfPlantRatoon) - 1, '-', RIGHT(CAST(YEAR(P.DateOfPlantRatoon) AS VARCHAR(4)), 2)) END AS FinancialYear, CASE P.Location_cd WHEN 'SNR' THEN 'Unit 1 (Sakthinagar)' WHEN 'SGA' THEN 'Unit 2 (Sivaganga)' WHEN 'MOD' THEN 'Unit 4 (Modakurichi)' ELSE P.Location_cd END AS Unit, ROUND(SUM(P.Crushed_Qty), 2) AS CaneSupplied_Tonnes, ROUND(SUM(P.Extent), 2) AS Extent_Acres, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS Yield_TonnesPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.DateOfPlantRatoon IS NOT NULL GROUP BY CASE WHEN MONTH(P.DateOfPlantRatoon) >= 4 THEN CONCAT(YEAR(P.DateOfPlantRatoon), '-', RIGHT(CAST(YEAR(P.DateOfPlantRatoon) + 1 AS VARCHAR(4)), 2)) ELSE CONCAT(YEAR(P.DateOfPlantRatoon) - 1, '-', RIGHT(CAST(YEAR(P.DateOfPlantRatoon) AS VARCHAR(4)), 2)) END, P.Location_cd ORDER BY FinancialYear DESC, Unit ASC;"
        },
        {
            "description": "Average yield by division and section for latest season",
            "sql": "SELECT P.Location_cd AS UnitCode, P.Division_Name, P.Section_Name, ROUND(SUM(P.Extent), 2) AS TotalExtentAcres, ROUND(SUM(P.Crushed_Qty), 2) AS CaneSuppliedTonnes, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYieldPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply) GROUP BY P.Location_cd, P.Division_Name, P.Section_Name ORDER BY AvgYieldPerAcre DESC;"
        },
        {
            "description": "Fields facilitating mechanized harvesting with spacing >= 4.5 ft",
            "sql": "SELECT COUNT(DISTINCT P.PlotNo) AS TargetedFieldsForMechanizedHarvesting FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET');"
        },
        {
            "description": "Ryots / Farmers with consistently high yields (> 40T/acre)",
            "sql": "SELECT P.FarmerNo, P.Farmer_name, COUNT(DISTINCT P.PlotNo) AS TotalPlots, SUM(P.Extent) AS TotalExtentAcres, SUM(P.Crushed_Qty) AS TotalCrushedTonnes, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYieldPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Extent > 0 AND P.Crushed_Qty > 0 GROUP BY P.FarmerNo, P.Farmer_name HAVING (SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0)) > 40 ORDER BY AvgYieldPerAcre DESC;"
        }
    ],

    "duplicate_warnings": "Plotwise records have one row per surveyed plot. Count distinct plots using COUNT(DISTINCT P.PlotNo)."
}

