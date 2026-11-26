"""
Verified Shared Business Rules for Sakthi Sugars AI Assistant.
Decoupled from individual table knowledge bases.
"""

from typing import Any

FACTORY_UNITS_RULES = """FACTORY UNIT SCOPE, FILTERING, AND AGGREGATION:
- 'SNR' = Sakthinagar Branch / Unit 1 (Sakthinagar, Appakudal, Erode)
- 'SGA' = Sivaganga Branch / Unit 2 (Padamathur, Sivaganga)
- 'MOD' = Modakurichi Branch / Unit 4 (Modakurichi, Erode)
- UNIT SCOPE PRIORITY:
  1. An explicitly named unit (for example SNR) or explicit subset (for example SNR and SGA) takes precedence; include only that requested scope.
  2. An explicit all-unit request ('all units', 'all factories', 'overall', 'across all units', 'combined units', 'company-wide', or 'entire company') includes every applicable factory: SNR, SGA, and MOD. Never choose one unit based on row order, frequency, or the first schema result.
  3. If no unit scope is stated, preserve the existing business default. Existing enterprise-wide queries must not be restricted to SNR; do not broaden other unspecified queries to all units unless their existing rules require it.
- ALL-UNIT FILTER: For every all-unit query, explicitly include all three codes in the WHERE scope using the selected table's verified unit column: IN ('SNR', 'SGA', 'MOD'). Examples: W.Location_cd for weighment, R.location_cd for registration, P.Location_cd for plotwise supply, R.Location_cd for rainfall, T.Location_CD for targets, and F.location_cd for farmer-count data. Do not rely on GROUP BY alone to establish the requested scope. Never replace the all-unit filter with equality to a single unit. Check the selected table schema; do not assume column names across tables or invent a unit filter when no verified unit field exists.
- SEASON AND UNIT ARE INDEPENDENT FILTERS: Apply the requested season/date condition and unit condition together; a season filter must never narrow the unit scope. For an operational season (for example, '2025 season'), use the selected table's verified season column: W.wgt_season (weighment), R.season (registration), P.season (plotwise supply), R.season (rainfall), or T.season (targets). For a specific calendar/date period, filter the table's verified date column. Only when the user explicitly requests a Financial Year or Seasonal Year (SY) date range should the existing FY/SY date rules below determine the date boundaries; do not substitute a date range for an operational season field or vice versa.
- OUTPUT GRAIN AND AGGREGATION:
  * For '3 units', 'all 3 units', 'across 3 units', 'the 3 units', 'unit-wise', 'by unit', 'each unit', or a comparison, return separate results for each requested unit and group by the verified unit column. A plain all-units/all-factories request defaults to this unit-wise breakdown.
  * For 'overall', 'combined', 'total across all units', 'total for the entire company', or an explicit company-wide total, return one combined result across all applicable units. Keep the all-unit filter, but do not select or group by unit for this single total unless unit-wise details are also requested.
  * Do not mix grouped unit rows and a combined total unless both are explicitly requested; label any separately requested total clearly and do not double-count it.
  * If a unit has no matching rows in a unit-wise result, do not silently omit it. Use the three requested unit codes as the result set and a LEFT JOIN to the filtered/aggregated data where needed, indicating that unit has no data rather than presenting it as a measured zero.
- NEVER default to a single unit when the request covers all units. In particular, do not turn an all-unit request into Location_cd = 'SNR', 'SGA', or 'MOD'."""

FINANCIAL_YEAR_RULES = """FINANCIAL YEAR (FY) DEFINITIONS & CALCULATION LOGIC:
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
  date_col >= 'YYYY-04-01' AND date_col < 'YYYY-04-01'."""

SEASONAL_YEAR_RULES = """SEASONAL YEAR (SY) DEFINITIONS & CALCULATION LOGIC:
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
  * Do NOT use the integer 'season' column when the user requests Seasonal Year (SY) date-range calculations."""

ADMINISTRATIVE_HIERARCHY_RULES = """ADMINISTRATIVE HIERARCHY RULES:
- Unit, Division, Section, and Village are distinct hierarchical administrative levels, NEVER interchangeable:
  * Factory Unit: 'SNR', 'SGA', 'MOD' (column: Location_cd / location_cd).
  * Division: Geographic farming command division (e.g., 'BHAVANI', 'ANTHIYUR', 'ERODE'). Column: division / Division_Name / divname.
  * Section: Subdivision within a division. Column: section / Section_Name / secname. Code: sectcd / SecCode / seccode.
  * Village: Local revenue village. Column: village / Village_Name / vil_cd.
- Apply a dimension filter ONLY when the question explicitly requires it. If asked for registered farmers in Unit 1, filter ONLY on unit (R.location_cd = 'SNR'). Do NOT add division, section, or village joins/filters!"""

