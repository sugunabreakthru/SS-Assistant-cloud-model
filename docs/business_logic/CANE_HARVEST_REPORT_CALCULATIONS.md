# Cane Harvest Report — Calculation Guide (`All Units`, Divisions & All Tables)

This document explains how every figure in **Cane Harvest Report** (**Harvest OverView** and **Registration OverView**) is calculated dynamically from SQL Server `MIS_AI` across **all three factory units (`ALL`, `SNR — Sakthinagar`, `SGA — Sivaganga`, `MOD — Modakurichi`)**, individual divisions, and any selected `[start_date, end_date)` window ([dashboard_report_service.py](../../backend/services/dashboard_report_service.py) and [cane_harvest_report_kb.py](../../backend/knowledge_base/cane_harvest_report_kb.py)).

---

## Scope & Dynamic Filtering

Every metric and table respects the active dashboard filters:
- **Unit (`unit`)**: `ALL` (combined across all three units), `SNR` (Unit 1 – Sakthinagar), `SGA` (Unit 2 – Sivaganga), or `MOD` (Unit 4 – Modakurichi).
- **Division (`division`)**: `ALL` (cumulative across all divisions of the selected unit(s)) or any single division (`Division_Name` / `division`).
- **Period (`start_year`, `start_month`, `end_year`, `end_month`)**: Inclusive monthly range `[period_start, period_end)` (defaults to FY Apr–End Month when Cane Harvest Report is selected).

---

## Step 1: Farmer Trend Classification (`Small`, `Medium`, `Large`)

From **`dbo.MIS_CMS_Registration`** (`RegisteredDate` from `2019-01-01` through `:period_end`, filtered by `location_cd` when a specific unit `SNR`/`SGA`/`MOD` is chosen, or across all 3 units when `unit = 'ALL'`):

1. Group each farmer's (`RyotM_UID`) registrations by **Sugar Year (Oct–Sep)**:
   - If `MONTH(RegisteredDate) >= 10`, Sugar Year = `YEAR(RegisteredDate) + 1`; otherwise `YEAR(RegisteredDate)`.
2. Sum registered `Extent` for each `(RyotM_UID, sugar_year)`.
3. Take each farmer's **highest Sugar Year registered extent** (`MAX(sy_ext)`) across all years (`2019 – Till Date`, per Report Notes 1 & 2):

| Farmer Category | Rule on Highest Period Extent (`MAX(sy_ext)`) |
|---|---|
| **Small Farmer** | `< 2.5` acres |
| **Medium Farmer** | `2.5` to `5.0` acres (`>= 2.5` and `<= 5.0`) |
| **Large Farmer** | `> 5.0` acres |

---

## Step 2: Farmer-Level Harvest Totals & Yield

Join **`dbo.MIS_CMS_Plotwise_Supply`** (`S`) to **`dbo.MIS_CMS_Registration`** (`R`) on `S.PlotM_uid = R.PlotM_UID` and `S.Location_cd = R.location_cd`, filtered by `S.PlotOverDate >= :period_start AND S.PlotOverDate < :period_end` plus the selected **Unit** and **Division** filters.

Aggregate all harvested plots per farmer (`RyotM_UID`):

```text
Farmer Extent (Acres)   = SUM(S.Extent)
Farmer Quantity (MT)    = SUM(S.Crushed_Qty)
Farmer Yield (T/Acre)   = Farmer Quantity / Farmer Extent    (0 if Farmer Extent <= 0)
```

---

## Step 3: `Yield By Farmer Type`

1. **Median Yield (In Tonnes)**
   - Sort all farmers' individual **Farmer Yield** values inside that farmer category (`Small`, `Medium`, or `Large`) for the selected unit/division/period and take the **50th percentile / middle value** (`statistics.median` / SQL `PERCENTILE_CONT(0.5)`).
   - **Tonnage** (last column) is the median farmer yield across **all farmers combined** for that selection.

2. **Average Yield (In Tonnes)** *(Extent-weighted average)*

```text
Average Yield = SUM(Quantity in Category) / SUM(Extent in Category)
```

---

## Step 4: `Categorisation (Avg.Yield)`

### A. Yield Slab Assignment (`A+` through `G`)

Each farmer (`RyotM_UID`) in the selected unit/division/period is assigned to **one** slab based on their **Farmer Yield**:

| Slab | Yield Range (`Tonnes/Acre`) |
|---|---|
| **A+ Category** | `> 75` |
| **A Category** | `> 65` and `<= 75` |
| **B Category** | `> 55` and `<= 65` |
| **C Category** | `> 45` and `<= 55` |
| **D Category** | `> 35` and `<= 45` |
| **E Category** | `> 25` and `<= 35` |
| **F Category** | `> 0` and `<= 25` |
| **G Category** | `0` (`<= 0`) |

### B. Cell Metrics & `Total` Column

