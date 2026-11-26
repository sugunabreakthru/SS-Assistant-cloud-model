"""
Business Knowledge and Domain Rules for Sakthi Sugars AI Assistant.
Version: 2.0.0 (Unified Knowledge Base with Official Sakthi Sugars Excel Questions)
Last Updated: 2026-10-01
"""

from typing import Any

KNOWLEDGE_BASE_VERSION = "2.3.0"
LAST_UPDATED = "2026-10-21"

# ==============================================================================
# VERIFIED BUSINESS GLOSSARY (Terminology -> Database Mapping)
# ==============================================================================

BUSINESS_GLOSSARY: dict[str, dict[str, Any]] = {
    "cane_crushing": {
        "concept": "Cane Crushing",
        "description": "Total sugarcane processed at the mill for sugar production in tonnes.",
        "primary_table": "dbo.mis_cms_weighment",
        "metric_expression": "SUM(W.NetWeight)",
        "unit": "Tonnes",
        "season_column": "wgt_season",
        "verified_columns": ["NetWeight", "wgt_season", "WeighmentDate", "Location_cd", "division", "section"],
    },
    "cane_supply": {
        "concept": "Cane Supply / Factory Receipts",
        "description": "Authoritative cane delivered across all channels (Registered, Unregistered, Broker, Other Mills).",
        "primary_table": "dbo.mis_cms_weighment",
        "metric_expression": "SUM(W.NetWeight)",
        "unit": "Tonnes",
        "channel_column": "plottype ('REGISTERED', 'UnRegistered', 'Broker', 'Oth.Mill')",
        "season_column": "wgt_season",
    },
    "farmer_ryot": {
        "concept": "Ryot / Farmer",
        "description": "Sugarcane grower/supplier. Identified by FarmerNo/ryotno or RyotM_UID.",
        "tables": {
            "dbo.mis_cms_weighment": {"number": "ryotno", "name": "ryotname", "id": "RyotM_UID"},
            "dbo.MIS_CMS_Plotwise_Supply": {"number": "FarmerNo", "name": "Farmer_name", "id": "PlotM_uid"},
            "dbo.MIS_CMS_Registration": {"id": "RyotM_UID", "number": None, "name": None},
        },
    },
    "registered_area": {
        "concept": "Cane Extent / Registered Area",
        "description": "Total registered field acreage committed under sugarcane planting agreements.",
        "primary_table": "dbo.MIS_CMS_Registration",
        "metric_expression": "SUM(R.Extent)",
        "unit": "Acres",
        "season_column": "season",
    },
    "balance_area": {
        "concept": "Balance Area (Standing Crop)",
        "description": "Standing crop area remaining in the field to be harvested. Calculated using plot-over date: plots where PlotOverDate = '1900-01-01' (unset) or PlotOverDate > current date.",
        "primary_table": "dbo.MIS_CMS_Registration",
        "calculation": "SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END)",
        "review_table": "dbo.MIS_CMS_MD_Registration_Review (Bal_extent)",
        "unit": "Acres",
        "critical_distinction": "Balance Area is UNHARVESTED STANDING CROP in the field. It is NOT Closing Area.",
    },
    "closing_area": {
        "concept": "Closing Area (Closing Extent)",
        "description": "Net registered farmer acreage remaining active at the close of the reporting date after additions, renewals, plot-overs, and farmer dropouts.",
        "primary_table": "dbo.MIS_CMS_FARMER_COUNT_DATA1",
        "column": "closing_extent",
        "unit": "Acres",
        "aggregation": "SUM(F.closing_extent) WHERE rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1)",
        "critical_distinction": "Closing Area is the NET ACTIVE FARMER BASE EXTENT. It is NOT standing crop balance area.",
    },
    "plant_cane": {
        "concept": "Plant Cane",
        "description": "First crop season planted from sugarcane setts (seeds).",
        "filter": "PlantRatoon = 'P'",
    },
    "ratoon_cane": {
        "concept": "Ratoon Cane",
        "description": "Subsequent crop sprouting from previous root stool (Ratoon 1, 2, etc.).",
        "filter": "PlantRatoon LIKE 'R%' (or 'R-1', 'R-2')",
    },
    "plot_over_date": {
        "concept": "Plot-over Date",
        "description": "Date when sugarcane harvesting was completed for that plot. Unharvested plots have default '1900-01-01'.",
        "columns": {
            "dbo.MIS_CMS_Registration": "PlotOverDate",
            "dbo.MIS_CMS_Plotwise_Supply": "PlotOverDate",
            "dbo.mis_cms_weighment": "podate",
        },
    },
    "harvesting_method": {
        "concept": "Harvesting Method",
        "description": "Manual vs Mechanized harvesting.",
        "columns": {
            "dbo.mis_cms_weighment": "har_size ('Machine' vs 'Manual')",
            "dbo.MIS_CMS_Plotwise_Supply": "Harvester_flag ('H' = Mechanized, 'M' = Manual)",
        },
    },
    "unit": {
        "concept": "Factory Unit",
        "description": "Sakthi Sugars manufacturing facilities.",
        "column": "Location_cd",
        "values": {
            "SNR": "Unit 1 — Sakthinagar",
            "SGA": "Unit 2 — Sivaganga",
            "MOD": "Unit 4 — Modakurichi",
        },
    },
    "season": {
        "concept": "Sugar Season",
        "description": "Operational sugar manufacturing season.",
        "columns": {
            "dbo.mis_cms_weighment": "wgt_season (2023, 2024, 2025)",
            "dbo.MIS_CMS_Registration": "season (2022, 2023, 2024, 2025, 2026)",
            "dbo.MIS_CMS_Plotwise_Supply": "season ('2024', '2025', '2026')",
            "Annual Report": "Year (2021 to 2025/2026)",
        },
    },
}

# ==============================================================================
# BUSINESS DOMAINS (Unified & Extended Knowledge Base)
# ==============================================================================