BALANCE_VS_CLOSING_AREA_RULES = """CRITICAL DISTINCTION: BALANCE AREA VS CLOSING AREA:
- Balance Area (Standing Crop in field):
  * Definition: Standing crop area remaining in the field to be harvested.
  * Primary Table: dbo.MIS_CMS_Registration.
  * Formula: SUM(CASE WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN R.Extent ELSE 0 END).
  * Also tracked at executive reporting level in dbo.MIS_CMS_MD_Registration_Review (column Bal_extent).
- Closing Area (Net Active Farmer Base Extent):
  * Definition: Net active registered farmer base acreage remaining at the close of reporting.
  * Primary Table: dbo.MIS_CMS_FARMER_COUNT_DATA1 (column closing_extent on latest rep_date).
  * Formula: SUM(F.closing_extent) WHERE rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1).
  * It is NOT standing crop balance area."""

MECHANIZED_HARVESTING_GLOBAL_RULES = """MECHANIZED HARVESTING VERIFIED DEFINITIONS:
- Field Eligibility: Recorded in dbo.MIS_CMS_Plotwise_Supply under column Harvester_flag ('H' = Harvester eligible, 'M' = Manual). Verified eligible value is 'H'. NEVER assume '1', 'Y', or 'TRUE'.
- Spacing Threshold: Row spacing >= 4.5 ft is required for harvester machines.
  Filter: PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET') or TRY_CAST(RTRIM(REPLACE(PlantSpacing, ' FEET', '')) AS DECIMAL(5,2)) >= 4.5.
- Delivery Harvest Method at Weighbridge: In dbo.mis_cms_weighment under column har_size ('Machine' vs 'Manual'). Do NOT confuse field eligibility with actual weighbridge delivery method."""

RYOT_HOLDING_SIZE_RULES = """BUSINESS LOGIC: RYOTS & DRIP IRRIGATION CLASSIFICATION (SIMPLE DIRECT QUERY)
Table: dbo.MIS_CMS_Registration
Relevant Columns:
- RyotM_UID: Unique Ryot ID
- Extent: Registered land extent in acres
- Dripflag: Drip irrigation indicator (1 = Yes, 0 = No, NULL = No)
- season: Seasonal year (values: 2022 to 2026, latest is 2026)

Business Query Patterns:
1. Large Ryots With Drip:
   Filter WHERE Dripflag = 1 AND season = '2026' GROUP BY RyotM_UID HAVING SUM(Extent) > 5.
   For Count / Numbers:
   SELECT COUNT(*) AS LargeRyotsWithDrip
   FROM (
       SELECT RyotM_UID, SUM(Extent) AS TotalExtent
       FROM dbo.MIS_CMS_Registration
       WHERE Dripflag = 1
         AND season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)
       GROUP BY RyotM_UID
       HAVING SUM(Extent) > 5
   ) AS LargeRyots;
   (Returns exactly 567 Ryots for season 2026).

   For Listing:
   SELECT RyotM_UID, SUM(Extent) AS TotalExtent
   FROM dbo.MIS_CMS_Registration
   WHERE Dripflag = 1
     AND season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)
   GROUP BY RyotM_UID
   HAVING SUM(Extent) > 5
   ORDER BY TotalExtent DESC;

2. Large Ryots Without Drip:
   Filter WHERE (Dripflag = 0 OR Dripflag IS NULL) AND season = ... GROUP BY RyotM_UID HAVING SUM(Extent) > 5.
   SELECT COUNT(*) AS LargeRyotsWithoutDrip
   FROM (
       SELECT RyotM_UID, SUM(Extent) AS TotalExtent
       FROM dbo.MIS_CMS_Registration
       WHERE (Dripflag = 0 OR Dripflag IS NULL)
         AND season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)
       GROUP BY RyotM_UID
       HAVING SUM(Extent) > 5
   ) AS LargeRyots;

3. Small Ryots Without Drip:
   Filter WHERE (Dripflag = 0 OR Dripflag IS NULL) AND season = ... GROUP BY RyotM_UID HAVING SUM(Extent) < 2.5.
   SELECT COUNT(*) AS SmallRyotsWithoutDrip
   FROM (
       SELECT RyotM_UID, SUM(Extent) AS TotalExtent
       FROM dbo.MIS_CMS_Registration
       WHERE (Dripflag = 0 OR Dripflag IS NULL)
         AND season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)
       GROUP BY RyotM_UID
       HAVING SUM(Extent) < 2.5
   ) AS SmallRyots;"""

