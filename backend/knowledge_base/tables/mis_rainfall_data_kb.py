"""
Table Knowledge Base: dbo.MIS_Rainfall_data
Authoritative rainfall, temperature, and weather data across factory command areas.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_Rainfall_data",
    "table_identifier": "mis_rainfall_data",
    "purpose": "Daily rainfall, temperature, and humidity records measured across Sakthi Sugars factory agricultural divisions and command areas.",
    "primary_key": ["UID"],
    "foreign_keys": [],
    "row_granularity": "One row per measurement location per observation date.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "UID": {"type": "INT", "nullable": False, "description": "Primary key unique weather observation ID."},
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code ('SNR', 'SGA', 'MOD')."},
        "season": {"type": "DECIMAL(38,0)", "nullable": True, "description": "Crop/rain season year (values: 2020 to 2026)."},
        "DocumentDate": {"type": "DATETIME", "nullable": True, "description": "Date of rainfall observation. Column is DocumentDate (NEVER write RainDate!)."},
        "Rainfallcms": {"type": "FLOAT", "nullable": True, "description": "Rainfall precipitation measured in CENTIMETERS (cms)."},
        "Rainfallunits": {"type": "FLOAT", "nullable": True, "description": "Rainfall observation units."},
        "Minimumtemp": {"type": "FLOAT", "nullable": True, "description": "Minimum recorded temperature in Celsius."},
        "Maximumtemp": {"type": "FLOAT", "nullable": True, "description": "Maximum recorded temperature in Celsius."},
        "Humidity": {"type": "FLOAT", "nullable": True, "description": "Relative humidity percentage."},
        "Location": {"type": "VARCHAR(100)", "nullable": True, "description": "Rainfall station location name."},
        "DivShortname": {"type": "VARCHAR(50)", "nullable": True, "description": "Farming division short name for weather station."},
    },

    "business_terms": [
        "rainfall", "rain", "rainfall in cms", "weather", "temperature", "humidity",
        "rainfall comparison", "rainfall by division", "weather impact on cane", "rainfall vs cane supply"
    ],

    "verified_metrics": {
        "total_rainfall_cms": "SUM(R.Rainfallcms) in centimeters",
        "average_min_temp": "AVG(R.Minimumtemp)",
        "average_max_temp": "AVG(R.Maximumtemp)",
        "average_humidity": "AVG(R.Humidity)",
    },

    "valid_filters": [
        "Location_cd ('SNR', 'SGA', 'MOD')",
        "season (2020 to 2026)",
        "DocumentDate (DATETIME date range)",
        "DivShortname", "Location"
    ],

    "aggregation_rules": [
        "TOTAL RAINFALL: SUM(R.Rainfallcms) in centimeters.",
        "DATE COLUMN: Always use DocumentDate (NOT RainDate).",
        "GROUP BY DIVISION: GROUP BY R.DivShortname or R.Location.",
        "GROUP BY SEASON / YEAR: GROUP BY R.season or GROUP BY YEAR(R.DocumentDate).",
    ],

    "common_mistakes": [
        "WRONG DATE COLUMN: Column is DocumentDate, NEVER write RainDate or Date.",
        "CARTESIAN PRODUCT WHEN JOINING WEIGHMENT: Never join raw MIS_Rainfall_data rows with raw mis_cms_weighment rows. Always pre-aggregate each table in a CTE by season or year/month first, then join on the time period.",
    ],

    "sql_examples": [
        {
            "description": "Total rainfall by division for 2024 season",
            "sql": "SELECT R.DivShortname AS Division, SUM(R.Rainfallcms) AS TotalRainfallCms FROM dbo.MIS_Rainfall_data AS R WHERE R.season = 2024 GROUP BY R.DivShortname ORDER BY TotalRainfallCms DESC;"
        },
        {
            "description": "Year-over-year rainfall trend across seasons",
            "sql": "SELECT R.season AS Season, SUM(R.Rainfallcms) AS TotalRainfallCms FROM dbo.MIS_Rainfall_data AS R GROUP BY R.season ORDER BY R.season DESC;"
        },
        {
            "description": "Compare rainfall and cane supply across seasons (Multi-table CTE pattern)",
            "sql": "WITH SeasonalRainfall AS (\n    SELECT season AS Season, SUM(Rainfallcms) AS TotalRainfall_Cms\n    FROM dbo.MIS_Rainfall_data\n    GROUP BY season\n),\nSeasonalCaneSupply AS (\n    SELECT wgt_season AS Season, SUM(NetWeight) AS TotalCaneSupplied_Tonnes\n    FROM dbo.mis_cms_weighment\n    GROUP BY wgt_season\n)\nSELECT \n    COALESCE(R.Season, W.Season) AS Season,\n    R.TotalRainfall_Cms,\n    W.TotalCaneSupplied_Tonnes\nFROM SeasonalRainfall AS R\nFULL OUTER JOIN SeasonalCaneSupply AS W ON R.Season = W.Season\nORDER BY Season;"
        }
    ],

    "duplicate_warnings": "Multiple rain gauge readings are recorded across stations on the same date. Group by station (DivShortname) or season when summing."
}