BUSINESS_DOMAINS: dict[str, dict[str, Any]] = {
    "cane_crushing": {
        "title": "Cane Crushing, Weighment & Cane Supply (Authoritative Factory Weighbridge Records)",
        "description": "Daily cane supply, weighment, and crushing records at Sakthi Sugars factory units (SNR, SGA, MOD). Authoritative source for all total cane supplied, cane delivered, cane crushed, and supply channels (Registered, Unregistered, Broker, Other Mills) via column plottype, and crushing seasons via wgt_season.",
        "primary_table": "dbo.mis_cms_weighment",
        "related_tables": ["dbo.MIS_CMS_Registration", "dbo.Trn_Date_Mst"],
        "key_metric": "SUM(NetWeight)",
        "metric_unit": "Tonnes",
        "date_column": "WeighmentDate",
        "keywords": [
            "crushing", "crushed", "weighment", "cane supply", "cane supplied", "total cane supplied",
            "cane crushed", "net weight", "tare weight", "tonnes", "cane quantity", "cane harvested",
            "registered", "registered cane", "registered supply", "unregistered", "unregistered cane",
            "unregistered supply", "broker", "broker cane", "broker supply", "other mills", "othermills",
            "oth.mill", "oth mill", "plottype", "supply channel", "supply channels", "supply type",
            "latest completed financial season", "latest financial season", "latest season",
            "completed season", "financial season", "wgt_season", "manual harvest", "machine harvest",
            "distance wise", "lead wise", "cane age", "daily crushing",
            "sugar production", "sugar produced", "production in 2025", "total production"
        ],
        "common_columns": [
            "WeighmentDate", "wgt_season", "NetWeight", "ryotname", "ryotno", "division",
            "section", "village", "taluk", "variety", "PlantRatoon", "extent",
            "vehicleno", "vehtype", "InWeight", "OutWeight", "TareWeight",
            "PlotM_UID", "plottype", "har_size", "plantspacing", "distance", "pr_date", "podate", "Location_cd"
        ],
        "rules": [
            "CRITICAL MANDATORY RULE: All questions regarding 'total cane supplied', 'cane supplied', 'cane supply', 'latest completed financial season', 'latest season', or cane deliveries MUST be queried from dbo.mis_cms_weighment using SUM(W.NetWeight) in Tonnes. NEVER query dbo.MIS_CMS_Plotwise_Supply for general or season cane supply figures.",
            "CRITICAL SUPPLY CHANNELS (W.plottype): Questions about Registered, Unregistered, Broker, and Other Mills cane supply MUST be queried from dbo.mis_cms_weighment using column W.plottype. The distinct verified values in W.plottype are: 'REGISTERED' (registered member farmers), 'UnRegistered' (unregistered farmers), 'Broker' (broker / aggregator supply), and 'Oth.Mill' (Other Mills supply). Use SUM(W.NetWeight) grouped by W.plottype.",
            "SEASON & FINANCIAL SEASON (wgt_season): In dbo.mis_cms_weighment, the season column is wgt_season (DECIMAL, values 2023, 2024, 2025). DO NOT write W.season! For the latest completed financial season or latest season: WHERE W.wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment) or use CTE WITH LatestSeason AS (SELECT MAX(wgt_season) AS season FROM dbo.mis_cms_weighment).",
            "FINANCIAL YEAR BY DATE: For questions asking for financial year (FY) by date, Sakthi Sugars financial year runs from April 1 to March 31. Current FY 2025-26 is WeighmentDate >= '2025-04-01' AND WeighmentDate < '2026-04-01'. FY 2024-25 is WeighmentDate >= '2024-04-01' AND WeighmentDate < '2025-04-01'. FY 2023-24 is WeighmentDate >= '2023-04-01' AND WeighmentDate < '2024-04-01'.",
            "To calculate total cane crushing / sugar cane processed for production, calculate SUM(NetWeight) from dbo.mis_cms_weighment.",
            "When users ask about 'sugar production', 'production in 2025', or 'sugar produced', calculate the total sugarcane crushed (SUM(NetWeight) in tonnes) from dbo.mis_cms_weighment.",
            "Always filter by WeighmentDate using YEAR(WeighmentDate) and MONTH(WeighmentDate) or explicit date ranges.",
            "NetWeight is stored in tonnes (DECIMAL).",
            "To group by month: GROUP BY YEAR(WeighmentDate), MONTH(WeighmentDate), DATENAME(month, WeighmentDate).",
            "To group by division: GROUP BY division.",
            "To group by cane variety: GROUP BY variety.",
            "To group by registration type / supply channel: GROUP BY W.plottype (values: 'REGISTERED', 'UnRegistered', 'Broker', 'Oth.Mill').",
            "When joining tables, ALWAYS use explicit table aliases (e.g. dbo.mis_cms_weighment AS W LEFT JOIN dbo.MIS_CMS_Registration AS R ON W.PlotM_UID = R.PlotM_UID) and NEVER reference unaliased table names.",
            "For Manual vs Machine harvest: Use har_size column ('Manual' vs 'Machine').",
            "For Cane Age at Crushing: Calculate from Cane Planting/Ratoon Date (R.DateOfPlantRatoon) to Weighment Date (W.WeighmentDate) by joining dbo.mis_cms_weighment AS W with dbo.MIS_CMS_Registration AS R ON W.PlotM_UID = R.PlotM_UID. For cane age in days: DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate). For average cane age in days: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0), 0) AS AvgCaneAgeInDays. When asked in months, divide days by 30: DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) / 30.0. For average cane age in months: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0 / 30.0), 1) AS AvgCaneAgeMonths. NEVER use DATEDIFF(month, W.pr_date, W.WeighmentDate). CRITICAL: NEVER confuse Age with Crop Type (PlantRatoon)! PlantRatoon is Crop Type ('P' vs 'R-1'). Cane Age is the duration in DAYS (or months).",
            "For Factory Units: Use Location_cd (values: 'SNR' for Sakthinagar Unit 1, 'SGA' for Sivaganga Unit 2, 'MOD' for Modakurichi Unit 4).",
            "UR - DIVISION (Unregistered / Broker Supply): In dbo.mis_cms_weighment, 'UR - DIVISION' stands for 'Unregistered Division'. It represents cane procured from brokers and third-party unregistered suppliers (plottype = 'Broker', ryotno is NULL, village = 'NOT APPLICABLE') across direct collection yards (such as Kattu Valasu, Kannadi Pudur, Ellapalayam), rather than a single geographical farming command division. Among geographic divisions with registered farmers, BHAVANI and SAKTHINAGAR are the top-producing divisions."
        ],
        "sql_patterns": [
            {
                "description": "Total cane supplied during the latest completed financial season",
                "sql": "WITH LatestSeason AS (\n    SELECT MAX(wgt_season) AS season\n    FROM dbo.mis_cms_weighment\n)\nSELECT \n    W.wgt_season AS Season,\n    SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes\nFROM dbo.mis_cms_weighment AS W\nCROSS JOIN LatestSeason AS LS\nWHERE W.wgt_season = LS.season\nGROUP BY W.wgt_season;"
            },
            {
                "description": "Cane supplied by channel (Registered, Broker, Other Mills, Unregistered) for the latest season",
                "sql": "SELECT ISNULL(W.plottype, 'UnRegistered') AS SupplyChannel, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W WHERE W.wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment) GROUP BY W.plottype ORDER BY TotalCaneSupplied_Tonnes DESC;"
            },
            {
                "description": "Total cane supplied for completed Financial Year 2024-25",
                "sql": "SELECT SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W WHERE W.WeighmentDate >= '2024-04-01' AND W.WeighmentDate < '2025-04-01';"
            },
            {
                "description": "Registered vs Unregistered vs Broker vs Other Mills comparison across seasons",
                "sql": "SELECT W.wgt_season AS Season, ISNULL(W.plottype, 'UnRegistered') AS SupplyChannel, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W GROUP BY W.wgt_season, W.plottype ORDER BY W.wgt_season DESC, TotalCaneSupplied_Tonnes DESC;"
            },
            {
                "description": "Total cane crushing for date range",
                "sql": "SELECT SUM(W.NetWeight) AS TotalCrushedTonnes FROM dbo.mis_cms_weighment AS W WHERE W.WeighmentDate >= '2025-06-01' AND W.WeighmentDate < '2025-07-01';"
            },
            {
                "description": "Manual vs Machine Harvest Breakdown",
                "sql": "SELECT ISNULL(W.har_size, 'Manual') AS HarvestMethod, SUM(W.NetWeight) AS CrushedTonnes FROM dbo.mis_cms_weighment AS W WHERE YEAR(W.WeighmentDate) = 2025 GROUP BY W.har_size;"
            }
        ]
    },
    "plotwise_supply": {
        "title": "Plotwise Cane Yield & Field Disposal Analytics",
        "description": "Plot-level yield per acre analysis (Crushed_Qty / Extent) and plot disposal breakdown across crushed, diverted, and setts quantities. NOTE: For total cane supplied, latest season supply, or supply channels (Registered, Broker, Other Mills) without yield/extent, query dbo.mis_cms_weighment.",
        "primary_table": "dbo.MIS_CMS_Plotwise_Supply",
        "related_tables": ["dbo.MIS_CMS_Registration", "dbo.mis_cms_weighment"],
        "key_metrics": {
            "crushed": "SUM(Crushed_Qty)",
            "diverted": "SUM(Diverted_Qty)",
            "setts": "SUM(Setts_Qty)",
            "plot_total": "SUM(Total_Qty)",
            "average_yield": "SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0)"
        },
        "metric_unit": "Tonnes (Quantities), Tonnes/Acre (Yield)",
        "keywords": [
            "plotwise", "plot yield", "diverted qty", "setts qty", "crushed qty",
            "plot total qty", "farmer yield", "yield", "yields", "average yield", "yield slab",
            "high yield", "high yields", "tonnes per acre", "consistently high yield", "consistently high yields",
            "consistenly high yields", "exit farmers yield", "plot disposal",
            "more than 40t", "more than 40", "40t", "greater than 40", "40 tonnes", "40 tonnes per acre",
            "sectionwise", "section wise", "section-wise", "sectionwise figures", "section figures",
            "sectionwise figures-fy", "cane supplied-extent-avg yield", "3 units", "all 3 units", "across 3 units",
            "sectionwise yield", "sectionwise cane supplied", "sectionwise extent"
        ],
        "common_columns": [
            "season", "Division_Name", "Section_Name", "Farmer_name", "FarmerNo",
            "PlotNo", "VarietyName", "PlantRatoon", "Extent", "Crushed_Qty",
            "Diverted_Qty", "Setts_Qty", "Total_Qty", "DateOfPlantRatoon", "PlotOverDate",
            "Harvester_flag", "PlantSpacing", "Location_cd"
        ],
        "rules": [
            "CRITICAL TABLE ROUTING: For all pure cane extent, cultivated area, registered area, or acreage questions (e.g. 'how many acres of sugar cultivated', 'registered area', 'cultivated area under unit 1', 'extent of sugar'), ALWAYS query dbo.MIS_CMS_Registration (SUM(R.Extent)). Query dbo.MIS_CMS_Plotwise_Supply ONLY when the user specifically requests yield, average yield (Tonnes/Acre), section-wise figures with yield (e.g. 'Get me sectionwise figures-FY - Cane Supplied-extent-avg Yield - 3 units'), plot disposal breakdown (crushed vs diverted vs setts), or high yield farmers (>40T). In dbo.MIS_CMS_Plotwise_Supply, Crushed_Qty represents Cane Supplied in tonnes, Extent is acreage, and SUM(Crushed_Qty)/NULLIF(SUM(Extent), 0) is Average Yield in Tonnes/Acre. Only query dbo.mis_cms_weighment for pure weighbridge delivery totals, vehicle trips, or supply channels (Registered, Broker, Other Mills) where yield/extent are not asked.",
            "dbo.MIS_CMS_Plotwise_Supply is used whenever the user requests plot-level yield per acre (Tonnes/Acre = SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0)), plot yield slabs, high yield farmers (>40T/acre), sectionwise figures, or plot disposal breakdown (crushed vs diverted vs setts at plot level).",
            "CRITICAL '3 UNITS' DISAMBIGUATION: '3 units', 'all 3 units', 'across 3 units', 'the 3 units', or '- 3 units' refers to ALL THREE factory units of Sakthi Sugars: Unit 1 (Sakthinagar / 'SNR'), Unit 2 (Sivaganga / 'SGA'), and Unit 4 (Modakurichi / 'MOD'). Query across all 3 units with Location_cd IN ('SNR', 'SGA', 'MOD') or include Location_cd in SELECT and GROUP BY. NEVER restrict the query to Location_cd = 'MOD' unless the user explicitly asks for 'Unit 4' (or 'Unit 3') or 'Modakurichi' as a single unit!",
            "SECTIONWISE FIGURES ACROSS 3 UNITS: When sectionwise figures are asked (e.g. 'sectionwise figures - Cane Supplied - extent - avg Yield - 3 units'), SELECT P.Location_cd AS UnitCode, P.Division_Name, P.Section_Name, COUNT(DISTINCT P.PlotNo) AS TotalPlots, ROUND(SUM(P.Extent), 2) AS TotalExtentAcres, ROUND(SUM(P.Crushed_Qty), 2) AS CaneSuppliedTonnes, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYieldPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Location_cd IN ('SNR', 'SGA', 'MOD') GROUP BY P.Location_cd, P.Division_Name, P.Section_Name.",
            "FARMER IDENTIFIERS: In dbo.MIS_CMS_Plotwise_Supply, farmer names are column Farmer_name and farmer numbers are column FarmerNo. NEVER use ryotname or ryotno on this table.",
            "Total disposal per plot is Crushed_Qty + Diverted_Qty + Setts_Qty = Total_Qty.",
            "Average Yield (Tonnes/Acre) = SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0) or SUM(Total_Qty) / NULLIF(SUM(Extent), 0).",
            "Season is stored as numerical year/season e.g. 2024, 2025, 2026. For current operating season, use P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply) OR P.season IN ('2025', '2026').",
            "To calculate sectionwise/divisionwise yield: GROUP BY Location_cd, Division_Name, Section_Name.",
            "To filter farmers with yield > 40T/acre: HAVING (SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0)) > 40.",
            "Ryot holding size classification (Official SSL Definition from Group_cd in MIS_CMS_FARMER_COUNT_DATA1): Small Ryots (Group A / Marginal) < 2.5 Acres, Medium Ryots (Group B) 2.5 to 5.0 Acres, Large Ryots (Group C / Big Ryots) > 5.0 Acres. When analyzing by Ryot holding size or drip facility, ALWAYS filter by the current operating season (WHERE R.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)) inside the CTE. Never aggregate Extent across all historical years without a season filter.",
            "YIELD SLABS / BUCKETS (Variety - Age - Yield Slab): In SQL Server, aggregate functions (SUM, AVG) are ILLEGAL in GROUP BY clauses (Error 144: Cannot use an aggregate in GROUP BY). NEVER place SUM(Crushed_Qty) inside a CASE statement in GROUP BY! When analyzing Yield Slabs, calculate the slab at the individual plot level inside a CTE using (P.Crushed_Qty / NULLIF(P.Extent, 0)). If Age or Age Slabs are requested, calculate Age in Days from DateOfPlantRatoon (DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE)))) or group by Age Slabs based on days ('Below 300 Days (<10 Mo)', '300 - 360 Days (10-12 Mo)', 'Above 360 Days (>12 Mo)'), and show average age in days. CRITICAL: NEVER use PlantRatoon as Age! PlantRatoon is Crop Type (Plant vs Ratoon), NOT Age."
        ],
        "sql_patterns": [
            {
                "description": "Split up of Small, Medium, Large Ryots - Cane extent and Cane Supplied with Average Yield",
                "sql": "WITH RyotAgg AS (\n    SELECT \n        P.FarmerNo,\n        SUM(P.Extent) AS TotalExtent,\n        SUM(P.Crushed_Qty) AS TotalCrushed\n    FROM dbo.MIS_CMS_Plotwise_Supply AS P\n    WHERE P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply)\n    GROUP BY P.FarmerNo\n),\nRyotClass AS (\n    SELECT \n        FarmerNo,\n        TotalExtent,\n        TotalCrushed,\n        CASE \n            WHEN TotalExtent < 2.5 THEN 'Small (< 2.5 Acres)'\n            WHEN TotalExtent <= 5.0 THEN 'Medium (2.5 - 5.0 Acres)'\n            ELSE 'Large (> 5.0 Acres)'\n        END AS RyotCategory,\n        CASE \n            WHEN TotalExtent < 2.5 THEN 1\n            WHEN TotalExtent <= 5.0 THEN 2\n            ELSE 3\n        END AS CategoryOrder\n    FROM RyotAgg\n)\nSELECT \n    RyotCategory,\n    COUNT(DISTINCT FarmerNo) AS NoOfRyots,\n    ROUND(SUM(TotalExtent), 2) AS CaneExtent_Acres,\n    ROUND(SUM(TotalCrushed), 2) AS CaneSupplied_Tonnes,\n    ROUND(SUM(TotalCrushed) / NULLIF(SUM(TotalExtent), 0), 2) AS AvgYield_TonnesPerAcre\nFROM RyotClass\nGROUP BY RyotCategory, CategoryOrder\nORDER BY CategoryOrder;",
            },
            {
                "description": "Non-performing Villages within Section - Extent, Supply and Yield wise",
                "sql": "WITH VillageMetrics AS (\n    SELECT \n        R.location_cd AS UnitCode,\n        R.division AS Division,\n        R.section AS Section,\n        R.village AS Village,\n        ROUND(SUM(P.Extent), 2) AS TotalExtent_Acres,\n        ROUND(SUM(P.Crushed_Qty), 2) AS CaneSupplied_Tonnes,\n        ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYield_TonnesPerAcre\n    FROM dbo.MIS_CMS_Plotwise_Supply AS P\n    INNER JOIN dbo.MIS_CMS_Registration AS R \n        ON P.PlotM_uid = R.PlotM_UID\n    WHERE P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply)\n      AND R.village IS NOT NULL \n      AND R.village != ''\n    GROUP BY R.location_cd, R.division, R.section, R.village\n    HAVING SUM(P.Extent) > 0\n),\nSectionAverages AS (\n    SELECT \n        UnitCode,\n        Division,\n        Section,\n        ROUND(SUM(CaneSupplied_Tonnes) / NULLIF(SUM(TotalExtent_Acres), 0), 2) AS SectionAvgYield\n    FROM VillageMetrics\n    GROUP BY UnitCode, Division, Section\n)\nSELECT TOP 50 \n    V.UnitCode,\n    V.Division,\n    V.Section,\n    V.Village,\n    V.TotalExtent_Acres,\n    V.CaneSupplied_Tonnes,\n    V.AvgYield_TonnesPerAcre,\n    S.SectionAvgYield,\n    ROUND(V.AvgYield_TonnesPerAcre - S.SectionAvgYield, 2) AS YieldGapVsSectionAvg\nFROM VillageMetrics AS V\nINNER JOIN SectionAverages AS S\n    ON V.UnitCode = S.UnitCode\n    AND V.Division = S.Division\n    AND V.Section = S.Section\nWHERE V.AvgYield_TonnesPerAcre < S.SectionAvgYield\nORDER BY YieldGapVsSectionAvg ASC, V.AvgYield_TonnesPerAcre ASC;",
            },
            {
                "description": "Variety - Age - Yield Slab for FY / Season across 3 units separately",
                "sql": "WITH PlotSlabs AS (\n    SELECT \n        P.Location_cd AS UnitCode,\n        P.VarietyName AS Variety,\n        CASE \n            WHEN DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))) < 300 THEN 'Below 300 Days (<10 Mo)'\n            WHEN DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))) <= 360 THEN '300 - 360 Days (10-12 Mo)'\n            ELSE 'Above 360 Days (>12 Mo)'\n        END AS Age_Slab,\n        DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))) AS Age_Days,\n        P.PlotNo,\n        P.Extent,\n        P.Crushed_Qty,\n        CASE \n            WHEN (P.Crushed_Qty / NULLIF(P.Extent, 0)) < 20 THEN 'Below 20 T/Acre'\n            WHEN (P.Crushed_Qty / NULLIF(P.Extent, 0)) < 30 THEN '20 - 29 T/Acre'\n            WHEN (P.Crushed_Qty / NULLIF(P.Extent, 0)) < 40 THEN '30 - 39 T/Acre'\n            WHEN (P.Crushed_Qty / NULLIF(P.Extent, 0)) < 50 THEN '40 - 49 T/Acre'\n            WHEN (P.Crushed_Qty / NULLIF(P.Extent, 0)) < 60 THEN '50 - 59 T/Acre'\n            ELSE '60+ T/Acre'\n        END AS YieldSlab\n    FROM dbo.MIS_CMS_Plotwise_Supply AS P\n    WHERE P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply)\n      AND P.Location_cd IN ('SNR', 'SGA', 'MOD')\n      AND P.DateOfPlantRatoon IS NOT NULL\n)\nSELECT \n    UnitCode,\n    Variety,\n    Age_Slab,\n    ROUND(AVG(Age_Days * 1.0), 0) AS AvgAgeInDays,\n    YieldSlab,\n    COUNT(DISTINCT PlotNo) AS TotalPlots,\n    ROUND(SUM(Extent), 2) AS TotalExtentAcres,\n    ROUND(SUM(Crushed_Qty), 2) AS CaneSuppliedTonnes,\n    ROUND(SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0), 2) AS AvgYieldPerAcre\nFROM PlotSlabs\nGROUP BY \n    UnitCode,\n    Variety,\n    Age_Slab,\n    YieldSlab\nORDER BY \n    UnitCode,\n    Variety,\n    Age_Slab,\n    AvgYieldPerAcre DESC;"
            },
            {
                "description": "Sectionwise figures across all 3 units (SNR, SGA, MOD) - Cane Supplied, Extent, and Average Yield",
                "sql": "SELECT P.Location_cd AS UnitCode, P.Division_Name, P.Section_Name, COUNT(DISTINCT P.PlotNo) AS TotalPlots, ROUND(SUM(P.Extent), 2) AS TotalExtentAcres, ROUND(SUM(P.Crushed_Qty), 2) AS CaneSuppliedTonnes, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYieldPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply) AND P.Location_cd IN ('SNR', 'SGA', 'MOD') GROUP BY P.Location_cd, P.Division_Name, P.Section_Name ORDER BY P.Location_cd, P.Division_Name, P.Section_Name;"
            },
            {
                "description": "Sectionwise figures by Financial Year / Season - Cane Supplied, Extent, and Average Yield for 3 units",
                "sql": "SELECT P.season AS Season_FY, P.Location_cd AS UnitCode, P.Division_Name, P.Section_Name, COUNT(DISTINCT P.PlotNo) AS TotalPlots, ROUND(SUM(P.Extent), 2) AS TotalExtentAcres, ROUND(SUM(P.Crushed_Qty), 2) AS CaneSuppliedTonnes, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYieldPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Location_cd IN ('SNR', 'SGA', 'MOD') GROUP BY P.season, P.Location_cd, P.Division_Name, P.Section_Name ORDER BY P.season DESC, P.Location_cd, P.Division_Name, P.Section_Name;"
            },
            {
                "description": "Ryots / Farmers who gave consistently high yields (> 40T/acre)",
                "sql": "SELECT P.FarmerNo AS RyotNo, P.Farmer_name AS RyotName, COUNT(DISTINCT P.PlotNo) AS TotalPlots, SUM(P.Extent) AS TotalExtentAcres, SUM(P.Crushed_Qty) AS TotalCrushedTonnes, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYieldPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Extent > 0 AND P.Crushed_Qty > 0 GROUP BY P.FarmerNo, P.Farmer_name HAVING (SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0)) > 40 ORDER BY AvgYieldPerAcre DESC;"
            },
            {
                "description": "Average yield by division and section for a season",
                "sql": "SELECT P.Location_cd AS UnitCode, P.Division_Name, P.Section_Name, SUM(P.Extent) AS TotalExtentAcres, SUM(P.Crushed_Qty) AS TotalCrushedTonnes, ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2) AS AvgYieldPerAcre FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply) GROUP BY P.Location_cd, P.Division_Name, P.Section_Name ORDER BY AvgYieldPerAcre DESC;"
            },
            {
                "description": "Farmers supplying both for Crushing and Setts",
                "sql": "SELECT COUNT(DISTINCT P.FarmerNo) AS FarmersCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.season = '2025' AND P.Crushed_Qty > 0 AND P.Setts_Qty > 0;"
            }
        ]
    },
    "mechanized_harvesting": {
        "title": "Mechanized Harvesting & Spacing Analytics",
        "description": "Field eligibility for mechanized harvesting, harvester flags, row spacing thresholds, harvest types, and machine vs manual harvesting analysis.",
        "primary_table": "dbo.MIS_CMS_Plotwise_Supply",
        "related_tables": ["dbo.MIS_CMS_Registration", "dbo.mis_cms_weighment"],
        "key_metrics": {
            "eligible_field_count": "COUNT(DISTINCT P.PlotNo)",
            "eligible_extent": "SUM(P.Extent)",
        },
        "metric_unit": "Fields / Plots",
        "date_column": "season",
        "keywords": [
            "mechanized harvesting", "mechanised harvesting", "mechanized", "mechanised",
            "harvest_flags", "harvester_flag", "harvester flag", "harvest flag", "harvest flags",
            "facilitating mechanized harvesting", "facilitating mechanized",
            "eligible for mechanized harvesting", "eligible for mechanized", "mechanized-harvesting",
            "machine harvesting", "manual harvesting", "har_size", "plant spacing", "plantspacing",
            "spacing", "4.5 ft", "4.5 feet", "4.5ft", "at least 4.5", "below 4.5", "greater than or equal to 4.5",
            "4.5 feet or more", "spacing greater than", "spacing of at least", "spacing criteria",
            "harvest type", "machine harvest", "manual harvest", "eligible fields", "spacing range",
            "machine-harvested", "manually harvested", "missing harvesting eligibility", "missing harvest type",
            "inconsistent spacing", "harvester", "mechanical-harvest", "manual-harvest"
        ],
        "common_columns": [
            "PlotNo", "Harvester_flag", "PlantSpacing", "SpecialType", "season",
            "Division_Name", "Section_Name", "Location_cd", "Extent", "FarmerNo", "Farmer_name"
        ],
        "rules": [
            "1. harvest_flags: In Sakthi Sugars operational database (MIS_AI), field eligibility for mechanized harvesting is recorded in dbo.MIS_CMS_Plotwise_Supply under column Harvester_flag (VARCHAR(1)). Valid values are 'H' and 'M'. The verified eligible value is 'H' (Harvester / Mechanized harvesting eligible/facilitated). Value 'M' indicates Manual harvest. NEVER use '1', 'Y', or 'TRUE'.",
            "2. har_size: Located exclusively in dbo.mis_cms_weighment (VARCHAR(7)). Valid values are 'Machine' and 'Manual'. It represents the actual weighment delivery harvest method at the factory weighbridge, NOT field area or machine size. Do NOT add har_size to field eligibility queries unless actual weighment deliveries are queried.",
            "3. Plant Spacing: Stored in column PlantSpacing in dbo.MIS_CMS_Plotwise_Supply and dbo.MIS_CMS_Registration (and plantspacing in dbo.mis_cms_weighment). Data type is VARCHAR(50). Measurement unit is FEET, formatted as text ('2 FEET', '2.5 FEET', '3 FEET', '4 FEET', '4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET', and 'PIT').",
            "4. Spacing Threshold Filtering: Stored as text strings in the DB. For spacing >= 4.5 feet, query directly using native DB values without numeric conversion: P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET'). For spacing < 4.5 feet: P.PlantSpacing IN ('2 FEET', '2.5 FEET', '3 FEET', '4 FEET').",
            "5. Targeted / Promoted vs Already Mechanized: When asked for fields where mechanized harvesting 'can be promoted' or 'targeted' with >=4.5ft spacing, do NOT filter by Harvester_flag = 'H' (because 'H' means already machine harvested). Target fields are all fields satisfying spacing >= 4.5ft: WHERE P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET') (or Harvester_flag = 'M' if specifically asking for manual fields to promote to machine). Filter Harvester_flag = 'H' ONLY when asked for fields that already used a machine harvester.",
            "5. Harvest Type: Recorded in column SpecialType in dbo.MIS_CMS_Plotwise_Supply and dbo.MIS_CMS_Registration (values 'Mechanical-Harvest' vs 'Manual-Harvest'). In dbo.MIS_CMS_Plotwise_Supply, column Harvester_flag records 'H' (Harvester) vs 'M' (Manual). In dbo.mis_cms_weighment, har_size records 'Machine' vs 'Manual'. Do NOT confuse eligibility (Harvester_flag = 'H') with confirmed actual harvest method (SpecialType or har_size).",
            "6. Unique Field Identifier: In dbo.MIS_CMS_Plotwise_Supply, the unique field/plot identifier is PlotNo. Always count distinct fields using COUNT(DISTINCT P.PlotNo) AS Mechanized_Harvesting_Field_Count to avoid double counting across multiple supply records.",
            "7. Primary Query Construction: When asked for 'number of fields facilitating mechanized harvesting (harvest_flags) with spacing greater than or equal to 4.5 ft', query dbo.MIS_CMS_Plotwise_Supply directly without joins: SELECT COUNT(DISTINCT P.PlotNo) AS Mechanized_Harvesting_Field_Count FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag = 'H' AND P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET');",
            "8. Joins: The primary query requires NO joins. Only join dbo.MIS_CMS_Registration (ON P.PlotNo = R.PlotNo AND P.season = R.season) if registration-only attributes (such as Dripflag, irrigation, RyotM_UID) are requested. Only join dbo.mis_cms_weighment (ON P.PlotNo = W.plotno) if weighment net weights are requested.",
            "9. Missing Eligibility Flags: To find fields with missing harvesting eligibility flags: WHERE P.Harvester_flag IS NULL OR P.Harvester_flag NOT IN ('H', 'M').",
            "10. Machine vs Manual Breakdown: Group by P.Harvester_flag (or CASE WHEN P.Harvester_flag = 'H' THEN 'Machine / Mechanized' WHEN P.Harvester_flag = 'M' THEN 'Manual' ELSE 'Unknown' END) or by P.SpecialType.",
            "11. Eligible but Recorded as Manual: WHERE P.Harvester_flag = 'H' AND P.SpecialType IN ('Manual-Harvest', 'Manul-Harvest').",
            "12. Spacing Satisfied but Not Eligible: WHERE P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET') AND (P.Harvester_flag != 'H' OR P.Harvester_flag IS NULL).",
            "13. Factory Units & Divisions: Filter by Location_cd ('SNR', 'SGA', 'MOD') or Division_Name only when explicitly requested by the user."
        ],
        "sql_patterns": [
            {
                "description": "Number of fields facilitating mechanized harvesting with spacing >= 4.5 ft (Primary Query)",
                "sql": "SELECT COUNT(DISTINCT P.PlotNo) AS Mechanized_Harvesting_Field_Count FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag = 'H' AND P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET');"
            },
            {
                "description": "List all fields eligible for mechanized harvesting with spacing >= 4.5 feet",
                "sql": "SELECT DISTINCT P.PlotNo, P.FarmerNo, P.Farmer_name, P.Division_Name, P.Section_Name, P.PlantSpacing, P.Harvester_flag FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag = 'H' AND P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET');"
            },
            {
                "description": "Eligible fields meeting mechanized harvesting criteria by unit",
                "sql": "SELECT P.Location_cd AS UnitCode, COUNT(DISTINCT P.PlotNo) AS EligibleFieldCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag = 'H' AND P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET') GROUP BY P.Location_cd ORDER BY EligibleFieldCount DESC;"
            },
            {
                "description": "Eligible fields in each division",
                "sql": "SELECT P.Division_Name, COUNT(DISTINCT P.PlotNo) AS EligibleFieldCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag = 'H' AND P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET') GROUP BY P.Division_Name ORDER BY EligibleFieldCount DESC;"
            },
            {
                "description": "Fields with missing harvesting eligibility flags",
                "sql": "SELECT COUNT(DISTINCT P.PlotNo) AS MissingFlagFieldsCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag IS NULL OR P.Harvester_flag NOT IN ('H', 'M');"
            },
            {
                "description": "Fields with spacing below 4.5 feet",
                "sql": "SELECT COUNT(DISTINCT P.PlotNo) AS FieldsBelow4_5FtCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.PlantSpacing IN ('2 FEET', '2.5 FEET', '3 FEET', '4 FEET');"
            },
            {
                "description": "Machine harvesting versus manual harvesting field comparison",
                "sql": "SELECT CASE WHEN P.Harvester_flag = 'H' THEN 'Machine / Mechanized' WHEN P.Harvester_flag = 'M' THEN 'Manual' ELSE 'Unknown' END AS HarvestingMethod, COUNT(DISTINCT P.PlotNo) AS FieldCount FROM dbo.MIS_CMS_Plotwise_Supply AS P GROUP BY P.Harvester_flag;"
            },
            {
                "description": "Compare machine and manual harvesting by unit and division",
                "sql": "SELECT P.Location_cd AS UnitCode, P.Division_Name, CASE WHEN P.Harvester_flag = 'H' THEN 'Machine' WHEN P.Harvester_flag = 'M' THEN 'Manual' ELSE 'Unknown' END AS HarvestType, COUNT(DISTINCT P.PlotNo) AS FieldCount FROM dbo.MIS_CMS_Plotwise_Supply AS P GROUP BY P.Location_cd, P.Division_Name, P.Harvester_flag ORDER BY P.Location_cd, P.Division_Name;"
            },
            {
                "description": "Fields marked as eligible for mechanized harvesting but recorded as manually harvested",
                "sql": "SELECT DISTINCT P.PlotNo, P.FarmerNo, P.Farmer_name, P.Division_Name, P.Harvester_flag, P.SpecialType FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag = 'H' AND P.SpecialType IN ('Manual-Harvest', 'Manul-Harvest');"
            },
            {
                "description": "Fields with unknown or missing harvest type",
                "sql": "SELECT COUNT(DISTINCT P.PlotNo) AS UnknownHarvestTypeFieldsCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.SpecialType IS NULL OR P.SpecialType = 'NOT APPLICABLE' OR P.Harvester_flag IS NULL;"
            },
            {
                "description": "Compare machine-harvested and manually harvested field counts across seasons",
                "sql": "SELECT P.season, CASE WHEN P.Harvester_flag = 'H' THEN 'Machine' WHEN P.Harvester_flag = 'M' THEN 'Manual' ELSE 'Unknown' END AS HarvestType, COUNT(DISTINCT P.PlotNo) AS FieldCount FROM dbo.MIS_CMS_Plotwise_Supply AS P GROUP BY P.season, P.Harvester_flag ORDER BY P.season, HarvestType;"
            },
            {
                "description": "Eligible field counts by plant-spacing range",
                "sql": "SELECT P.PlantSpacing, COUNT(DISTINCT P.PlotNo) AS EligibleFieldCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.Harvester_flag = 'H' GROUP BY P.PlantSpacing ORDER BY EligibleFieldCount DESC;"
            },
            {
                "description": "Compare mechanized harvesting eligibility across weighment har_size categories",
                "sql": "SELECT ISNULL(W.har_size, 'Unknown') AS WeighmentHarSize, COUNT(DISTINCT W.plotno) AS WeighmentPlotCount, SUM(W.NetWeight) AS TotalCaneCrushedTonnes FROM dbo.mis_cms_weighment AS W GROUP BY W.har_size ORDER BY TotalCaneCrushedTonnes DESC;"
            },
            {
                "description": "Fields that satisfy spacing requirement (>= 4.5 ft) but not eligible for mechanized harvesting",
                "sql": "SELECT COUNT(DISTINCT P.PlotNo) AS SpacingMetNotEligibleCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET') AND (P.Harvester_flag != 'H' OR P.Harvester_flag IS NULL);"
            },
            {
                "description": "Fields with missing, invalid, or inconsistent spacing values",
                "sql": "SELECT COUNT(DISTINCT P.PlotNo) AS InconsistentSpacingFieldsCount FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.PlantSpacing IS NULL OR P.PlantSpacing = 'PIT' OR TRY_CAST(RTRIM(REPLACE(P.PlantSpacing, ' FEET', '')) AS DECIMAL(5,2)) IS NULL;"
            }
        ]
    },
    "cane_registration": {
        "title": "Cane Registration, Planting & Infrastructure",
        "description": "Farmer plot registrations, crop extent (acreage), planting, irrigation facilities (Drip/Borewell), and crop loans.",
        "primary_table": "dbo.MIS_CMS_Registration",
        "related_tables": ["dbo.MIS_CMS_Plotwise_Supply", "dbo.mis_cms_weighment"],
        "key_metric": "SUM(Extent)",
        "metric_unit": "Acres",
        "date_column": "RegisteredDate",
        "keywords": [
            "registration", "registered", "planted area", "cane area", "acreage",
            "extent", "planting date", "ratoon date", "agreements", "drip", "drip facility",
            "irrigation", "borewell", "plant spacing", "4.5ft spacing", "crop loan",
            "fertilizer loan", "registered unit", "ondate todate",
            "registered farmers", "registered farmer", "farmers registered", "farmer registration",
            "how many farmers registered", "farmers in unit", "registered in unit", "how many farmers",
            "farmers in division", "registered in division"
        ],
        "common_columns": [
            "RegisteredDate", "Extent", "division", "section", "village", "taluk",
            "varietyname", "PlantRatoon", "PlantSpacing", "DateOfPlantRatoon", "season",
            "Dripflag", "irrigation", "soiltype", "CropLoanFeasibility_UID", "FertilizerScheduleM_UID",
            "PlotM_UID", "RyotM_UID", "location_cd", "PlotOverDate"
        ],
        "rules": [
            "CRITICAL COLUMN SAFETY: dbo.MIS_CMS_Registration DOES NOT contain ryotname, ryotno, or RyotName columns! It only has RyotM_UID. To include farmer names, join with dbo.mis_cms_weighment AS W ON R.RyotM_UID = W.RyotM_UID to select W.ryotno, W.ryotname, OR query dbo.MIS_CMS_Plotwise_Supply for P.FarmerNo, P.Farmer_name.",
            "Registered area is represented by Extent (acres).",
            "Filter by RegisteredDate for registration timeline, or DateOfPlantRatoon for planting date.",
            "PlantRatoon indicates 'P' (fresh plant) or 'R-1', 'R-2', 'R-3', 'R-4' (ratoon stages).",
            "For Drip Irrigation: Dripflag = 1 (True) or Dripflag = 0 (False).",
            "For Irrigation Source: irrigation column (e.g. 'BORE WELL', 'OPEN WELL', 'CANAL BAILING').",
            "For Mechanised Harvesting Suitability: PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '8 FEET') or spacing >= 4.5ft.",
            "For Loans: CropLoanFeasibility_UID IS NOT NULL for agriculture loans; FertilizerScheduleM_UID IS NOT NULL for fertilizer loans.",
            "Cumulative / To-Date Registration: RegisteredDate <= 'YYYY-MM-DD'; On-Date Registration: RegisteredDate = 'YYYY-MM-DD'.",
            "For comparing registrations across seasons (e.g. 2025 vs 2026), use conditional aggregation (SUM(CASE WHEN R.season = 2025 THEN R.Extent ELSE 0 END)) grouped by R.location_cd to avoid ambiguous column errors."
        ],
        "sql_patterns": [
            {
                "description": "Compare 2025 and 2026 Registration by Unit",
                "sql": "SELECT R.location_cd AS Unit, COUNT(DISTINCT CASE WHEN R.season = 2025 THEN R.RyotM_UID END) AS RegisteredFarmers_2025, COUNT(DISTINCT CASE WHEN R.season = 2026 THEN R.RyotM_UID END) AS RegisteredFarmers_2026, SUM(CASE WHEN R.season = 2025 THEN R.Extent ELSE 0 END) AS RegisteredExtent_2025, SUM(CASE WHEN R.season = 2026 THEN R.Extent ELSE 0 END) AS RegisteredExtent_2026 FROM dbo.MIS_CMS_Registration AS R WHERE R.season IN (2025, 2026) AND R.location_cd IN ('SNR', 'SGA', 'MOD') GROUP BY R.location_cd ORDER BY R.location_cd;"
            },
            {
                "description": "Registered farmers by division in Unit 1 (Sakthinagar)",
                "sql": "SELECT R.division AS Division, COUNT(DISTINCT R.RyotM_UID) AS RegisteredFarmersCount, COUNT(DISTINCT R.PlotNo) AS RegisteredPlotsCount, ROUND(SUM(R.Extent), 2) AS RegisteredExtentAcres FROM dbo.MIS_CMS_Registration AS R WHERE R.location_cd = 'SNR' GROUP BY R.division ORDER BY RegisteredFarmersCount DESC;"
            },
            {
                "description": "Registered farmers by division in Unit 2 (Sivaganga)",
                "sql": "SELECT R.division AS Division, COUNT(DISTINCT R.RyotM_UID) AS RegisteredFarmersCount, COUNT(DISTINCT R.PlotNo) AS RegisteredPlotsCount, ROUND(SUM(R.Extent), 2) AS RegisteredExtentAcres FROM dbo.MIS_CMS_Registration AS R WHERE R.location_cd = 'SGA' GROUP BY R.division ORDER BY RegisteredFarmersCount DESC;"
            },
            {
                "description": "Registered farmers by division in Unit 4 (Modakurichi)",
                "sql": "SELECT R.division AS Division, COUNT(DISTINCT R.RyotM_UID) AS RegisteredFarmersCount, COUNT(DISTINCT R.PlotNo) AS RegisteredPlotsCount, ROUND(SUM(R.Extent), 2) AS RegisteredExtentAcres FROM dbo.MIS_CMS_Registration AS R WHERE R.location_cd = 'MOD' GROUP BY R.division ORDER BY RegisteredFarmersCount DESC;"
            },
            {
                "description": "Farmers with Drip Irrigation by Division",
                "sql": "SELECT R.division, COUNT(DISTINCT R.RyotM_UID) AS DripFarmersCount, SUM(R.Extent) AS DripExtentAcres FROM dbo.MIS_CMS_Registration AS R WHERE R.Dripflag = 1 AND R.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration) GROUP BY R.division;"
            },
            {
                "description": "Ryots who have not farmed with us on and off (registered, left, and returned)",
                "sql": "WITH RyotSeasons AS (\n    SELECT DISTINCT \n        R.RyotM_UID,\n        CAST(R.season AS INT) AS season,\n        R.division,\n        R.section,\n        R.village\n    FROM dbo.MIS_CMS_Registration R\n),\nSeasonLag AS (\n    SELECT \n        RyotM_UID,\n        season,\n        division,\n        section,\n        village,\n        LAG(season) OVER (PARTITION BY RyotM_UID ORDER BY season) AS PrevSeason\n    FROM RyotSeasons\n)\nSELECT TOP 50 \n    SL.RyotM_UID,\n    SL.division AS Division,\n    SL.section AS Section,\n    SL.village AS Village,\n    SL.PrevSeason AS PreviousRegisteredSeason,\n    SL.season AS ReturnedSeason,\n    (SL.season - SL.PrevSeason - 1) AS MissedSeasonsGap\nFROM SeasonLag SL\nWHERE SL.PrevSeason IS NOT NULL \n  AND (SL.season - SL.PrevSeason) > 1\nORDER BY SL.season DESC, SL.RyotM_UID;",
            },
            {
                "description": "Large Ryots in Numbers who have Drip facility at their disposal",
                "sql": "SELECT COUNT(*) AS LargeRyotsWithDrip\nFROM (\n    SELECT RyotM_UID, SUM(Extent) AS TotalExtent\n    FROM dbo.MIS_CMS_Registration\n    WHERE Dripflag = 1\n      AND season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)\n    GROUP BY RyotM_UID\n    HAVING SUM(Extent) > 5\n) AS LargeRyots;"
            },
            {
                "description": "Large Ryots in Numbers who do not have drips in their fields for irrigation",
                "sql": "WITH RyotData AS (\n    SELECT\n        RyotM_UID,\n        SUM(Extent) AS TotalExtent,\n        MAX(CASE WHEN Dripflag = 1 THEN 1 ELSE 0 END) AS HasDrip\n    FROM dbo.MIS_CMS_Registration\n    WHERE Season = 2025\n    GROUP BY RyotM_UID\n)\nSELECT COUNT(*) AS TotalRyots\nFROM RyotData\nWHERE TotalExtent > 5\n  AND HasDrip = 0;"
            },
            {
                "description": "Small Ryots in Numbers who do not have drips in their fields for irrigation",
                "sql": "WITH RyotData AS (\n    SELECT\n        RyotM_UID,\n        SUM(Extent) AS TotalExtent,\n        MAX(CASE WHEN Dripflag = 1 THEN 1 ELSE 0 END) AS HasDrip\n    FROM dbo.MIS_CMS_Registration\n    WHERE Season = 2025\n    GROUP BY RyotM_UID\n)\nSELECT COUNT(*) AS TotalRyots\nFROM RyotData\nWHERE TotalExtent < 2.5\n  AND HasDrip = 0;"
            },
            {
                "description": "Fields with Spacing >= 4.5ft for Mechanised Harvesting",
                "sql": "SELECT COUNT(DISTINCT R.PlotM_UID) AS MechanisedEligibleFields, SUM(R.Extent) AS EligibleExtentAcres FROM dbo.MIS_CMS_Registration AS R WHERE R.season = 2025 AND R.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '8 FEET');"
            }
        ]
    },
    "cane_balance_area": {
        "title": "Standing Crop Balance Area (Unharvested Crop Analytics)",
        "description": "Standing crop area remaining in the field to be harvested. Calculated at plot level in dbo.MIS_CMS_Registration using PlotOverDate: plots where PlotOverDate = '1900-01-01' (unset) or PlotOverDate > GETDATE(). Also tracked at company reporting level in dbo.MIS_CMS_MD_Registration_Review (Bal_extent). NOTE: Balance Area is NOT Closing Area.",
        "primary_table": "dbo.MIS_CMS_Registration",
        "related_tables": ["dbo.MIS_CMS_MD_Registration_Review"],
        "key_metric": "SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END)",
        "metric_unit": "Acres",
        "date_column": "DateOfPlantRatoon",
        "keywords": [
            "balance area", "bal_extent", "standing crop", "unharvested area", "standing cane",
            "balance cane", "agewise balance", "monthwise balance", "standing area", "balance area for the day"
        ],
        "common_columns": [
            "Extent", "PlotOverDate", "DateOfPlantRatoon", "season", "location_cd", "division", "section", "varietyname", "PlantRatoon"
        ],
        "rules": [
            "CRITICAL BALANCE AREA CALCULATION: In dbo.MIS_CMS_Registration, unharvested standing crop has PlotOverDate = '1900-01-01' or PlotOverDate > GETDATE(). Therefore, Balance Area = SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END).",
            "Harvested (Plot-Over) Area = SUM(CASE WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END).",
            "Total Registered Area = Balance Area + Plot-Over Area = SUM(R.Extent).",
            "CRITICAL DISTINCTION: Balance Area is standing crop in the field. Do NOT confuse Balance Area with Closing Area. Closing Area is from dbo.MIS_CMS_FARMER_COUNT_DATA1 (closing_extent).",
            "For company-level monthly reported balance area, query dbo.MIS_CMS_MD_Registration_Review: SUM(Bal_extent) WHERE Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review).",
            "For standing crop age breakdown of balance area: Calculate DATEDIFF(month, R.DateOfPlantRatoon, GETDATE()) from dbo.MIS_CMS_Registration WHERE (R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)) AND R.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)."
        ],
        "sql_patterns": [
            {
                "description": "Standing Crop Balance Area vs Harvested Area by Season",
                "sql": "SELECT R.season, SUM(R.Extent) AS TotalRegisteredArea, SUM(CASE WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END) AS PlotOverArea, SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END) AS BalanceArea FROM dbo.MIS_CMS_Registration AS R WHERE R.season IN (2024, 2025, 2026) GROUP BY R.season ORDER BY R.season;"
            },
            {
                "description": "Current Balance Area for the Day from Review Table",
                "sql": "SELECT TOP 1 M.Rep_date, SUM(M.Bal_extent) AS TotalBalanceAreaAcres FROM dbo.MIS_CMS_MD_Registration_Review AS M WHERE M.Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review) GROUP BY M.Rep_date;"
            },
            {
                "description": "Age Slabs in Balance Area of Cane for the Day",
                "sql": "WITH StandingPlots AS (\n    SELECT\n        CASE\n            WHEN DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) < 300 THEN 'Below 300 Days (<10 Mo)'\n            WHEN DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) <= 360 THEN '300 - 360 Days (10-12 Mo)'\n            ELSE 'Above 360 Days (>12 Mo)'\n        END AS AgeSlab,\n        CASE\n            WHEN DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) < 300 THEN 1\n            WHEN DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) <= 360 THEN 2\n            ELSE 3\n        END AS SlabOrder,\n        R.Extent\n    FROM dbo.MIS_CMS_Registration R\n    WHERE (R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE))\n      AND R.DateOfPlantRatoon IS NOT NULL\n      AND R.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)\n)\nSELECT\n    AgeSlab,\n    COUNT(*) AS NumberOfPlots,\n    ROUND(SUM(Extent), 2) AS BalanceAreaInAcres\nFROM StandingPlots\nGROUP BY AgeSlab, SlabOrder\nORDER BY SlabOrder;",
            },
            {
                "description": "Age-wise Standing Crop Balance Area",
                "sql": "SELECT DATEDIFF(month, R.DateOfPlantRatoon, GETDATE()) AS CaneAgeMonths, COUNT(DISTINCT R.PlotM_UID) AS PlotCount, SUM(R.Extent) AS BalanceStandingAcres FROM dbo.MIS_CMS_Registration AS R WHERE (R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)) AND R.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration) AND R.DateOfPlantRatoon IS NOT NULL GROUP BY DATEDIFF(month, R.DateOfPlantRatoon, GETDATE()) ORDER BY CaneAgeMonths;"
            }
        ]
    },
    "closing_area_and_farmer_stats": {
        "title": "Closing Area & Farmer Count Analytics",
        "description": "Farmer master extension, active farmer counts, new farmers, exit/discontinued farmers, and net closing area from daily reporting records.",
        "primary_table": "dbo.MIS_CMS_FARMER_COUNT_DATA1",
        "related_tables": ["dbo.MIS_CMS_Registration"],
        "key_metric": "SUM(closing_extent)",
        "metric_unit": "Acres (Extent), Farmers (Nos)",
        "date_column": "rep_date",
        "keywords": [
            "closing area", "closing extent", "active farmers", "net farmer count",
            "new farmers", "discontinued farmers", "exit farmers", "farmer extent", "opening extent",
            "discontinued extent", "exit from sugar cane", "closing nos"
        ],
        "common_columns": [
            "rep_date", "divname", "secname", "closing_nos", "new_farmer_nos",
            "discontined_nos", "closing_extent", "Opening_nos", "Opening_extent", "discontined_extent"
        ],
        "rules": [
            "CRITICAL DISTINCTION: Closing Area (closing_extent) in dbo.MIS_CMS_FARMER_COUNT_DATA1 is the net active farmer extent at the close of reporting. It equals Opening_extent + additions - plotover - discontinued. It is NOT standing crop balance area.",
            "For current active farmer count: SELECT SUM(closing_nos) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 WHERE rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1).",
            "For current closing area: SELECT SUM(closing_extent) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 WHERE rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1).",
            "To get farmer count or closing area by division: GROUP BY divname on latest rep_date.",
            "For discontinued / exit farmers count and extent: SUM(discontined_nos) and SUM(discontined_extent) on latest rep_date."
        ],
        "sql_patterns": [
            {
                "description": "Closing Area and Active Farmers by Division",
                "sql": "SELECT F.divname AS Division, SUM(F.closing_nos) AS ActiveFarmers, SUM(F.closing_extent) AS ClosingAreaAcres FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 AS F WHERE F.rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1) GROUP BY F.divname ORDER BY ClosingAreaAcres DESC;"
            },
            {
                "description": "Discontinued / Exit Farmers during current period",
                "sql": "SELECT F.divname, SUM(F.discontined_nos) AS DiscontinuedFarmers, SUM(F.discontined_extent) AS DiscontinuedExtentAcres FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 AS F WHERE F.rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1) GROUP BY F.divname;"
            }
        ]
    },
    "farmer_history": {
        "title": "Farmer History & Multi-Season Plot Analytics",
        "description": "End-to-end historical performance of individual sugarcane growers: historical cane supply across seasons, plot history, crop types, planting dates, variety, and comparison of registered, plot-over, and balance area.",
        "primary_table": "dbo.MIS_CMS_Plotwise_Supply",
        "related_tables": ["dbo.mis_cms_weighment", "dbo.MIS_CMS_Registration"],
        "key_metrics": {
            "cane_supplied": "SUM(W.NetWeight) or SUM(P.Total_Qty)",
            "crushed_quantity": "SUM(P.Crushed_Qty)",
            "registered_area": "SUM(R.Extent)",
            "balance_area": "SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END)"
        },
        "metric_unit": "Tonnes (Supply), Acres (Extent)",
        "keywords": [
            "farmer history", "ryot history", "farmer performance", "farmer plot history", "plots of farmer",
            "grower history", "historical supply of farmer", "farmer cane supply across seasons", "compare farmer supply",
            "plots with no supply", "unsupplied plots", "farmer plots", "ryot plots"
        ],
        "common_columns": [
            "FarmerNo", "Farmer_name", "PlotNo", "season", "Extent", "VarietyName", "PlantRatoon",
            "DateOfPlantRatoon", "PlotOverDate", "Crushed_Qty", "Total_Qty", "ryotno", "ryotname", "wgt_season"
        ],
        "rules": [
            "FARMER IDENTIFIER: FarmerNo in dbo.MIS_CMS_Plotwise_Supply corresponds to ryotno in dbo.mis_cms_weighment. To search by farmer number, filter WHERE P.FarmerNo = '<FarmerNo>' or W.ryotno = '<FarmerNo>'.",
            "FARMER DISAMBIGUATION: When user specifies a farmer name instead of number, search using LIKE '%name%'. If multiple distinct farmers match, list the matching farmer numbers and names for user clarification.",
            "HISTORICAL SUPPLY ACROSS SEASONS: Query dbo.MIS_CMS_Plotwise_Supply (or dbo.mis_cms_weighment) grouped by season to show multi-season performance without multiplying records.",
            "PLOT HISTORY: To list all plots of a farmer, query dbo.MIS_CMS_Plotwise_Supply (P.PlotNo, P.Extent, P.VarietyName, P.PlantRatoon, P.DateOfPlantRatoon, P.PlotOverDate, P.Crushed_Qty) or dbo.MIS_CMS_Registration.",
            "PLOTS WITHOUT RECORDED SUPPLY: Left join dbo.MIS_CMS_Registration (R) to dbo.MIS_CMS_Plotwise_Supply (P) on R.PlotNo = P.PlotNo AND CAST(R.season AS INT) = CAST(P.season AS INT) WHERE (P.PlotNo IS NULL OR ISNULL(P.Total_Qty, 0) = 0).",
            "AREA COMPARISONS FOR FARMER: Compare Registered Area (SUM(R.Extent)), Plot-Over Area (PlotOverDate <= GETDATE()), and Balance Area (PlotOverDate = '1900-01-01' or > GETDATE())."
        ],
        "sql_patterns": [
            {
                "description": "Historical cane supply of a farmer across all available seasons",
                "sql": "SELECT P.season AS Season, P.FarmerNo, P.Farmer_name, COUNT(DISTINCT P.PlotNo) AS TotalPlots, SUM(P.Extent) AS TotalExtentAcres, SUM(P.Crushed_Qty) AS CrushedTonnes, SUM(P.Total_Qty) AS TotalSupplyTonnes FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.FarmerNo = '64534' GROUP BY P.season, P.FarmerNo, P.Farmer_name ORDER BY P.season;"
            },
            {
                "description": "Complete plot history of a farmer",
                "sql": "SELECT P.season, P.PlotNo, P.Extent, P.VarietyName, P.PlantRatoon, P.DateOfPlantRatoon, P.PlotOverDate, P.Crushed_Qty, P.Total_Qty FROM dbo.MIS_CMS_Plotwise_Supply AS P WHERE P.FarmerNo = '64534' ORDER BY P.season DESC, P.PlotNo;"
            },
            {
                "description": "Plots of a farmer with no recorded supply in a season",
                "sql": "SELECT R.PlotNo, R.Extent, R.varietyname, R.PlantRatoon, R.DateOfPlantRatoon, R.division, R.section FROM dbo.MIS_CMS_Registration AS R LEFT JOIN dbo.MIS_CMS_Plotwise_Supply AS P ON R.PlotNo = P.PlotNo AND CAST(R.season AS INT) = CAST(P.season AS INT) WHERE R.season = 2025 AND R.RyotM_UID = (SELECT TOP 1 RyotM_UID FROM dbo.mis_cms_weighment WHERE ryotno = '64534') AND (P.PlotNo IS NULL OR ISNULL(P.Total_Qty, 0) = 0);"
            }
        ]
    },
    "target_vs_achievement": {
        "title": "Target vs Achievement Analytics",
        "description": "Comparison of planting and registration targets against actual achievements by division, section, and season.",
        "primary_table": "dbo.MIS_CMS_Target_data",
        "related_tables": ["dbo.MIS_CMS_Registration"],
        "key_metrics": {
            "target_plant": "SUM(Plant_extent)",
            "target_ratoon": "SUM(Ratoon_extent)",
            "total_target": "SUM(Plant_extent + Ratoon_extent)"
        },
        "metric_unit": "Acres",
        "date_column": "Target_Date",
        "keywords": [
            "target", "target vs achievement", "achievement", "planting target",
            "target to date", "divisionwise target", "sectionwise target"
        ],
        "common_columns": [
            "Target_Date", "Target_To_date", "Plant_extent", "Ratoon_extent",
            "division_name", "section_name", "season", "Weekno", "Location_CD"
        ],
        "rules": [
            "Total Target Area = SUM(Plant_extent + Ratoon_extent) from dbo.MIS_CMS_Target_data.",
            "Filter by season and division_name / section_name.",
            "Compare with actual registered extent from dbo.MIS_CMS_Registration."
        ],
        "sql_patterns": [
            {
                "description": "Division-wise Target vs Achievement for a Season",
                "sql": "SELECT T.division_name, SUM(T.Plant_extent + T.Ratoon_extent) AS TargetExtentAcres FROM dbo.MIS_CMS_Target_data AS T WHERE T.season = 2025 GROUP BY T.division_name;"
            }
        ]
    },
    "setts_supply": {
        "title": "Cane Setts Supply & Seed Distribution",
        "description": "Sugarcane setts (seed cane) supply, receipt, rates, and supplier/receiver ryot records.",
        "primary_table": "dbo.MIS_CMS_Setts_Supply_Receipt",
        "related_tables": ["dbo.MIS_CMS_Plotwise_Supply"],
        "key_metric": "SUM(sup_Qtyintonnes)","SUM(rec_Qtyintonnes)"
        "metric_unit": "Tonnes / Numbers",
        "date_column": "sup_docdate",
        "keywords": [
            "setts", "setts supply", "setts receipt", "seed cane", "setts qty",
            "setts tonnes", "setts only", "setts supplier"
        ],
        "common_columns": [
            "sup_docdate", "sup_Qtyintonnes", "sup_Qtyinnumbers", "sup_division", "sup_section",
            "sup_varietname", "Rec_Docdate", "Rec_Qtyintonnes", "Sup_season", "Location_cd"
        ],
        "rules": [
            "sup_Qtyintonnes represents supplied setts quantity in tonnes.",
            "Rec_Qtyintonnes represents received setts quantity in tonnes.",
            "Filter by Sup_season or sup_docdate."
        ],
        "sql_patterns": [
            {
                "description": "Total setts supplied by division",
                "sql": "SELECT S.sup_division, SUM(S.sup_Qtyintonnes) AS TotalSettsTonnes FROM dbo.MIS_CMS_Setts_Supply_Receipt AS S WHERE S.Sup_season = 2025 GROUP BY S.sup_division;"
            }
        ]
    },
    "subsidies_and_loans": {
        "title": "Subsidies, Loans & Financial Facilities",
        "description": "Farmer loan feasibility linkages, fertilizer schedule loans, drip subsidies, and setts transport subsidies.",
        "primary_table": "dbo.MIS_CMS_Registration",
        "related_tables": ["dbo.MIS_CMS_Setts_Supply_Receipt", "dbo.mis_cms_weighment"],
        "key_metrics": {
            "drip_subsidy_farmers": "COUNT(DISTINCT RyotM_UID) WHERE Dripflag = 1",
            "setts_transport_subsidy": "SUM(Rec_tr_subs_amount)"
        },
        "metric_unit": "Ryots / INR",
        "keywords": [
            "subsidy", "subsidies", "availed subsidy", "not availed subsidy", "loan", "crop loan",
            "fertilizer loan", "drip subsidy", "transport subsidy", "setts subsidy", "financial support", "availed of any subsidy"
        ],
        "common_columns": [
            "RyotM_UID", "CropLoanFeasibility_UID", "FertilizerScheduleM_UID", "Dripflag", "Extent", "division", "section"
        ],
        "rules": [
            "In Sakthi Sugars operational database (MIS_AI), subsidy and financial linkages are tracked across registration and setts receipt tables.",
            "For Setts Transport Subsidies: Use Rec_tr_subs_amount and Revised_Transport_Subsidy_Amount_Add from dbo.MIS_CMS_Setts_Supply_Receipt.",
            "For Crop Loans: CropLoanFeasibility_UID is recorded in dbo.MIS_CMS_Registration.",
            "For Fertilizer Loans: FertilizerScheduleM_UID is recorded in dbo.MIS_CMS_Registration.",
            "For Drip Irrigation Facility: Dripflag = 1 from dbo.MIS_CMS_Registration.",
            "For Ryots who have NOT received Setts Transport Subsidies: Query ryots from dbo.mis_cms_weighment WHERE RyotM_UID NOT IN (SELECT DISTINCT SettsReceiver_RyotM_UID FROM dbo.MIS_CMS_Setts_Supply_Receipt WHERE Rec_tr_subs_amount > 0 AND SettsReceiver_RyotM_UID IS NOT NULL)."
        ],
        "sql_patterns": [
            {
                "description": "Ryots with Setts Transport Subsidies",
                "sql": "SELECT S.Rec_division, COUNT(DISTINCT S.SettsReceiver_RyotM_UID) AS BeneficiaryRyots, SUM(S.Rec_tr_subs_amount) AS TotalTransportSubsidyAmt FROM dbo.MIS_CMS_Setts_Supply_Receipt AS S WHERE S.Rec_tr_subs_amount > 0 GROUP BY S.Rec_division;"
            },
            {
                "description": "Ryots who have not availed of Setts Transport Subsidy",
                "sql": "SELECT TOP 100 W.ryotno, W.ryotname, W.division, W.section FROM dbo.mis_cms_weighment AS W WHERE W.RyotM_UID IS NOT NULL AND W.RyotM_UID NOT IN (SELECT DISTINCT S.SettsReceiver_RyotM_UID FROM dbo.MIS_CMS_Setts_Supply_Receipt AS S WHERE S.Rec_tr_subs_amount > 0 AND S.SettsReceiver_RyotM_UID IS NOT NULL) GROUP BY W.ryotno, W.ryotname, W.division, W.section;"
            }
        ]
    },
    "cane_diversion": {
        "title": "Cane Diversion",
        "description": "Records of sugarcane diverted from registered units to other units or sugar factories.",
        "primary_table": "dbo.MIS_CMS_Cane_Divertion",
        "key_metric": "SUM(netweight)",
        "metric_unit": "Tonnes",
        "date_column": "weighmentdate",
        "keywords": [
            "diversion", "diverted", "diverted cane", "diverted unit", "registered unit"
        ],
        "common_columns": [
            "weighmentdate", "netweight", "Registered_unit_name", "Diverted_unit_name",
            "division", "section", "varietyname", "PlantRatoon"
        ],
        "rules": [
            "netweight represents diverted quantity in tonnes.",
            "Filter by weighmentdate."
        ],
        "sql_patterns": [
            {
                "description": "Total diverted cane quantity",
                "sql": "SELECT D.Registered_unit_name, D.Diverted_unit_name, SUM(D.netweight) AS DivertedTonnes FROM dbo.MIS_CMS_Cane_Divertion AS D WHERE YEAR(D.weighmentdate) = 2025 GROUP BY D.Registered_unit_name, D.Diverted_unit_name;"
            }
        ]
    },
    "rainfall_weather": {
        "title": "Rainfall & Weather Data",
        "description": "Daily rainfall, temperature, and humidity records across factory command areas.",
        "primary_table": "dbo.MIS_Rainfall_data",
        "related_tables": ["dbo.mis_cms_weighment"],
        "key_metric": "SUM(Rainfallcms)",
        "metric_unit": "Centimeters (cms)",
        "date_column": "DocumentDate",
        "keywords": [
            "rainfall", "rain", "temperature", "humidity", "weather", "rainfallcms", "min temp", "max temp",
            "rainfall comparison", "divisionwise rainfall", "selected date rainfall",
            "rainfall increased", "cane supply decreased", "rainfall vs cane supply", "weather impact on crushing"
        ],
        "common_columns": [
            "DocumentDate", "Location", "DivShortname", "Rainfallcms", "Rainfallunits",
            "Minimumtemp", "Maximumtemp", "Humidity", "season"
        ],
        "rules": [
            "Rainfall is measured in centimeters (Rainfallcms).",
            "The date column is DocumentDate (NEVER write RainDate).",
            "For season or annual rainfall queries (e.g. '2024 season' or '2024'), filter by YEAR(DocumentDate) = 2024 or season = 2024. DO NOT filter by DocumentDate = (SELECT MAX(DocumentDate)) unless specifically asked for the latest single day.",
            "To group by division/location: GROUP BY DivShortname or Location.",
            "To compare rainfall across years: GROUP BY YEAR(DocumentDate).",
            "To find periods where rainfall increased while cane supply/crushing decreased: Correlate monthly aggregated rainfall from dbo.MIS_Rainfall_data with cane weighment from dbo.mis_cms_weighment using CTEs, LAG() window functions, and join on Year and Month."
        ],
        "sql_patterns": [
            {
                "description": "Division-wise total rainfall for 2024 season",
                "sql": "SELECT R.DivShortname AS Division, SUM(R.Rainfallcms) AS TotalRainfallCms FROM dbo.MIS_Rainfall_data AS R WHERE YEAR(R.DocumentDate) = 2024 GROUP BY R.DivShortname ORDER BY TotalRainfallCms DESC;"
            },
            {
                "description": "Total rainfall by division for a period",
                "sql": "SELECT R.DivShortname, SUM(R.Rainfallcms) AS TotalRainfallCms FROM dbo.MIS_Rainfall_data AS R WHERE R.DocumentDate >= '2025-01-01' AND R.DocumentDate <= '2025-12-31' GROUP BY R.DivShortname;"
            },
            {
                "description": "Year-over-Year Rainfall Comparison",
                "sql": "SELECT YEAR(R.DocumentDate) AS RainfallYear, SUM(R.Rainfallcms) AS TotalRainfallCms FROM dbo.MIS_Rainfall_data AS R GROUP BY YEAR(R.DocumentDate) ORDER BY RainfallYear DESC;"
            },
            {
                "description": "Periods where rainfall increased while cane supply decreased",
                "sql": "WITH MonthlyRain AS (\n    SELECT YEAR(R.DocumentDate) AS Yr, MONTH(R.DocumentDate) AS Mnth, DATENAME(month, R.DocumentDate) AS MonthName, SUM(R.Rainfallcms) AS TotalRainfall, LAG(SUM(R.Rainfallcms)) OVER (ORDER BY YEAR(R.DocumentDate), MONTH(R.DocumentDate)) AS PrevRainfall\n    FROM dbo.MIS_Rainfall_data AS R\n    GROUP BY YEAR(R.DocumentDate), MONTH(R.DocumentDate), DATENAME(month, R.DocumentDate)\n),\nMonthlyCane AS (\n    SELECT YEAR(W.WeighmentDate) AS Yr, MONTH(W.WeighmentDate) AS Mnth, SUM(W.NetWeight) AS TotalCaneCrushed, LAG(SUM(W.NetWeight)) OVER (ORDER BY YEAR(W.WeighmentDate), MONTH(W.WeighmentDate)) AS PrevCaneCrushed\n    FROM dbo.mis_cms_weighment AS W\n    GROUP BY YEAR(W.WeighmentDate), MONTH(W.WeighmentDate)\n)\nSELECT R.Yr, R.Mnth, R.MonthName, R.TotalRainfall, R.PrevRainfall, C.TotalCaneCrushed, C.PrevCaneCrushed\nFROM MonthlyRain AS R\nINNER JOIN MonthlyCane AS C ON R.Yr = C.Yr AND R.Mnth = C.Mnth\nWHERE R.TotalRainfall > R.PrevRainfall AND C.TotalCaneCrushed < C.PrevCaneCrushed\nORDER BY R.Yr, R.Mnth;"
            }
        ]
    },
    "historical_sugar_recovery_rate": {
        "title": "Historical Sugar Recovery Rate — 2021 to 2025",
        "description": "Officially reported historical sugar recovery rate (%) from Sakthi Sugars annual report (2021 to 2025). Source: Sugar_Data.xlsx (RECOVERY (%) column).",
        "source": "Sakthi Sugars Annual Report, RECOVERY (%) column",
        "primary_table": "Annual Report (Sugar_Data.xlsx) — Knowledge Base",
        "key_metric": "Sugar Recovery Rate (%)",
        "metric_unit": "%",
        "keywords": [
            "sugar recovery rate", "recovery rate", "recovery %", "recovery percentage",
            "sugar recovery", "historical sugar recovery", "historical recovery rate",
            "annual recovery rate", "recovery rate trend", "highest recovery rate",
            "lowest recovery rate", "compare recovery rate", "compare sugar recovery",
            "compare the sugar recovery rate", "recovery rate from 2021 to 2025",
            "sugar recovery rate from 2021 to 2025", "recovery rate in 2021",
            "recovery rate in 2022", "recovery rate in 2023", "recovery rate in 2024",
            "recovery rate in 2025", "recovery rate in 2026", "annual recovery rate trend",
            "difference in recovery rate", "did the recovery rate improve or decline",
            "recovery"
        ],
        "common_columns": [
            "Year", "RecoveryRate", "RECOVERY (%)"
        ],
        "historical_data": [
            {"Year": 2021, "RecoveryRate": 8.96, "RecoveryRateStr": "8.96%"},
            {"Year": 2022, "RecoveryRate": 9.34, "RecoveryRateStr": "9.34%"},
            {"Year": 2023, "RecoveryRate": 9.41, "RecoveryRateStr": "9.41%"},
            {"Year": 2024, "RecoveryRate": 8.96, "RecoveryRateStr": "8.96%"},
            {"Year": 2025, "RecoveryRate": 8.18, "RecoveryRateStr": "8.18%"}
        ],
        "additional_verified_data": {
            2026: {"Year": 2026, "RecoveryRate": 7.91, "RecoveryRateStr": "7.91%"}
        },
        "summary": {
            "period": "2021 to 2025",
            "highest": {"year": 2023, "recovery_rate": 9.41, "recovery_rate_str": "9.41%"},
            "lowest": {"year": 2025, "recovery_rate": 8.18, "recovery_rate_str": "8.18%"},
            "diff_2023_2025_pp": -1.23,
            "diff_2023_2025_pct": -13.07,
            "diff_2024_2025_pp": -0.78,
            "diff_2024_2025_pct": -8.71
        },
        "rules": [
            "Sugar Recovery Rate (%) is the reported percentage of sugar recovered from sugarcane processed, according to Sakthi Sugars' applicable reporting methodology.",
            "Use ONLY the officially reported values in the annual report's RECOVERY (%) column (Sugar_Data.xlsx). Do NOT recalculate or derive these values.",
            "Do NOT modify the original Excel file. Do NOT modify, delete, or overwrite any other columns.",
            "Do NOT add sugarcane crushed, sugar produced, turnover, profit, depreciation, equity dividend, or gross block figures to this Knowledge Base entry.",
            "Do NOT use those other columns to calculate or derive recovery rates.",
            "Preserve the values exactly as reported, including two decimal places: 2021: 8.96%, 2022: 9.34%, 2023: 9.41%, 2024: 8.96%, 2025: 8.18%.",
            "When asked for the recovery rate for a particular year between 2021 and 2025, return the corresponding reported value.",
            "When asked to compare recovery rates, provide a year-wise comparison in chronological order (2021: 8.96%, 2022: 9.34%, 2023: 9.41%, 2024: 8.96%, 2025: 8.18%).",
            "When asked for the highest recovery rate during this period, return 2023 — 9.41%.",
            "When asked for the lowest recovery rate during this period, return 2025 — 8.18%.",
            "When comparing two years, distinguish percentage-point differences from percentage changes: (1) Between 2023 (9.41%) and 2025 (8.18%): percentage-point difference is -1.23 percentage points (decline of 1.23 pp), percentage change is -13.07% decline; (2) Between 2024 (8.96%) and 2025 (8.18%): percentage-point difference is -0.78 percentage points (decline of 0.78 pp), percentage change is -8.71% decline.",
            "Do not confuse sugar recovery rate with sugar production or sugarcane crushing quantity. Recovery rate is a percentage metric (%), while sugar production and cane crushing are volumetric/tonnage metrics.",
            "Do not invent values for years that are not included in this Knowledge Base entry.",
            "If the user asks about another year, retrieve its recovery rate from a verified source (e.g., 2026 reported value in the annual report is 7.91%). For unverified years, clarify that verified records cover 2021 to 2025.",
            "If the published report and a database result differ, identify the source of each value (Annual Report vs Weighbridge Operational DB) rather than silently replacing one with the other.",
            "This metric is an authoritative Knowledge Base entry and is NOT stored in SQL Server operational tables. Do not generate SQL queries against SQL Server for this Knowledge Base entry."
        ],
        "visualization_rules": [
            "Chart type: Line chart or bar chart.",
            "X-axis: Year.",
            "Y-axis: Recovery Rate (%).",
            "Data points: 2021 = 8.96, 2022 = 9.34, 2023 = 9.41, 2024 = 8.96, 2025 = 8.18.",
            "Display the percentage symbol in tooltips.",
            "Highlight the highest (2023: 9.41%) and lowest (2025: 8.18%) values where appropriate.",
            "Do not include other annual-report metrics in the chart."
        ]
    },
    "plot_disposal_loss": {
        "title": "Field Crop Disposal, Perished Crops & Loss Analytics",
        "description": "Plot-level disposal types and loss tracking (perished crops, cut for setts, local crushing/jaggery, diverted to other factory, otherwise disposal, crop transfer) and disposal extent (acres).",
        "primary_table": "dbo.MIS_CMS_Plot_DisposalExtent",
        "related_tables": ["dbo.MIS_CMS_Registration", "dbo.mis_cms_weighment"],
        "key_metrics": {
            "disposal_extent": "SUM(odextent)",
            "plot_count": "COUNT(DISTINCT PlotM_UID)"
        },
        "metric_unit": "Acres (Extent), Plots",
        "date_column": "DocumentDate",
        "keywords": [
            "perished", "perished cane", "perished crop", "perished extent", "crop loss", "died",
            "drought loss", "flood loss", "disease loss", "cut for setts", "local crushing", "jaggery",
            "country sugar", "otherwise disposal", "o.d", "crop transfer", "divert to other factory",
            "plot disposal extent", "odextent", "disposal type", "disposal types", "field loss"
        ],
        "common_columns": [
            "DisposalType", "odextent", "Season", "division", "section", "village", "taluk",
            "varietyname", "plantratoon", "plotover_flag", "Location_cd", "DocumentDate"
        ],
        "rules": [
            "In dbo.MIS_CMS_Plot_DisposalExtent, disposal type is in column DisposalType ('PERISHED', 'CUT FOR SETTS', 'LOCAL CRUSHING', 'O.D', 'DIVERT TO OTHER FACTORY', 'CROP TRANSFER', 'SUPPLY TO CRUSHING').",
            "Disposal extent is in column odextent (DECIMAL, in Acres).",
            "To calculate perished cane area: WHERE DisposalType = 'PERISHED'.",
            "To calculate local crushing / jaggery cane area: WHERE DisposalType = 'LOCAL CRUSHING'.",
            "To calculate seed setts cut extent: WHERE DisposalType = 'CUT FOR SETTS'.",
            "Season is recorded in column Season. Unit is Location_cd ('SNR', 'SGA', 'MOD')."
        ],
        "sql_patterns": [
            {
                "description": "Perished crop extent by division and season",
                "sql": "SELECT D.division, SUM(D.odextent) AS PerishedExtentAcres, COUNT(DISTINCT D.PlotM_UID) AS PlotsCount FROM dbo.MIS_CMS_Plot_DisposalExtent AS D WHERE D.DisposalType = 'PERISHED' AND D.Season = '2025' GROUP BY D.division ORDER BY PerishedExtentAcres DESC;"
            },
            {
                "description": "Disposal breakdown across all disposal types for a season",
                "sql": "SELECT D.DisposalType, SUM(D.odextent) AS TotalExtentAcres, COUNT(DISTINCT D.PlotM_UID) AS PlotsCount FROM dbo.MIS_CMS_Plot_DisposalExtent AS D WHERE D.Season = '2025' GROUP BY D.DisposalType ORDER BY TotalExtentAcres DESC;"
            }
        ]
    },
    "transport_and_logistics": {
        "title": "Cane Transport, Vehicle Fleet & Logistics Analytics",
        "description": "Weighbridge transport logistics, vehicle types (Lorry, Tipper, Tractor, Dunlop animal cart), fuel types, cutting and transport rates, diesel issues, burnt cane, and foreign material deductions.",
        "primary_table": "dbo.mis_cms_weighment",
        "related_tables": ["dbo.MIS_CMS_Cane_Divertion"],
        "key_metrics": {
            "transport_weight": "SUM(NetWeight)",
            "diesel_issued": "SUM(DieselQty)",
            "burnt_cane_weight": "SUM(CASE WHEN BurntCane = 1 THEN NetWeight ELSE 0 END)",
            "foreign_material_deduction": "SUM(Foreignwgtded)"
        },
        "metric_unit": "Tonnes, Litres",
        "date_column": "WeighmentDate",
        "keywords": [
            "transport", "logistics", "vehicle", "vehicles", "vehtype", "lorry", "tipper", "tractor",
            "tarrus", "dunlop", "cart", "animal", "diesel", "fuel", "diesel qty", "cutting rate",
            "transport rate", "tripbasis", "tripsheet", "burnt cane", "burnt", "foreign material",
            "foreign matter", "trash", "deduction", "binder weight", "tare weight", "gross weight",
            "plot distance", "lead distance", "haulage"
        ],
        "common_columns": [
            "vehtype", "veh_fueltype", "vehicleno", "TareWeight", "NetWeight", "InWeight", "OutWeight",
            "DieselQty", "CuttingRate", "TransportRate", "BurntCane", "FMatpercentage", "Foreignwgtded",
            "BinderWeight", "PlotDistance", "distance", "wgt_season", "WeighmentDate", "Location_cd"
        ],
        "rules": [
            "Vehicle types are in column vehtype (e.g. 'LORRY', 'TIPPER', 'TRACTOR', 'TARRUS 10 Wheel', 'DUNLOP CART', 'MINI TRACTOR').",
            "Vehicle fuel types are in column veh_fueltype ('DIESEL', 'ANIMAL').",
            "Burnt cane is tracked in column BurntCane (BIT: 1 = Burnt, 0 = Normal / Green Cane).",
            "Foreign matter deduction is in Foreignwgtded (Tonnes) and FMatpercentage (%).",
            "Diesel issue is in DieselQty (Litres) and CuttingRate, TransportRate in INR per tonne.",
            "Distance from field to factory is in PlotDistance / distance (km)."
        ],
        "sql_patterns": [
            {
                "description": "Cane transported by vehicle type for a season",
                "sql": "SELECT ISNULL(W.vehtype, 'Unknown') AS VehicleType, COUNT(*) AS TripsCount, SUM(W.NetWeight) AS TotalCaneTonnes, AVG(W.NetWeight) AS AvgLoadTonnes FROM dbo.mis_cms_weighment AS W WHERE W.wgt_season = 2025 GROUP BY W.vehtype ORDER BY TotalCaneTonnes DESC;"
            },
            {
                "description": "Burnt cane vs Green cane crushing summary",
                "sql": "SELECT CASE WHEN W.BurntCane = 1 THEN 'Burnt Cane' ELSE 'Green Cane' END AS CaneCondition, COUNT(*) AS WeighmentsCount, SUM(W.NetWeight) AS TotalTonnes FROM dbo.mis_cms_weighment AS W WHERE W.wgt_season = 2025 GROUP BY W.BurntCane;"
            }
        ]
    },
    "calendar_seasons_master": {
        "title": "Calendar, Seasons & Operational Master",
        "description": "Date to crushing season, planting season, financial year, and planting week master mappings.",
        "primary_table": "dbo.Trn_Date_Mst",
        "related_tables": ["dbo.mis_cms_weighment", "dbo.MIS_CMS_Registration"],
        "key_metric": "FinancialYear, CrushingSeason, PlantingSeason",
        "metric_unit": "Years, Weeks",
        "date_column": "Trn_Date",
        "keywords": [
            "crushing season", "planting season", "financial year", "planting week", "trn_date",
            "calendar master", "season master", "week number", "crop calendar"
        ],
        "common_columns": [
            "Trn_Date", "CrushingSeason", "PlantingSeason", "FinancialYear", "PlantingWeek", "Company_cd"
        ],
        "rules": [
            "In dbo.Trn_Date_Mst, Trn_Date maps calendar dates to CrushingSeason, PlantingSeason, FinancialYear, and PlantingWeek.",
            "FinancialYear format is 'YYYY' (e.g. '2024', '2025').",
            "Join dbo.Trn_Date_Mst AS T ON CAST(W.WeighmentDate AS DATE) = CAST(T.Trn_Date AS DATE) or R.RegisteredDate."
        ],
        "sql_patterns": [
            {
                "description": "Crushing season and financial year mapping for a date range",
                "sql": "SELECT TOP 10 T.Trn_Date, T.CrushingSeason, T.PlantingSeason, T.FinancialYear, T.PlantingWeek FROM dbo.Trn_Date_Mst AS T WHERE T.Trn_Date >= '2025-01-01' AND T.Trn_Date <= '2025-01-10' ORDER BY T.Trn_Date;"
            }
        ]
    }
}