CANE_SUPPLY_EXTENT_YIELD_RULES = """CANE SUPPLIED, EXTENT, AND YIELD CALCULATION RULES:
- Primary Table: dbo.MIS_CMS_Plotwise_Supply (alias: P)
- When a question asks for Cane Supplied, Extent, and Yield (or plotwise supply and yield):
  * ALWAYS query dbo.MIS_CMS_Plotwise_Supply!
  * Cane Supplied (Tonnes) = ROUND(SUM(P.Crushed_Qty), 2)
  * Extent (Acres) = ROUND(SUM(P.Extent), 2)
  * Average Yield (Tonnes/Acre) = ROUND(SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0), 2)
  * For '3 units', ALWAYS include P.Location_cd in both SELECT and GROUP BY:
    CASE P.Location_cd
        WHEN 'SNR' THEN 'Unit 1 (Sakthinagar)'
        WHEN 'SGA' THEN 'Unit 2 (Sivaganga)'
        WHEN 'MOD' THEN 'Unit 4 (Modakurichi)'
        ELSE P.Location_cd
    END AS Unit
  * Financial Year (April-March): Group by DateOfPlantRatoon (planting/ratoon initiation date):
    CASE 
        WHEN MONTH(P.DateOfPlantRatoon) >= 4 THEN CONCAT(YEAR(P.DateOfPlantRatoon), '-', RIGHT(CAST(YEAR(P.DateOfPlantRatoon) + 1 AS VARCHAR(4)), 2))
        ELSE CONCAT(YEAR(P.DateOfPlantRatoon) - 1, '-', RIGHT(CAST(YEAR(P.DateOfPlantRatoon) AS VARCHAR(4)), 2))
    END AS FinancialYear
    WHERE P.DateOfPlantRatoon IS NOT NULL
  * CRITICAL: NEVER use dbo.mis_cms_weighment for Extent because the extent column in weighment is duplicated on every trip/truck slip, causing massive duplication.
  * CRITICAL: NEVER use UNION ALL between dbo.mis_cms_weighment and dbo.MIS_CMS_Registration for Yield calculations."""

SQL_SERVER_SYNTAX_RULES = """SQL SERVER (T-SQL) SIMPLICITY & SAFETY RULES:
- All queries must be strictly READ-ONLY SELECT statements (or WITH ... SELECT CTEs).
- Prefer ONE source table when it contains all required information.
- Use explicit table aliases (e.g. FROM dbo.mis_cms_weighment AS W) and prefix EVERY column reference with its declared alias.
- NEVER use aggregate functions (e.g. SUM, AVG) inside a GROUP BY clause (SQL Server Error 144). Calculate aggregates in a CTE first if grouping by aggregate tiers/slabs.
- Handle NULLs safely with ISNULL(col, 0) and prevent divide-by-zero using NULLIF(denominator, 0).
- Round calculated metrics (yield, averages, percentages) using ROUND(..., 2).
- Do NOT automatically add default season or date filters unless the user explicitly asks for 'current season', 'latest season', or a specific period."""

