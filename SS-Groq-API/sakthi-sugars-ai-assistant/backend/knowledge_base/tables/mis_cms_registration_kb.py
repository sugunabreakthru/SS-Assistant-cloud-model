"""
Table Knowledge Base: dbo.MIS_CMS_Registration
Authoritative farmer registrations, registered cane extent, standing crop balance area, and planting infrastructure.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_Registration",
    "table_identifier": "mis_cms_registration",
    "purpose": "Authoritative master agreement registry for sugarcane farmer registrations, committed acreage/extent, cane varieties, plant/ratoon stages, standing crop balance area, irrigation facilities, and agricultural loans.",
    "primary_key": ["PlotM_UID"],
    "foreign_keys": [],
    "row_granularity": "One row per registered sugarcane plot agreement.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "PlotM_UID": {"type": "INT", "nullable": False, "description": "Primary key unique plot agreement ID."},
        "COMPANY_CD": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code: 'SNR' (Unit 1 - Sakthinagar), 'SGA' (Unit 2 - Sivaganga), 'MOD' (Unit 4 - Modakurichi)."},
        "season": {"type": "DECIMAL(38,0)", "nullable": True, "description": "Registration planting season (values: 2017, 2022, 2023, 2024, 2025, 2026). Latest season is 2026."},
        "RyotM_UID": {"type": "INT", "nullable": True, "description": "Master farmer ID. Use COUNT(DISTINCT R.RyotM_UID) to count unique registered farmers."},
        "PlotNo": {"type": "VARCHAR(50)", "nullable": True, "description": "Plot agreement number."},
        "PlotType": {"type": "VARCHAR(50)", "nullable": True, "description": "Registration agreement plot type."},
        "RegisteredDate": {"type": "DATETIME", "nullable": True, "description": "Date agreement was registered with factory."},
        "DateOfPlantRatoon": {"type": "DATETIME", "nullable": True, "description": "Date sugarcane was planted or ratoon initiated."},
        "PlotOverDate": {"type": "DATETIME", "nullable": True, "description": "Harvest completion date. '1900-01-01' means plot is unharvested standing crop."},
        "Extent": {"type": "FLOAT", "nullable": True, "description": "Registered cane area in ACRES."},
        "varietyname": {"type": "VARCHAR(100)", "nullable": True, "description": "Sugarcane botanical variety name (e.g. 'CO 86032', 'COC 13339')."},
        "varietycode": {"type": "VARCHAR(50)", "nullable": True, "description": "Variety code."},
        "PlantRatoon": {"type": "VARCHAR(20)", "nullable": True, "description": "Crop cycle: 'P' (Plant cane), 'R-1', 'R-2', 'R-3', 'R-4' (Ratoon stages)."},
        "PlantSpacing": {"type": "VARCHAR(50)", "nullable": True, "description": "Row planting spacing text in feet (e.g. '4 FEET', '4.5 FEET', '5 FEET', 'PIT')."},
        "Dripflag": {"type": "BIT", "nullable": True, "description": "Drip irrigation facility flag: 1 = Drip installed, 0 = No drip."},
        "irrigation": {"type": "VARCHAR(50)", "nullable": True, "description": "Irrigation source ('BORE WELL', 'OPEN WELL', 'CANAL BAILING', etc.)."},
        "soiltype": {"type": "VARCHAR(50)", "nullable": True, "description": "Soil classification type ('BLACK SOIL', 'RED SOIL', etc.)."},
        "division": {"type": "VARCHAR(100)", "nullable": True, "description": "Geographic farming division name (e.g. 'BHAVANI', 'ANTHIYUR', 'MILL SITE')."},
        "divcd": {"type": "VARCHAR(20)", "nullable": True, "description": "Division code."},
        "section": {"type": "VARCHAR(100)", "nullable": True, "description": "Section name."},
        "sectcd": {"type": "VARCHAR(20)", "nullable": True, "description": "Section code (e.g. '011')."},
        "village": {"type": "VARCHAR(100)", "nullable": True, "description": "Revenue village name."},
        "vil_cd": {"type": "VARCHAR(20)", "nullable": True, "description": "Village code."},
        "taluk": {"type": "VARCHAR(100)", "nullable": True, "description": "Taluk name."},
        "Distance": {"type": "FLOAT", "nullable": True, "description": "Distance from field to factory in km."},
        "CropLoanFeasibility_UID": {"type": "INT", "nullable": True, "description": "Agricultural crop loan ID (NOT NULL = Loan facilitated)."},
        "FertilizerScheduleM_UID": {"type": "INT", "nullable": True, "description": "Fertilizer loan schedule ID."},
        "SpecialType": {"type": "VARCHAR(50)", "nullable": True, "description": "Special harvest type: 'Mechanical-Harvest' vs 'Manual-Harvest'."},
    },

    "business_terms": [
        "registered farmers", "how many farmers are registered", "registered cane extent", "registered area",
        "acreage", "extent", "standing crop", "balance area", "unharvested area", "cane agreements",
        "drip facility", "drip irrigation", "plant cane", "ratoon cane", "crop loan",
        "financial year", "seasonal year", "fy", "sy", "planting extent", "ratoon extent",
        "financial year-wise", "seasonal year-wise", "financial year-wise extent", "seasonal year-wise extent"
    ],

    "verified_metrics": {
        "registered_farmers_count": "COUNT(DISTINCT R.RyotM_UID)",
        "registered_plots_count": "COUNT(DISTINCT R.PlotM_UID)",
        "total_registered_extent": "SUM(R.Extent) in Acres",
        "standing_crop_balance_area": "SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END) in Acres",
        "harvested_plotover_extent": "SUM(CASE WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END) in Acres",
        "drip_farmers_count": "COUNT(DISTINCT CASE WHEN R.Dripflag = 1 THEN R.RyotM_UID END)",
        "large_ryots_with_drip": "Ryots with SUM(Extent) > 5.0 and MAX(CASE WHEN Dripflag = 1 THEN 1 ELSE 0 END) = 1 in the selected season",
        "large_ryots_without_drip": "Ryots with SUM(Extent) > 5.0 and MAX(CASE WHEN Dripflag = 1 THEN 1 ELSE 0 END) = 0 in the selected season",
        "standing_cane_age_days": "DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) in Days",
        "avg_standing_cane_age_days": "ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0), 0) in Days",
        "standing_cane_age_months": "ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0 / 30.0), 1) in Months",
        "cane_age_at_crushing_days": "DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) in Days (requires JOIN dbo.mis_cms_weighment W ON R.PlotM_UID = W.PlotM_UID)",
        "cane_age_at_crushing_months": "ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0 / 30.0), 1) (requires JOIN dbo.mis_cms_weighment W ON R.PlotM_UID = W.PlotM_UID)",
        "financial_year_extent": "Financial Year (01-Apr to 31-Mar) extent derived from DateOfPlantRatoon: SUM(R.Extent) in Acres grouped by derived FY (YYYY-YY)",
        "seasonal_year_extent": "Seasonal Year (01-Oct to 30-Sep) extent derived from DateOfPlantRatoon: SUM(R.Extent) in Acres grouped by derived SY (YYYY-YY)",
        "planting_extent": "SUM(CASE WHEN R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END) in Acres",
        "ratoon_extent": "SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END) in Acres",
    },

    "valid_filters": [
        "location_cd ('SNR', 'SGA', 'MOD')",
        "season (2017, 2022 to 2026)",
        "division / divcd",
        "section / sectcd",
        "village / vil_cd",
        "varietyname", "PlantRatoon", "Dripflag (1 or 0)",
        "RegisteredDate (DATETIME date range)",
        "PlotOverDate"
    ],

    "aggregation_rules": [
        "COUNTING REGISTERED FARMERS: ALWAYS use COUNT(DISTINCT R.RyotM_UID). Do NOT use COUNT(*) because one farmer can register multiple plots.",
        "TOTAL REGISTERED EXTENT: SUM(R.Extent) in Acres.",
        "STANDING CROP BALANCE AREA: Unharvested area where PlotOverDate = '1900-01-01' or ISNULL(PlotOverDate, '') = '' or PlotOverDate > CAST(GETDATE() AS DATE). For historical as-of dates (from official '3years monthwise balance extent'): WHERE RegisteredDate < @AsOfDate AND (PlotOverDate > @AsOfDate OR ISNULL(PlotOverDate, '') = '' OR PlotOverDate = '1900-01-01'). R.Extent is confirmed in ACRES.",
        "GROUPING BY DIVISION: GROUP BY R.division.",
        "GROUPING BY UNIT: GROUP BY R.location_cd.",
        "FINANCIAL YEAR (APRIL TO MARCH) EXTENT: Financial Year starts on 1st April and ends on 31st March of the following year (e.g. FY 2023-24 = 01-Apr-2023 to 31-Mar-2024). Derive starting year using DateOfPlantRatoon: IF MONTH(DateOfPlantRatoon) >= 4 THEN YEAR(DateOfPlantRatoon) ELSE YEAR(DateOfPlantRatoon) - 1. Format label as 'YYYY-YY' (e.g. CONCAT(StartYear, '-', RIGHT(CAST(StartYear + 1 AS VARCHAR(4)), 2))). Total extent = SUM(Extent). Group by derived FY. Exclude NULL DateOfPlantRatoon (WHERE DateOfPlantRatoon IS NOT NULL). For filtering specific FY (e.g. FY 2024-25): DateOfPlantRatoon >= '2024-04-01' AND DateOfPlantRatoon < '2025-04-01'.",
        "SEASONAL YEAR (OCTOBER TO SEPTEMBER) EXTENT: Seasonal Year starts on 1st October and ends on 30th September of the following year (e.g. SY 2023-24 = 01-Oct-2023 to 30-Sep-2024). Derive starting year using DateOfPlantRatoon: IF MONTH(DateOfPlantRatoon) >= 10 THEN YEAR(DateOfPlantRatoon) ELSE YEAR(DateOfPlantRatoon) - 1. Format label as 'YYYY-YY' (e.g. CONCAT(StartYear, '-', RIGHT(CAST(StartYear + 1 AS VARCHAR(4)), 2))). Total extent = SUM(Extent). Group by derived SY. Exclude NULL DateOfPlantRatoon (WHERE DateOfPlantRatoon IS NOT NULL). For filtering specific SY (e.g. SY 2023-24): DateOfPlantRatoon >= '2023-10-01' AND DateOfPlantRatoon < '2024-10-01'. For onwards filtering (e.g. 2020-21 onwards): DateOfPlantRatoon >= '2020-10-01'.",
        "RYOT HOLDING CATEGORIES & DRIP CLASSIFICATION: Large Ryots (> 5.0 Acres), Medium Ryots (2.5 to 5.0 Acres), Small Ryots (< 2.5 Acres). Large Ryots with Drip: TotalExtent > 5 AND HasDrip = 1 (where HasDrip = MAX(CASE WHEN Dripflag = 1 THEN 1 ELSE 0 END)). Large Ryots without Drip: TotalExtent > 5 AND HasDrip = 0. Always calculate total extent before classifying drip availability. Never filter Dripflag in the WHERE clause before aggregation. Invariant: Large Ryots With Drip + Large Ryots Without Drip = Total Large Ryots. Season filter: use requested season e.g. Season = 2025, or Season = (SELECT MAX(Season) FROM dbo.MIS_CMS_Registration) if unspecified.",
        "CANE AGE VS CROP TYPE (CRITICAL): NEVER confuse Age with Crop Type (PlantRatoon)! PlantRatoon ('P', 'R-1', 'R-2', etc.) is the crop cycle stage (Plant vs Ratoon). Cane Age is the actual elapsed duration in DAYS (or months) calculated from DateOfPlantRatoon (DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) for standing crop, or DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) at crushing). When the user asks for age or how many days, ALWAYS calculate and return age in DAYS (e.g. ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0), 0) AS AvgAgeInDays or AgeInDays), NEVER return Plant or Ratoon!",
    ],

    "common_mistakes": [
        "DO NOT CONFUSE AGE WITH CROP TYPE: PlantRatoon ('P', 'R-1', 'R-2') is Crop Type, NOT Age. NEVER return or group by PlantRatoon when asked for Age. Calculate age in days using DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)).",
        "COLUMN NON-EXISTENCE: ryotno and ryotname DO NOT exist in MIS_CMS_Registration! Only RyotM_UID exists.",
        "DO NOT CONFUSE BALANCE AREA WITH CLOSING AREA: Balance Area (standing crop) is from MIS_CMS_Registration. Closing Area (net active farmer extent) is from MIS_CMS_FARMER_COUNT_DATA1.",
        "UNNECESSARY FILTERS: Do NOT add a default season filter (e.g. season = 2026) when user asks 'How many farmers are registered in Unit 1?'. Return all registered farmers in Unit 1.",
        "UNNECESSARY JOINS: Do NOT join weighment or plotwise tables to count registered farmers or calculate registered extent.",
        "DO NOT CONFUSE FINANCIAL YEAR (1-Apr to 31-Mar) WITH SEASONAL YEAR (1-Oct to 30-Sep): Both must be derived from DateOfPlantRatoon in dbo.MIS_CMS_Registration. Total extent must always be calculated using SUM(Extent). Do NOT use the integer 'season' column for FY/SY date range calculations.",
        "EXCLUDE NULL DateOfPlantRatoon: Always exclude records with NULL DateOfPlantRatoon from year-wise calculations (WHERE DateOfPlantRatoon IS NOT NULL).",
    ],

    "sql_examples": [
        {
            "description": "Large Ryots in Numbers who have Drip facility at their disposal",
            "sql": "SELECT COUNT(*) AS LargeRyotsWithDrip\nFROM (\n    SELECT RyotM_UID, SUM(Extent) AS TotalExtent\n    FROM dbo.MIS_CMS_Registration\n    WHERE Dripflag = 1\n      AND season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)\n    GROUP BY RyotM_UID\n    HAVING SUM(Extent) > 5\n) AS LargeRyots;"
        },
        {
            "description": "Large Ryots in Numbers who have no Drip facility at their disposal",
            "sql": "WITH RyotData AS (\n    SELECT\n        RyotM_UID,\n        SUM(Extent) AS TotalExtent,\n        MAX(CASE WHEN Dripflag = 1 THEN 1 ELSE 0 END) AS HasDrip\n    FROM dbo.MIS_CMS_Registration\n    WHERE Season = 2025\n    GROUP BY RyotM_UID\n)\nSELECT COUNT(*) AS TotalRyots\nFROM RyotData\nWHERE TotalExtent > 5\n  AND HasDrip = 0;"
        },
        {
            "description": "How many farmers are registered in Unit 1",
            "sql": "SELECT COUNT(DISTINCT R.RyotM_UID) AS TotalRegisteredFarmers FROM dbo.MIS_CMS_Registration AS R WHERE R.location_cd = 'SNR';"
        },
        {
            "description": "What is the total registered cane extent",
            "sql": "SELECT SUM(R.Extent) AS TotalRegisteredExtent_Acres FROM dbo.MIS_CMS_Registration AS R;"
        },
        {
            "description": "Show farmer registration counts by division",
            "sql": "SELECT R.division, COUNT(DISTINCT R.RyotM_UID) AS RegisteredFarmersCount FROM dbo.MIS_CMS_Registration AS R GROUP BY R.division ORDER BY RegisteredFarmersCount DESC;"
        },
        {
            "description": "Standing crop balance area vs harvested area by season",
            "sql": "SELECT R.season, SUM(R.Extent) AS TotalRegisteredExtent, SUM(CASE WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END) AS HarvestedArea, SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END) AS BalanceStandingCropArea FROM dbo.MIS_CMS_Registration AS R GROUP BY R.season ORDER BY R.season DESC;"
        }
,
        {
            "description": "Financial Year-wise planting and ratoon extent",
            "sql": "WITH FY_Data AS (\n    SELECT\n        Extent,\n        PlantRatoon,\n        CASE \n            WHEN MONTH(DateOfPlantRatoon) >= 4 THEN YEAR(DateOfPlantRatoon)\n            ELSE YEAR(DateOfPlantRatoon) - 1\n        END AS FY_StartYear\n    FROM dbo.MIS_CMS_Registration\n    WHERE DateOfPlantRatoon IS NOT NULL\n)\nSELECT \n    CONCAT(FY_StartYear, '-', RIGHT(CAST(FY_StartYear + 1 AS VARCHAR(4)), 2)) AS FinancialYear,\n    ROUND(SUM(CASE WHEN PlantRatoon = 'P' THEN Extent ELSE 0 END), 2) AS PlantingExtent,\n    ROUND(SUM(CASE WHEN PlantRatoon LIKE 'R%' THEN Extent ELSE 0 END), 2) AS RatoonExtent,\n    ROUND(SUM(Extent), 2) AS TotalExtent\nFROM FY_Data\nGROUP BY FY_StartYear\nORDER BY FY_StartYear DESC;"
        },
        {
            "description": "Average age of standing crop in days by unit or variety",
            "sql": "SELECT R.location_cd AS UnitCode, R.varietyname, COUNT(DISTINCT R.PlotM_UID) AS StandingPlots, ROUND(SUM(R.Extent), 2) AS StandingExtentAcres, ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0), 0) AS AvgAgeInDays, ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0 / 30.0), 1) AS AvgAgeInMonths FROM dbo.MIS_CMS_Registration AS R WHERE (R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)) AND R.DateOfPlantRatoon IS NOT NULL GROUP BY R.location_cd, R.varietyname ORDER BY StandingExtentAcres DESC;"
        },
        {
            "description": "Total planting extent for FY 2024-25",
            "sql": "SELECT \n    '2024-25' AS FinancialYear,\n    ROUND(SUM(Extent), 2) AS TotalPlantingExtent\nFROM dbo.MIS_CMS_Registration\nWHERE PlantRatoon = 'P'\n  AND DateOfPlantRatoon >= '2024-04-01' \n  AND DateOfPlantRatoon < '2025-04-01';"
        },
        {
            "description": "Seasonal Year-wise extent from 2020-21 onwards",
            "sql": "WITH SY_Data AS (\n    SELECT\n        Extent,\n        CASE \n            WHEN MONTH(DateOfPlantRatoon) >= 10 THEN YEAR(DateOfPlantRatoon)\n            ELSE YEAR(DateOfPlantRatoon) - 1\n        END AS SY_StartYear\n    FROM dbo.MIS_CMS_Registration\n    WHERE DateOfPlantRatoon >= '2020-10-01'\n)\nSELECT \n    CONCAT(SY_StartYear, '-', RIGHT(CAST(SY_StartYear + 1 AS VARCHAR(4)), 2)) AS SeasonalYear,\n    ROUND(SUM(Extent), 2) AS TotalExtent\nFROM SY_Data\nGROUP BY SY_StartYear\nORDER BY SY_StartYear;"
        },
        {
            "description": "Total ratoon extent for SY 2023-24",
            "sql": "SELECT \n    '2023-24' AS SeasonalYear,\n    ROUND(SUM(Extent), 2) AS TotalRatoonExtent\nFROM dbo.MIS_CMS_Registration\nWHERE PlantRatoon LIKE 'R%'\n  AND DateOfPlantRatoon >= '2023-10-01' \n  AND DateOfPlantRatoon < '2024-10-01';"
        },
        {
            "description": "Compare Financial Year 2023-24 and 2024-25",
            "sql": "SELECT \n    CASE \n        WHEN DateOfPlantRatoon >= '2023-04-01' AND DateOfPlantRatoon < '2024-04-01' THEN '2023-24'\n        WHEN DateOfPlantRatoon >= '2024-04-01' AND DateOfPlantRatoon < '2025-04-01' THEN '2024-25'\n    END AS FinancialYear,\n    ROUND(SUM(Extent), 2) AS TotalExtent\nFROM dbo.MIS_CMS_Registration\nWHERE (DateOfPlantRatoon >= '2023-04-01' AND DateOfPlantRatoon < '2024-04-01')\n   OR (DateOfPlantRatoon >= '2024-04-01' AND DateOfPlantRatoon < '2025-04-01')\nGROUP BY \n    CASE \n        WHEN DateOfPlantRatoon >= '2023-04-01' AND DateOfPlantRatoon < '2024-04-01' THEN '2023-24'\n        WHEN DateOfPlantRatoon >= '2024-04-01' AND DateOfPlantRatoon < '2025-04-01' THEN '2024-25'\n    END\nORDER BY FinancialYear;"
        },
        {
            "description": "Compare Seasonal Year 2023-24 and 2024-25",
            "sql": "SELECT \n    CASE \n        WHEN DateOfPlantRatoon >= '2023-10-01' AND DateOfPlantRatoon < '2024-10-01' THEN '2023-24'\n        WHEN DateOfPlantRatoon >= '2024-10-01' AND DateOfPlantRatoon < '2025-10-01' THEN '2024-25'\n    END AS SeasonalYear,\n    ROUND(SUM(Extent), 2) AS TotalExtent\nFROM dbo.MIS_CMS_Registration\nWHERE (DateOfPlantRatoon >= '2023-10-01' AND DateOfPlantRatoon < '2024-10-01')\n   OR (DateOfPlantRatoon >= '2024-10-01' AND DateOfPlantRatoon < '2025-10-01')\nGROUP BY \n    CASE \n        WHEN DateOfPlantRatoon >= '2023-10-01' AND DateOfPlantRatoon < '2024-10-01' THEN '2023-24'\n        WHEN DateOfPlantRatoon >= '2024-10-01' AND DateOfPlantRatoon < '2025-10-01' THEN '2024-25'\n    END\nORDER BY SeasonalYear;"
        }
    ],

    "duplicate_warnings": "Multiple plots can be registered by the same farmer (RyotM_UID). Always count unique farmers using COUNT(DISTINCT R.RyotM_UID)."
}