# ==============================================================================
# GLOBAL BUSINESS RULES & FINANCIAL YEAR DEFINITIONS
# ==============================================================================

FINANCIAL_YEAR_RULES = """
FINANCIAL YEAR (FY) DEFINITIONS & CALCULATION LOGIC:
- Financial Year runs from April 1 to March 31 of the following year.
  * Example: FY 2023–24 = 01-Apr-2023 to 31-Mar-2024.
  * Example: FY 2024–25 = 01-Apr-2024 to 31-Mar-2025.
- For Planting & Ratoon Extent Calculations (Table: MIS_AI.dbo.MIS_CMS_Registration):
  * Always use MIS_AI.dbo.MIS_CMS_Registration for planting and ratoon extent calculations.
  * Always use DateOfPlantRatoon to determine the relevant Financial Year.
  * Derivation Logic:
    - If MONTH(DateOfPlantRatoon) >= 4 (April–December), assign the current calendar year as the starting year: YEAR(DateOfPlantRatoon).
    - If MONTH(DateOfPlantRatoon) <= 3 (January–March), assign the previous calendar year as the starting year: YEAR(DateOfPlantRatoon) - 1.
  * Year label format: 'YYYY-YY' (e.g., CONCAT(FY_StartYear, '-', RIGHT(CAST(FY_StartYear + 1 AS VARCHAR(4)), 2))).
  * Always calculate total extent using SUM(Extent).
  * Group the records by the derived Financial Year.
  * Exclude records with NULL DateOfPlantRatoon from year-wise calculations (WHERE DateOfPlantRatoon IS NOT NULL).
  * For filtering a specific Financial Year (e.g., FY 2024–25):
    DateOfPlantRatoon >= '2024-04-01' AND DateOfPlantRatoon < '2025-04-01'
- For Weighbridge Crushing / Cane Supply Calculations (Table: dbo.mis_cms_weighment):
  * Date column: WeighmentDate.
  * FY 2024-25 = WeighmentDate >= '2024-04-01' AND WeighmentDate < '2025-04-01'
- For SQL Server datetime filtering, prefer half-open interval:
  date_col >= 'YYYY-04-01' AND date_col < 'YYYY-04-01'.
"""