CANE_AGE_CALCULATION_RULES = """CANE AGE VS CROP TYPE (PLANT / RATOON) - CRITICAL RULES:
1. AGE IS NOT CROP TYPE:
   - NEVER use or alias PlantRatoon ('P', 'R-1', 'R-2', 'Plant', 'Ratoon') as 'Age'!
   - PlantRatoon represents CROP TYPE / CROP CYCLE (Plant crop vs Ratoon stage), NOT the age of the crop.
   - When the user asks for 'age', 'cane age', 'crop age', 'how many days old', 'standing crop age', or 'age slabs/buckets', they want the actual time elapsed in DAYS (or months) from the planting/ratoon date!
2. AGE IN DAYS FORMULAS (Always calculated from DateOfPlantRatoon):
   - Standing / Unharvested Crop (dbo.MIS_CMS_Registration R):
     * Age in Days: DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE))
     * Average Age in Days: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0), 0) AS AvgAgeInDays
     * Age in Months: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0 / 30.0), 1) AS AvgAgeInMonths
   - Harvested / Supplied Plots (dbo.MIS_CMS_Plotwise_Supply P):
     * Age at Harvest in Days: DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE)))
     * Average Age in Days: ROUND(AVG(DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))) * 1.0), 0) AS AvgAgeInDays
   - Weighbridge Deliveries (dbo.mis_cms_weighment W JOIN dbo.MIS_CMS_Registration R ON W.PlotM_UID = R.PlotM_UID):
     * Cane Age in Days: DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate)
     * Average Cane Age in Days: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0), 0) AS AvgCaneAgeInDays
3. AGE SLABS / BRACKETS (e.g. Variety - Age - Yield Slab or Age Distribution):
   - Group by actual age in days (using CASE on DATEDIFF(day, DateOfPlantRatoon, ...)):
     * '< 300 Days' (or 'Below 300 Days (<10 Mo)')
     * '300 - 360 Days' (or '300 - 360 Days (10-12 Mo)')
     * '> 360 Days' (or 'Above 360 Days (>12 Mo)')
   - Or include ROUND(AVG(DATEDIFF(day, DateOfPlantRatoon, ...)), 0) AS AvgAgeInDays.
   - NEVER put PlantRatoon as Age or AgeSlab!"""


def get_relevant_business_rules(question: str) -> list[str]:
    """
    Select ONLY the business rules relevant to the specific user question.
    Avoids injecting irrelevant global glossaries into the prompt.
    """
    q_lower = question.lower()
    selected_rules: list[str] = []

    # Factory unit rules
    if any(k in q_lower for k in [
        "unit", "units", "snr", "sga", "mod", "sakthinagar", "sivaganga",
        "modakurichi", "factory", "factories", "branch", "overall",
        "company-wide", "company wide", "entire company", "whole company",
        "combined units", "across all",
    ]):
        selected_rules.append(FACTORY_UNITS_RULES)

    # Financial year rules
    if any(k in q_lower for k in ["financial year", "financial season", "fy", "completed financial", "fy-", "fy ", "financial"]):
        selected_rules.append(FINANCIAL_YEAR_RULES)

    # Seasonal year rules
    if any(k in q_lower for k in ["seasonal year", "seasonal season", "sy", "seasonal", "sy-", "sy ", "season-wise extent", "season wise extent", "seasonal year-wise"]):
        selected_rules.append(SEASONAL_YEAR_RULES)

    # If question compares years or asks for year-wise planting/ratoon extent without specifying FY vs SY, include both
    if any(k in q_lower for k in ["year-wise", "year wise", "yearwise", "compare"]) and any(k in q_lower for k in ["extent", "planting", "ratoon", "year"]):
        if FINANCIAL_YEAR_RULES not in selected_rules:
            selected_rules.append(FINANCIAL_YEAR_RULES)
        if SEASONAL_YEAR_RULES not in selected_rules:
            selected_rules.append(SEASONAL_YEAR_RULES)

    # Balance area vs closing area rules
    if any(k in q_lower for k in ["balance area", "standing crop", "bal_extent", "closing area", "closing extent", "standing cane"]):
        selected_rules.append(BALANCE_VS_CLOSING_AREA_RULES)

    # Mechanized harvesting rules
    if any(k in q_lower for k in ["mechanized", "mechanised", "harvester", "harvest_flag", "harvest flag", "spacing", "4.5"]):
        selected_rules.append(MECHANIZED_HARVESTING_GLOBAL_RULES)

    # Cane supplied, extent, and yield rules
    if any(k in q_lower for k in ["yield", "cane supplied", "plotwise"]) and any(k in q_lower for k in ["extent", "supplied", "crushed", "plot"]):
        selected_rules.append(CANE_SUPPLY_EXTENT_YIELD_RULES)

    # Ryot holding size and drip facility rules
    if any(k in q_lower for k in ["large", "small", "medium", "holding", "drip", "ryot", "farmer size", "landholding"]):
        selected_rules.append(RYOT_HOLDING_SIZE_RULES)

    # Administrative hierarchy rules (when administrative hierarchy dimensions are explicitly involved)
    if any(k in q_lower for k in ["division", "section", "village", "taluk", "hierarchy", "administrative"]):
        selected_rules.append(ADMINISTRATIVE_HIERARCHY_RULES)

    # Cane age rules
    if any(k in q_lower for k in ["age", "days old", "crop life", "duration", "how old", "how many days", "much days"]):
        selected_rules.append(CANE_AGE_CALCULATION_RULES)

    return selected_rules

