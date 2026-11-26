"""
Table Knowledge Base: dbo.mis_cms_weighment
Authoritative factory weighbridge deliveries, cane crushing, and cane supply records.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "mis_cms_weighment",
    "table_identifier": "mis_cms_weighment",
    "purpose": "Authoritative weighbridge transaction log for sugarcane receipts, cane crushing, factory supply channels, transport logistics, and cane cutting/transport rates across Sakthi Sugars units.",
    "primary_key": ["wgt_uid"],
    "foreign_keys": [],
    "row_granularity": "One row per weighbridge delivery trip/vehicle weighment.",
    
    # Verified columns matching live SQL Server schema
    "columns": {
        "wgt_uid": {"type": "INT", "nullable": False, "description": "Primary key unique weighment transaction ID."},
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit: 'SNR' (Unit 1 - Sakthinagar), 'SGA' (Unit 2 - Sivaganga), 'MOD' (Unit 4 - Modakurichi)."},
        "wgt_season": {"type": "DECIMAL(38,0)", "nullable": True, "description": "Weighment/crushing season (values: 2023, 2024, 2025). Latest recorded season is 2025. DO NOT write W.season!"},
        "WeighmentDate": {"type": "DATETIME", "nullable": True, "description": "Date and time when cane was weighed at factory weighbridge."},
        "NetWeight": {"type": "FLOAT / DECIMAL", "nullable": True, "description": "Net sugarcane weight in Tonnes (Gross weight - Tare weight - deductions)."},
        "TareWeight": {"type": "FLOAT", "nullable": True, "description": "Empty vehicle tare weight in Tonnes."},
        "InWeight": {"type": "FLOAT", "nullable": True, "description": "Gross vehicle entry weight in Tonnes."},
        "OutWeight": {"type": "FLOAT", "nullable": True, "description": "Vehicle exit weight in Tonnes."},
        "plottype": {"type": "VARCHAR(50)", "nullable": True, "description": "Supply channel: 'REGISTERED' (member farmers), 'UnRegistered' (independent farmers), 'Broker' (broker/aggregator supply), 'Oth.Mill' (Other Mills supply)."},
        "ryotno": {"type": "VARCHAR(50)", "nullable": True, "description": "Ryot / Farmer code number. Note: broker supply rows have NULL ryotno."},
        "ryotname": {"type": "VARCHAR(150)", "nullable": True, "description": "Ryot / Farmer name."},
        "RyotM_UID": {"type": "INT", "nullable": True, "description": "Master surrogate key for ryot in farmer master."},
        "plotno": {"type": "VARCHAR(50)", "nullable": True, "description": "Plot agreement number."},
        "PlotM_UID": {"type": "INT", "nullable": True, "description": "Master surrogate key for plot in registration table."},
        "division": {"type": "VARCHAR(100)", "nullable": True, "description": "Farming command division name (e.g. 'BHAVANI', 'SAKTHINAGAR', 'ANTHIYUR', 'UR - DIVISION')."},
        "divcd": {"type": "VARCHAR(20)", "nullable": True, "description": "Division code."},
        "section": {"type": "VARCHAR(100)", "nullable": True, "description": "Section name."},
        "sectcd": {"type": "VARCHAR(20)", "nullable": True, "description": "Section code."},
        "village": {"type": "VARCHAR(100)", "nullable": True, "description": "Village name."},
        "vil_cd": {"type": "VARCHAR(20)", "nullable": True, "description": "Village code."},
        "taluk": {"type": "VARCHAR(100)", "nullable": True, "description": "Taluk name."},
        "variety": {"type": "VARCHAR(100)", "nullable": True, "description": "Sugarcane variety name (e.g. 'CO 86032', 'COC 13339')."},
        "PlantRatoon": {"type": "VARCHAR(20)", "nullable": True, "description": "Crop cycle: 'P' (Plant cane), 'R-1', 'R-2', 'R-3' (Ratoon stages)."},
        "pr_date": {"type": "DATETIME", "nullable": True, "description": "Planting or ratoon crop start date."},
        "podate": {"type": "DATETIME", "nullable": True, "description": "Plot-over completion date."},
        "vehtype": {"type": "VARCHAR(50)", "nullable": True, "description": "Vehicle type: 'LORRY', 'TIPPER', 'TRACTOR', 'TARRUS 10 Wheel', 'DUNLOP CART', 'MINI TRACTOR'."},
        "vehicleno": {"type": "VARCHAR(50)", "nullable": True, "description": "Vehicle registration license plate number."},
        "veh_fueltype": {"type": "VARCHAR(50)", "nullable": True, "description": "Vehicle fuel type ('DIESEL', 'ANIMAL')."},
        "har_size": {"type": "VARCHAR(50)", "nullable": True, "description": "Harvesting method at weighbridge: 'Machine' vs 'Manual'."},
        "plantspacing": {"type": "VARCHAR(50)", "nullable": True, "description": "Plant spacing description in feet (e.g. '4.5 FEET', '5 FEET', 'PIT')."},
        "extent": {"type": "FLOAT", "nullable": True, "description": "Field plot extent in acres associated with this load."},
        "distance": {"type": "FLOAT", "nullable": True, "description": "Distance from field plot to factory in kilometers."},
        "PlotDistance": {"type": "FLOAT", "nullable": True, "description": "Field plot distance in km."},
        "BurntCane": {"type": "BIT", "nullable": True, "description": "Burnt cane delivery flag: 1 = Burnt Cane, 0 = Fresh Green Cane."},
        "DieselQty": {"type": "FLOAT", "nullable": True, "description": "Diesel volume issued in litres."},
        "CuttingRate": {"type": "FLOAT", "nullable": True, "description": "Sugarcane cutting labor rate per tonne."},
        "TransportRate": {"type": "FLOAT", "nullable": True, "description": "Haulage transport freight rate per tonne."},
        "Foreignwgtded": {"type": "FLOAT", "nullable": True, "description": "Foreign material deduction weight in tonnes."},
        "FMatpercentage": {"type": "FLOAT", "nullable": True, "description": "Foreign material trash percentage deduction."},
    },

    "business_terms": [
        "cane crushing", "cane crushed", "total cane supplied", "cane supply", "cane delivered",
        "net weight", "tonnes", "factory receipts", "weighbridge", "weighment",
        "registered supply", "unregistered supply", "broker supply", "other mills supply",
        "plottype", "wgt_season", "burnt cane", "vehtype", "cutting rate", "transport rate",
        "cane age at crushing"
    ],

    "verified_metrics": {
        "total_cane_supplied": "SUM(W.NetWeight) in Tonnes",
        "total_cane_crushed": "SUM(W.NetWeight) in Tonnes",
        "trip_count": "COUNT(*) or COUNT(DISTINCT W.wgt_uid)",
        "unique_farmers_supplied": "COUNT(DISTINCT W.ryotno)",
        "burnt_cane_tonnes": "SUM(CASE WHEN W.BurntCane = 1 THEN W.NetWeight ELSE 0 END)",
        "total_diesel_issued": "SUM(W.DieselQty) in Litres",
        "cane_age_months": "DATEDIFF(day, R.RegisteredDate, W.WeighmentDate) / 30.0 (requires JOIN dbo.MIS_CMS_Registration R ON W.PlotM_UID = R.PlotM_UID)",
        "avg_cane_age_months": "ROUND(AVG(DATEDIFF(day, R.RegisteredDate, W.WeighmentDate) * 1.0 / 30.0), 1)",
    },

    "valid_filters": [
        "Location_cd ('SNR', 'SGA', 'MOD')",
        "wgt_season (2023, 2024, 2025)",
        "WeighmentDate (DATETIME date range)",
        "plottype ('REGISTERED', 'UnRegistered', 'Broker', 'Oth.Mill')",
        "division", "section", "village",
        "variety", "PlantRatoon", "har_size ('Machine', 'Manual')",
        "BurntCane (1 or 0)", "vehtype"
    ],

    "aggregation_rules": [
        "Total cane crushed/supplied is ALWAYS SUM(W.NetWeight) in Tonnes. NetWeight is already in Tonnes, do NOT divide by 1000.",
        "Group by division: GROUP BY W.division.",
        "Group by supply channel: GROUP BY W.plottype.",
        "Group by season: GROUP BY W.wgt_season.",
        "Group by month: GROUP BY YEAR(W.WeighmentDate), MONTH(W.WeighmentDate), DATENAME(month, W.WeighmentDate).",
        "CANE AGE CALCULATION: Cane age at crushing is calculated from Cane Planting/Ratoon Date (R.DateOfPlantRatoon) to Weighment Date (W.WeighmentDate) by joining dbo.mis_cms_weighment W with dbo.MIS_CMS_Registration R ON W.PlotM_UID = R.PlotM_UID. In days: DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate). Average age in days: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0), 0) AS AvgCaneAgeInDays. In months, divide days by 30: DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) / 30.0. Average age in months: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0 / 30.0), 1) AS AvgCaneAgeMonths. NEVER use DATEDIFF(month, W.pr_date, W.WeighmentDate). CRITICAL: NEVER confuse Age with Crop Type (PlantRatoon)! PlantRatoon is Crop Type ('P' vs 'R-1'). Cane Age is the duration in DAYS (or months).",
    ],

    "common_mistakes": [
        "WRONG SEASON COLUMN: Using W.season instead of W.wgt_season. Column is wgt_season!",
        "WRONG TABLE FOR SUPPLY: Querying MIS_CMS_Plotwise_Supply instead of mis_cms_weighment for cane supply. Plotwise only tracks surveyed plots and excludes broker/other mills cane.",
        "WRONG TABLE FOR REGISTERED FARMERS COUNT: Using weighment to count registered farmers instead of MIS_CMS_Registration. Weighment only contains farmers who actually delivered cane.",
        "UNNECESSARY JOINS: Joining Registration or Plotwise when asking for cane supply, crushing, or weighment totals.",
        "CONFUSING 'UR - DIVISION': 'UR - DIVISION' in weighment is Unregistered/Broker collection yards, not a single farm command division.",
        "CARTESIAN PRODUCT IN WEATHER COMPARISON: Joining mis_cms_weighment directly with MIS_Rainfall_data without pre-aggregating by season in a CTE.",
    ],

    "sql_examples": [
        {
            "description": "Total cane supplied for latest season",
            "sql": "SELECT W.wgt_season AS Season, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W WHERE W.wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment) GROUP BY W.wgt_season;"
        },
        {
            "description": "Show cane supply by division",
            "sql": "SELECT W.division, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W GROUP BY W.division ORDER BY TotalCaneSupplied_Tonnes DESC;"
        },
        {
            "description": "Compare cane supply across all three factory units",
            "sql": "SELECT W.Location_cd AS UnitCode, CASE WHEN W.Location_cd = 'SNR' THEN 'Sakthinagar (Unit 1)' WHEN W.Location_cd = 'SGA' THEN 'Sivaganga (Unit 2)' WHEN W.Location_cd = 'MOD' THEN 'Modakurichi (Unit 4)' ELSE W.Location_cd END AS UnitName, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W GROUP BY W.Location_cd ORDER BY TotalCaneSupplied_Tonnes DESC;"
        },
        {
            "description": "Cane supply by channel for latest season",
            "sql": "SELECT ISNULL(W.plottype, 'UnRegistered') AS SupplyChannel, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W WHERE W.wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment) GROUP BY W.plottype ORDER BY TotalCaneSupplied_Tonnes DESC;"
        },
        {
            "description": "Various ages of cane crushed by variety and crop type for latest season",
            "sql": "SELECT W.variety AS Variety, CASE WHEN UPPER(LTRIM(RTRIM(ISNULL(W.PlantRatoon, '')))) IN ('P', 'PLANT') THEN 'Plant' WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(W.PlantRatoon, ''))), '-', '')) IN ('R1', 'RATOON1') THEN 'Ratoon-1' WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(W.PlantRatoon, ''))), '-', '')) IN ('R2', 'RATOON2') THEN 'Ratoon-2' WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(W.PlantRatoon, ''))), '-', '')) IN ('R3', 'RATOON3') THEN 'Ratoon-3' ELSE 'Ratoon' END AS CropType, CASE WHEN DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) < 300 THEN '< 300 Days (<10 Mo)' WHEN DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) BETWEEN 300 AND 360 THEN '300 - 360 Days (10-12 Mo)' ELSE '> 360 Days (>12 Mo)' END AS AgeSlab, ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0), 0) AS AvgAgeInDays, ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0 / 30.0), 1) AS AvgAgeInMonths, ROUND(SUM(W.NetWeight), 2) AS TotalCaneCrushed_Tonnes FROM dbo.mis_cms_weighment AS W INNER JOIN dbo.MIS_CMS_Registration AS R ON W.PlotM_UID = R.PlotM_UID WHERE W.wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment) AND R.DateOfPlantRatoon IS NOT NULL GROUP BY W.variety, W.PlantRatoon, CASE WHEN DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) < 300 THEN '< 300 Days (<10 Mo)' WHEN DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) BETWEEN 300 AND 360 THEN '300 - 360 Days (10-12 Mo)' ELSE '> 360 Days (>12 Mo)' END ORDER BY TotalCaneCrushed_Tonnes DESC;"
        }
    ],

    "duplicate_warnings": "mis_cms_weighment has trip-level granularity. A single plot or farmer can have dozens of weighment trips. Do NOT use COUNT(*) to count farmers or plots. Use COUNT(DISTINCT W.ryotno) or COUNT(DISTINCT W.plotno)."
}