SEASONAL_YEAR_RULES = """
SEASONAL YEAR (SY) DEFINITIONS & CALCULATION LOGIC:
- Seasonal Year runs from October 1 to September 30 of the following year.
  * Example: SY 2023–24 = 01-Oct-2023 to 30-Sep-2024.
  * Example: SY 2024–25 = 01-Oct-2024 to 30-Sep-2025.
- For Planting & Ratoon Extent Calculations (Table: MIS_AI.dbo.MIS_CMS_Registration):
  * Always use MIS_AI.dbo.MIS_CMS_Registration for planting and ratoon extent calculations.
  * Always use DateOfPlantRatoon to determine the relevant Seasonal Year.
  * Derivation Logic:
    - If MONTH(DateOfPlantRatoon) >= 10 (October–December), assign the current calendar year as the starting year: YEAR(DateOfPlantRatoon).
    - If MONTH(DateOfPlantRatoon) <= 9 (January–September), assign the previous calendar year as the starting year: YEAR(DateOfPlantRatoon) - 1.
  * Year label format: 'YYYY-YY' (e.g., CONCAT(SY_StartYear, '-', RIGHT(CAST(SY_StartYear + 1 AS VARCHAR(4)), 2))).
  * Always calculate total extent using SUM(Extent).
  * Group the records by the derived Seasonal Year.
  * Exclude records with NULL DateOfPlantRatoon from year-wise calculations (WHERE DateOfPlantRatoon IS NOT NULL).
  * For filtering a specific Seasonal Year (e.g., SY 2023–24):
    DateOfPlantRatoon >= '2023-10-01' AND DateOfPlantRatoon < '2024-10-01'
  * For filtering onwards (e.g., 2020–21 onwards):
    DateOfPlantRatoon >= '2020-10-01'
- CRITICAL DISTINCTION:
  * Do NOT confuse Financial Year (April–March) with Seasonal Year (October–September)!
  * Do NOT use the integer 'season' column when the user requests Seasonal Year (SY) date-range calculations.
"""