Inside each slab row and farmer group (`Small`, `Medium`, `Large`):
- **Count**: Distinct farmers (`RyotM_UID`) falling in that slab
- **Extent**: Total harvested `Extent` of those farmers (rounded half-up to nearest integer)
- **Quantity**: Total `Crushed_Qty` of those farmers (rounded half-up to nearest integer)
- **Total** (rightmost column block): Sum across `Small + Medium + Large` for that row

### C. Vertical `%` Columns (Share *Within* Each Farmer Group)

Every `%` column divides that row by the **Total** row of the **same farmer group** (`Count %`, `Extent %`, `Quantity %` each sum to `100` down the column):

```text
Count %    = ROUND(100 * Row Count    / Group Total Count)
Extent %   = ROUND(100 * Row Extent   / Group Total Extent)
Quantity % = ROUND(100 * Row Quantity / Group Total Quantity)
```

### D. Bottom `% Contribution` Row (Share *Across* Farmer Groups)

Displays `0` in `Count`, `Extent`, and `Quantity` value cells, and shows each farmer category's share relative to the **Grand Total** for that selection:

```text
Small / Medium / Large % Contribution = ROUND(100 * Group Total / Grand Total)
```

---

## Live `MIS_AI` Results Across All Three Units (`Apr 2026 – Oct 2026`, DB Snapshot up to `09-Sep-2026`)

| Unit | Farmers (`Count`) | Harvested Plots | Harvested Extent (`Ac`) | Harvested Qty (`MT`) | Median Yield (`T/Ac`) | Avg Yield (`T/Ac`) | Avg Cycle (`Days`) | `% Contrib (S \| M \| L Extent %)` |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **ALL Units Combined** | `9,032` | `13,425` | `18,862` | `7,16,415` | `38.71` | `37.98` | `362` | `22% \| 36% \| 41%` |
| **Unit 1 — Sakthinagar (`SNR`)** | `4,507` | `6,647` | `9,173` | `4,02,720` | `44.63` | `43.90` | `369` | `22% \| 35% \| 43%` |
| **Unit 2 — Sivaganga (`SGA`)** | `2,178` | `3,232` | `4,436` | `1,03,676` | `22.57` | `23.37` | `339` | `25% \| 40% \| 35%` |
| **Unit 4 — Modakurichi (`MOD`)** | `2,347` | `3,546` | `5,253` | `2,10,019` | `40.37` | `39.98` | `370` | `21% \| 36% \| 43%` |

- Note: `4,507 + 2,178 + 2,347 = 9,032` farmers, `9,173 + 4,436 + 5,253 = 18,862` acres, and `4,02,720 + 1,03,676 + 2,10,019 = 7,16,415` MT reconcile additively across all three units.
- For Sakthinagar (`SNR`) against the `31-Oct-2026` ERP printout (`6,185` farmers, `12,965` acres, `5,64,958` MT, avg yield `43.59`, `% Contribution Extent: 22% | 35% | 43%`), the difference in totals comes from `10-Sep-2026` to `31-Oct-2026` not yet being synced in `MIS_AI`.

---

## Additional Report Tables (`Harvest OverView` & `Registration OverView`)

- **Crop Life Cycle by Farmer Type**: Median and average plot `NoDays` (`DATEDIFF(day, DateOfPlantRatoon, PlotOverDate)`) across `Small`, `Medium`, `Large`, and `Total Count`.
- **Harvesting Cycle In Days**: Plot-level buckets (`Delayed > 360`, `On Time <= 360`, `On Time <= 330`, `Low Mature <= 300` down to `<= 180`), reporting `Count | % | Extent | % | Quantity | % | Yield`.
- **Crop & Variety Registration** (`MIS_CMS_Registration` in `[period_start, period_end)`):
  - `Crop`: `Plant`, `RATOON-1..4`, `>= RATOON-5` in Acres and `%`.
  - `Variety`: Top 5 varieties by Acre + `Others` + `Total`.
- **Category of Farmers**: Farmer counts, extent, average holding, average plots, trailing 12-month Retention % / New Farmers Added, Exited farmers (`MIS_CMS_Plot_DisposalExtent` with `PERISHED`, `O.D`, `LOCAL CRUSHING`, `DIVERT TO OTHER FACTORY` without current-period re-registration), `Dripflag = 1` registration %, Crop Loan availed %, and Nil Supplied extent % (`Crushed_Qty = 0`). (`SSL Schemes` and full `SSL Inputs` remain `N/A` where ERP tables are not replicated in `MIS_AI`.)

---

## Implementation References

- Backend calculation engine: [dashboard_report_service.py](../../backend/services/dashboard_report_service.py) (`DashboardReportService._build_cane_harvest_overview_and_registration`)
- Knowledge Base module (`"cane harvest report"`): [cane_harvest_report_kb.py](../../backend/knowledge_base/cane_harvest_report_kb.py)
- UI Tables component: [DashboardCaneHarvestTables.jsx](../../frontend/src/components/DashboardCaneHarvestTables.jsx)