FACTORY_UNITS_AND_BRANCHES = """
SAKTHI SUGARS FACTORY UNITS & BRANCH CODES (Location_cd / Location):
- 'SNR' = Sakthinagar Branch / Unit 1 (Sakthinagar, Appakudal, Erode)
- 'SGA' = Sivaganga Branch / Unit 2 (Padamathur, Sivaganga)
- 'MOD' = Modakurichi Branch / Unit 4 (Modakurichi, Erode)
- Note: In Sakthi Sugars enterprise data, 'SNR', 'SGA', and 'MOD' refer strictly to these 3 factory manufacturing units / branches, NOT agricultural acronyms or dashboards.
- CRITICAL '3 UNITS' DISAMBIGUATION:
  * When user asks for '3 units', 'all 3 units', 'across 3 units', 'the 3 units', or '- 3 units':
    It means ALL THREE factory units ('SNR', 'SGA', 'MOD')! Include Location_cd in SELECT/GROUP BY or filter Location_cd IN ('SNR', 'SGA', 'MOD').
    DO NOT filter to Location_cd = 'MOD'!
  * ONLY filter by Location_cd = 'MOD' when the user explicitly requests 'Unit 4', 'Unit 3', 'Unit-4', or 'Modakurichi' as a single specific factory branch.
"""

SQL_SERVER_SYNTAX_RULES = """
- SQL Server (T-SQL) Dialect & Security Rules:
  - All queries must be strictly READ-ONLY SELECT statements (or WITH ... SELECT CTEs).
  - Use SELECT TOP N ... immediately after SELECT instead of LIMIT N.
  - When selecting DATENAME(month, col), either include DATENAME(month, col) in the GROUP BY clause (e.g., GROUP BY MONTH(col), DATENAME(month, col)), or use DATENAME(month, MIN(col)). Every non-aggregated column in the SELECT list MUST be in the GROUP BY clause.
  - ALWAYS declare table aliases explicitly (e.g. FROM dbo.mis_cms_weighment AS W LEFT JOIN dbo.MIS_CMS_Registration AS R ON W.PlotM_UID = R.PlotM_UID).
  - NEVER reference an unaliased table name or identifier (e.g. NEVER write 'Registration.PlotM_UID' unless 'Registration' was explicitly declared as an alias in the FROM/JOIN clause).
  - Use ISNULL(col, 0) or COALESCE(col, 0) for safe null handling.
  - To prevent division by zero in Yield calculation: SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0).
"""


MECHANIZED_HARVESTING_DEFINITIONS = """
MECHANIZED HARVESTING VERIFIED BUSINESS DEFINITIONS & DATA RULES:
1. harvest_flags:
   - In SQL Server MIS_AI, field eligibility for mechanized harvesting is tracked in dbo.MIS_CMS_Plotwise_Supply under column 'Harvester_flag' (VARCHAR(1)).
   - Valid values: 'H' (Harvester / Mechanized harvesting eligible or facilitated) and 'M' (Manual harvesting).
   - Verified eligible value: 'H'. NEVER assume '1', 'Y', or 'TRUE'.
2. har_size:
   - Located exclusively in dbo.mis_cms_weighment (VARCHAR(7)).
   - Valid values: 'Machine' and 'Manual'.
   - Represents the actual weighment delivery harvest method of cane received at the factory weighbridge, NOT field area or machine dimension.
   - Do NOT add har_size to field eligibility queries unless actual weighment deliveries are queried.
3. Plant Spacing (PlantSpacing):
   - Represents row-to-row spacing between sugarcane planting lines.
   - Column name: PlantSpacing in dbo.MIS_CMS_Plotwise_Supply and dbo.MIS_CMS_Registration (plantspacing in dbo.mis_cms_weighment).
   - Stored as VARCHAR(50) in FEET ('2 FEET', '2.5 FEET', '3 FEET', '4 FEET', '4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET', and 'PIT').
   - For spacing >= 4.5 ft: P.PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET') or TRY_CAST(RTRIM(REPLACE(P.PlantSpacing, ' FEET', '')) AS DECIMAL(5,2)) >= 4.5.
   - For spacing < 4.5 ft: P.PlantSpacing IN ('2 FEET', '2.5 FEET', '3 FEET', '4 FEET') or TRY_CAST(RTRIM(REPLACE(P.PlantSpacing, ' FEET', '')) AS DECIMAL(5,2)) < 4.5.
   - For missing/invalid spacing: P.PlantSpacing IS NULL OR P.PlantSpacing = 'PIT' OR TRY_CAST(RTRIM(REPLACE(P.PlantSpacing, ' FEET', '')) AS DECIMAL(5,2)) IS NULL.
4. Harvest Type:
   - In dbo.MIS_CMS_Plotwise_Supply and dbo.MIS_CMS_Registration, column SpecialType records 'Mechanical-Harvest' vs 'Manual-Harvest'.
   - In dbo.MIS_CMS_Plotwise_Supply, column Harvester_flag records 'H' (Machine) vs 'M' (Manual).
   - In dbo.mis_cms_weighment, column har_size records 'Machine' vs 'Manual'.
   - Distinguish mechanized-harvesting eligibility (Harvester_flag = 'H') from confirmed actual harvest method (SpecialType or har_size).
5. Unique Field Identifier:
   - In dbo.MIS_CMS_Plotwise_Supply, always use COUNT(DISTINCT P.PlotNo) AS Mechanized_Harvesting_Field_Count to prevent double counting.
"""



HISTORICAL_SUGAR_RECOVERY_RATE_KB = """
HISTORICAL SUGAR RECOVERY RATE — 2021 TO 2025 (OFFICIAL KNOWLEDGE BASE):
- Source: Sakthi Sugars Annual Report, RECOVERY (%) column (Sugar_Data.xlsx).
- Scope: Strict Scope — ONLY the RECOVERY (%) column. All other annual-report columns (crushed, produced, turnover, profit, depreciation, dividend, gross block) are strictly excluded and must not be used or calculated from.
- Business Definition: Sugar Recovery Rate (%) is the reported percentage of sugar recovered from sugarcane processed, according to Sakthi Sugars' applicable reporting methodology.
- Officially Reported Values (Preserve exact two decimal places):
  * 2021: 8.96%
  * 2022: 9.34%
  * 2023: 9.41% (Highest recorded recovery rate)
  * 2024: 8.96%
  * 2025: 8.18% (Lowest recorded recovery rate)
- Additional Verified Year (if user asks about other years):
  * 2026: 7.91% (Source: Sakthi Sugars Annual Report, RECOVERY (%) column)

Key Business Benchmarks & Analytics:
- Highest Recovery Rate: 2023 — 9.41%
- Lowest Recovery Rate: 2025 — 8.18%
- 2023 to 2025 Difference:
  * Percentage-point difference: 8.18% - 9.41% = -1.23 percentage points (decline of 1.23 pp)
  * Percentage change: ((8.18 - 9.41) / 9.41) * 100 = -13.07% decline
- 2024 to 2025 Difference:
  * Percentage-point difference: 8.18% - 8.96% = -0.78 percentage points (decline of 0.78 pp)
  * Percentage change: ((8.18 - 8.96) / 8.96) * 100 = -8.71% decline
- Annual Trend (2021 to 2025):
  * 2021: 8.96%
  * 2022: 9.34% (increased by +0.38 pp / +4.24%)
  * 2023: 9.41% (peak year, increased by +0.07 pp / +0.75%)
  * 2024: 8.96% (declined by -0.45 pp / -4.78%)
  * 2025: 8.18% (declined by -0.78 pp / -8.71%)
- Metric Distinction: Do NOT confuse sugar recovery rate with sugar production or sugarcane crushing quantity. Recovery rate is a percentage metric (%), whereas production and crushing are physical volumes in tonnes.
- Storage & Retrieval: This data is stored directly in the Knowledge Base from the official published Annual Report and is NOT stored in SQL Server operational tables.
"""

HISTORICAL_SUGAR_RECOVERY_RATE_DATA = [
    {"Year": 2021, "RecoveryRate": 8.96},
    {"Year": 2022, "RecoveryRate": 9.34},
    {"Year": 2023, "RecoveryRate": 9.41},
    {"Year": 2024, "RecoveryRate": 8.96},
    {"Year": 2025, "RecoveryRate": 8.18},
]


def is_recovery_rate_question(question: str) -> bool:
    """Check if the user question is asking about historical sugar recovery rate."""
    q_l = question.lower()
    recovery_terms = [
        "recovery rate", "recovery %", "recovery percentage",
        "sugar recovery", "recovery trend", "highest recovery",
        "lowest recovery", "recovery", "recoveries"
    ]
    return any(t in q_l for t in recovery_terms)


def get_recovery_rate_data() -> list[dict[str, Any]]:
    """Return historical sugar recovery rate dataset (2021 to 2025)."""
    return [dict(item) for item in HISTORICAL_SUGAR_RECOVERY_RATE_DATA]


# ==============================================================================
# AUTHORITATIVE WEIGHMENT & CANE SUPPLY RULES
# ==============================================================================

WEIGHMENT_CANE_SUPPLY_DEFINITIONS = """
AUTHORITATIVE RULES FOR CANE SUPPLY & WEIGHMENT (dbo.mis_cms_weighment):
1. MANDATORY SOURCE FOR CANE SUPPLY:
   - For ANY question regarding "total cane supplied", "cane supplied", "cane supply", "latest completed financial season", "latest financial season", "latest season supply", "financial season supply", or factory cane receipts:
     ALWAYS query `dbo.mis_cms_weighment` using `SUM(W.NetWeight)` in Tonnes.
   - NEVER query `dbo.MIS_CMS_Plotwise_Supply` for general or season cane supply figures. `dbo.MIS_CMS_Plotwise_Supply` only tracks plot-level agricultural surveys and does NOT include broker or other mills supplies.
2. SUPPLY CHANNELS (W.plottype):
   - In `dbo.mis_cms_weighment`, supply channels are tracked in column `plottype` (or `W.plottype`).
   - The verified valid values in `dbo.mis_cms_weighment.plottype` are:
     * 'REGISTERED': Factory-registered member farmers
     * 'Broker': Cane supplied through licensed brokers/aggregators
     * 'Oth.Mill': Cane supplied from or diverted to Other Mills
     * 'UnRegistered': Unregistered independent farmers
   - Use `ISNULL(W.plottype, 'UnRegistered') AS SupplyChannel` and `SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes GROUP BY W.plottype`.
3. SEASONS & FINANCIAL SEASONS (wgt_season vs WeighmentDate):
   - In `dbo.mis_cms_weighment`, the season column is `wgt_season` (DECIMAL, values 2023, 2024, 2025). DO NOT write `W.season`!
   - For "latest completed financial season" or "latest season":
     Use `W.wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment)` or CTE:
     WITH LatestSeason AS (
         SELECT MAX(wgt_season) AS season
         FROM dbo.mis_cms_weighment
     )
     SELECT W.wgt_season AS Season, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes
     FROM dbo.mis_cms_weighment AS W
     CROSS JOIN LatestSeason AS LS
     WHERE W.wgt_season = LS.season
     GROUP BY W.wgt_season;
   - For financial year queries by date: Sugar financial years run April 1 to March 31.
     FY 2024-25: `W.WeighmentDate >= '2024-04-01' AND W.WeighmentDate < '2025-04-01'`
     FY 2025-26: `W.WeighmentDate >= '2025-04-01' AND W.WeighmentDate < '2026-04-01'`
4. PLOTWISE SUPPLY TABLE STRICT RESTRICTION:
   - `dbo.MIS_CMS_Plotwise_Supply` is strictly reserved for plot-level yield per acre calculations (SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0)) and farmer plot disposal breakdowns. It must NEVER be used for total cane supplied or channel breakdowns.
"""


def is_cane_supply_question(question: str) -> bool:
    """Check if the user question is asking about cane supply, supply channels, or season supply."""
    q_l = question.lower()
    # If the user is asking about agricultural yield or pure farmer/area registration, do not route to cane supply weighment table
    if any(k in q_l for k in ["yield", "registered farmer", "registered farmers", "farmers registered", "farmer registration", "registered area", "registered extent", "acres of sugar", "planted area"]):
        return False
    supply_terms = [
        "cane supplied", "total cane supplied", "toal cane supplied", "cane supply", "total supply",
        "latest completed financial season", "latest financial season",
        "completed season", "financial season", "registered and unregistered",
        "registered supply", "registered cane", "unregistered supply", "unregistered cane",
        "broker", "broker cane", "broker supply", "other mills",
        "othermills", "oth.mill", "oth mill", "supply channel", "supply channels", "plottype", "weighmet", "weighment"
    ]
    # Ensure it's not exclusively about setts seed distribution unless channels or weighment are mentioned
    if "sett" in q_l and not any(t in q_l for t in ["broker", "other mill", "othermills", "supply channel", "plottype", "weighment", "weighmet"]):
        return False
    return any(t in q_l for t in supply_terms)


# ==============================================================================
# KNOWLEDGE BASE RETRIEVAL SERVICE
# ==============================================================================

def get_business_context_for_question(question: str) -> str:
    """
    Retrieve matching table-specific business definitions, confirmed mappings, rules,
    and relevant SQL patterns using the modular table registry and knowledge retriever.
    Prevents prompt bloat and eliminates incorrect fallback behavior.
    """
    try:
        from knowledge_base.knowledge_retriever import knowledge_retriever
        retrieval = knowledge_retriever.retrieve_for_question(question)
        if retrieval.get("matched", False):
            return retrieval.get("prompt_context", "")
    except Exception as exc:
        pass

    # Safe fallback if retrieval fails - no longer falls back to cane crushing!
    return "No authoritative database table could be confidently determined for this question."
