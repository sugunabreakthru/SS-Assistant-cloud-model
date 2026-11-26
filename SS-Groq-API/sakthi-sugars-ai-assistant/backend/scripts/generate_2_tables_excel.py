import os
from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

def build_excel():
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # Styling definitions
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    regular_font = Font(name="Calibri", size=10)
    center_align = Alignment(horizontal="center", vertical="top", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="top", wrap_text=True)
    
    thin_border = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )
    header_border = Border(
        left=Side(style='thin', color='102B44'),
        right=Side(style='thin', color='102B44'),
        top=Side(style='thin', color='102B44'),
        bottom=Side(style='medium', color='102B44')
    )

    # =========================================================================
    # SHEET 1: Compact Examples (2 Tables Only)
    # =========================================================================
    ws1 = wb.create_sheet(title="Compact Examples")
    ws1.views.sheetView[0].showGridLines = True

    headers_ws1 = ["Table Name", "Columns", "Column Meaning", "Join / Relationship"]
    ws1.append(headers_ws1)

    # Table 1: mis_cms_weighment
    t1_name = "MIS_AI.dbo.mis_cms_weighment"
    t1_cols = (
        "Company_cd; Location_cd; wgt_uid; ReceptionNo; WeightmentNo; ReceptionDate; "
        "WeighmentDate; TokenNo; wgt_season; VehicleMOwnerList_UID; GangM_UID; ImportedGang; "
        "Load_PID; RyotM_UID; PlotM_UID; CaneRateM_UID; PlotDistance; AdditionalDistance; "
        "TransportRate; Priority; ReceptionShiftno; BurntCane; BMTrequired; "
        "TripbasisTransportAmount; InPlatformno; OutPlatformno; InWeightmethod; OutWeightmethod; "
        "InWeight; OutWeight; BinderWeight; FMatpercentage; Foreignwgtded; NetWeight; "
        "Additionalwgt; Tandam; InDate; OutDate; WeightmentShiftno; StatusID; "
        "TripsheetTList_UID; CuttingRate; DieselBunkM_UID; DieselQty; "
        "AmtToTransporterAdvicedBySupplier; BrokerCautionDepositRate; BrokerCanePriceT_UID; "
        "uym_uid; ryotno; ryotname; plotno; extent; podate; plottype; divcd; division; "
        "sectcd; section; vil_cd; village; taluk; variety; PlantRatoon; pr_date; distance; "
        "othermilldistance; vehicleno; TareWeight; vehtype; veh_fueltype; har_size; plantspacing"
    )
    t1_meaning = (
        "NetWeight = net crushed cane weight in Metric Tonnes (primary crushing tonnage metric);\n"
        "WeighmentDate = transaction timestamp/date when cane was weighed and crushed at factory weighbridge;\n"
        "wgt_season = crushing season year (e.g., 2024, 2025);\n"
        "Location_cd = manufacturing unit code ('SNR' for Sakthi Nagar Unit 1, 'SGA' for Sivaganga Unit 2, 'MOD' for Modakurichi Unit 4);\n"
        "Company_cd = company code ('SSL');\n"
        "WeightmentNo = unique weighment ticket/slip serial number;\n"
        "TokenNo = gate entry token number;\n"
        "InWeight = gross vehicle weight with harvested cane (Tonnes);\n"
        "OutWeight / TareWeight = empty vehicle tare weight (Tonnes);\n"
        "Foreignwgtded / BinderWeight = deductions for trash, binding ropes, and foreign matter;\n"
        "BurntCane = boolean flag (1/0 or True/False) indicating accidental/burnt cane supply;\n"
        "RyotM_UID / ryotno / ryotname = farmer master unique identifier, registration code, and farmer name;\n"
        "PlotM_UID / plotno = plot master identifier and operational plot number;\n"
        "divcd / division = cane operational division code and name (e.g. 'GOBI (EAST)', 'MILL SITE', 'AVALPOONDURAI');\n"
        "sectcd / section = cane section code and name;\n"
        "vil_cd / village = revenue village code and name;\n"
        "taluk = administrative taluk name;\n"
        "variety = cane variety code/name (e.g., '86032', 'COV.9356');\n"
        "PlantRatoon = crop cycle classification ('P' for Plant cane, 'R-1'/'R-2' for Ratoons);\n"
        "pr_date = planting/ratoon start date;\n"
        "podate = plot over date;\n"
        "extent = plot area in acres;\n"
        "vehicleno / vehtype = vehicle registration number and transport mode (e.g. Tractor, Lorry, Bull Cart);\n"
        "GangM_UID / ImportedGang = harvesting gang ID and outside gang flag;\n"
        "CuttingRate / TransportRate = cane harvesting cutting rate and transport charge rate per Tonne."
    )
    t1_join = (
        "Table Grain: One record per weighment trip/load (1:many per PlotM_UID and RyotM_UID).\n"
        "Key Joins:\n"
        "1. Join with dbo.MIS_CMS_Registration on W.PlotM_UID = R.PlotM_UID (or W.Company_cd = R.COMPANY_CD AND W.Location_cd = R.location_cd AND W.plotno = R.PlotNo) to analyze plot yield (crushed tonnes / registered acres) and plot registration dates.\n"
        "2. Join with dbo.Trn_Date_Mst on CAST(W.WeighmentDate AS DATE) = CAST(T.Trn_Date AS DATE) AND W.Company_cd = T.Company_cd to map FinancialYear, CrushingSeason, and operational calendar weeks.\n"
        "3. Roll-up: RyotM_UID aggregates multiple loads to one farmer; divcd / Location_cd aggregates loads to division and manufacturing unit totals."
    )

    # Table 2: MIS_CMS_Registration
    t2_name = "MIS_AI.dbo.MIS_CMS_Registration"
    t2_cols = (
        "COMPANY_CD; location_cd; season; PlotM_UID; CaneProcess_UID; DocumentNo; "
        "RegisteredDate; UYM_UID; RyotM_UID; PlotNo; PlotType; VarietyM_UID; OMillPlotcode; "
        "DateOfPlantRatoon; RegisterationPaper; Addldetails; FieldName; PlantRatoon_PID; "
        "Distance; Extent; MaturityDate; PhysiologyDate; Soil_PID; Plantspacing_PID; "
        "Plantsysid_PID; Nursery_PID; Trail_PID; Intercrop_PID; spltype_PID; Irrigation_PID; "
        "Dripflag; Own_Leased; PartyBankM_UID; GovtKhataNo; Agreementno; Clrequiredflag; "
        "BasicDataMList_UID; PlotOverDate; OldUYM_UID; OldPlotID; DivisionM_UID; SectionM_UID; "
        "VillageM_UID; CropLoanFeasibility_UID; FertilizerScheduleM_UID; FertilizerPartyM_UID; "
        "InsurancePartyM_UID; Insuranceamt; Insuranceno; Insurancedate; CroploanGenerated; "
        "RowID; CaneProcessStatusID; LandType_PID; Terrian_Road_PID; Ayacutid_PID; Hamlet_UID; "
        "Registered_UnitM_UID; PreparedDate; DripType_PID; Zonem_UID; varietycode; varietyname; "
        "PlantRatoon; PlantSpacing; PlantSystem; SpecialType; trail; nursery; intercrop; "
        "irrigation; soiltype; divcd; division; sectcd; section; vil_cd; village; taluk"
    )
    t2_meaning = (
        "PlotM_UID = unique master plot identifier (primary key for cane plots);\n"
        "RyotM_UID = unique master farmer/ryot identifier;\n"
        "Extent = registered standing cane area in acres (primary land extent metric);\n"
        "DateOfPlantRatoon = exact date when cane was planted or ratooned (base date for cane age and maturity calculation);\n"
        "RegisteredDate = formal agreement and registration date;\n"
        "PlotOverDate = date when harvesting was completed / plot closed (NULL or future date indicates active standing cane);\n"
        "season = planting/registration season year (e.g., 2024, 2025);\n"
        "location_cd = factory unit code ('SNR' for Sakthi Nagar Unit 1, 'SGA' for Sivaganga Unit 2, 'MOD' for Modakurichi Unit 4);\n"
        "COMPANY_CD = company code ('SSL');\n"
        "PlotNo = unique field plot number assigned to farmer;\n"
        "DocumentNo / Agreementno = legal registration agreement number;\n"
        "varietycode / varietyname = cane variety code and name (e.g. '86032', 'COV.9356');\n"
        "PlantRatoon = crop cycle classification ('P' for Plant cane, 'R-1' for 1st Ratoon, 'R-2' for 2nd Ratoon);\n"
        "Dripflag = boolean flag (1/0 or True/False) indicating drip irrigation installation;\n"
        "Own_Leased = land ownership flag (Own land vs Leased field);\n"
        "irrigation / Irrigation_PID = irrigation source (Canal, Borewell, Well, Rainfed);\n"
        "soiltype / Soil_PID = soil texture classification (Red, Black, Clay, Loam);\n"
        "divcd / division = cane operational division code and name;\n"
        "sectcd / section = cane operational section code and name;\n"
        "vil_cd / village = revenue village code and name;\n"
        "taluk = administrative revenue taluk;\n"
        "MaturityDate / PhysiologyDate = biological cane maturity milestone dates;\n"
        "Distance = field haulage distance to factory mill gate."
    )
    t2_join = (
        "Table Grain: One record per registered plot (1:1 grain on PlotM_UID).\n"
        "Key Joins:\n"
        "1. Join with dbo.mis_cms_weighment on R.PlotM_UID = W.PlotM_UID (1:N relationship) to measure harvested yield (crushed tonnes / registered acres) and supply progress.\n"
        "2. Join with dbo.MIS_CMS_Plot_DisposalExtent on R.PlotM_UID = D.PlotM_UID to reconcile non-mill disposal areas (seed cane, local jaggery/khandsari, cattle feed).\n"
        "3. Join with dbo.Trn_Date_Mst on CAST(R.RegisteredDate AS DATE) = CAST(T.Trn_Date AS DATE) to analyze planting seasonality and financial year commitments.\n"
        "4. Farmer Master: Group by RyotM_UID to calculate total registered holding and multi-plot acreage per farmer."
    )

    ws1.append([t1_name, t1_cols, t1_meaning, t1_join])
    ws1.append([t2_name, t2_cols, t2_meaning, t2_join])

    # Format ws1
    col_widths_ws1 = {"A": 32, "B": 55, "C": 70, "D": 65}
    for col_letter, width in col_widths_ws1.items():
        ws1.column_dimensions[col_letter].width = width

    for cell in ws1[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = header_border
    ws1.row_dimensions[1].height = 28

    for row_idx in [2, 3]:
        ws1.row_dimensions[row_idx].height = 220
        for col_idx in range(1, 5):
            cell = ws1.cell(row=row_idx, column=col_idx)
            cell.font = regular_font
            cell.alignment = left_align
            cell.border = thin_border


    # =========================================================================
    # SHEET 2: Question Mapping (Representative questions for both tables)
    # =========================================================================
    ws2 = wb.create_sheet(title="Question Mapping")
    ws2.views.sheetView[0].showGridLines = True

    headers_ws2 = [
        "Question",
        "Answer / Expected Output",
        "Source Table(s)",
        "Columns to Fetch",
        "How the Columns Are Used"
    ]
    ws2.append(headers_ws2)

    questions = [
        # Questions for mis_cms_weighment
        (
            "What is the total cane crushed (in Tonnes) by unit and division for season 2025?",
            "A summary report displaying total NetWeight (Metric Tonnes), total trip count, and burnt cane tonnage grouped by manufacturing unit (Location_cd: Sakthi Nagar, Sivaganga, Modakurichi) and cane division for the 2025 crushing season.",
            "Primary: MIS_AI.dbo.mis_cms_weighment",
            "Location_cd, division, wgt_season, NetWeight, BurntCane, WeightmentNo",
            "Filter WHERE wgt_season = 2025. Group by Location_cd, division. Aggregate SUM(NetWeight) AS Total_Crushed_Tonnes, COUNT(WeightmentNo) AS Total_Trips, and SUM(CASE WHEN BurntCane = 1 THEN NetWeight ELSE 0 END) AS Burnt_Cane_Tonnes. Order by Location_cd, Total_Crushed_Tonnes DESC."
        ),
        (
            "Get the daily cane weighment and crushing quantity between two dates for Sakthi Nagar unit.",
            "A chronological day-wise crushing report listing WeighmentDate, total weighment trips, gross weight (InWeight), empty vehicle tare weight (OutWeight), foreign matter deductions, and net crushed cane (NetWeight) in Tonnes for Sakthi Nagar (Location_cd = 'SNR').",
            "Primary: MIS_AI.dbo.mis_cms_weighment",
            "WeighmentDate, Location_cd, InWeight, OutWeight, Foreignwgtded, NetWeight, WeightmentNo",
            "Filter WHERE Location_cd = 'SNR' AND CAST(WeighmentDate AS DATE) BETWEEN @start_date AND @end_date. Group by CAST(WeighmentDate AS DATE). Aggregate COUNT(WeightmentNo) AS Trips, SUM(InWeight), SUM(OutWeight), SUM(Foreignwgtded), SUM(NetWeight). Order by WeighmentDate ASC."
        ),
        (
            "What is the variety-wise and crop-type (Plant vs Ratoon) cane crushed breakdown for the current crushing season?",
            "A detailed operational breakdown of crushed cane tonnage and percentage share grouped by cane variety (e.g. 86032, COV.9356) and crop classification ('P' for Plant cane, 'R-1'/'R-2' for Ratoons) for the specified season.",
            "Primary: MIS_AI.dbo.mis_cms_weighment",
            "wgt_season, variety, PlantRatoon, NetWeight",
            "Filter WHERE wgt_season = @season. Group by variety, PlantRatoon. Aggregate SUM(NetWeight) AS Crushed_Tonnes. Compute percentage of total crushing. Order by Crushed_Tonnes DESC."
        ),
        (
            "Show burnt cane supply quantity and percentage by division for the 2025 season.",
            "A monitoring report displaying total cane crushed, burnt cane tonnage (where BurntCane = 1), and burnt cane percentage grouped by cane division to identify fire incident clusters.",
            "Primary: MIS_AI.dbo.mis_cms_weighment",
            "wgt_season, division, BurntCane, NetWeight",
            "Filter WHERE wgt_season = 2025. Group by division. Aggregate SUM(NetWeight) AS Total_Cane, SUM(CASE WHEN BurntCane = 1 THEN NetWeight ELSE 0 END) AS Burnt_Cane, and calculate ROUND((SUM(CASE WHEN BurntCane = 1 THEN NetWeight ELSE 0 END) * 100.0) / NULLIF(SUM(NetWeight), 0), 2) AS Burnt_Percentage."
        ),

        # Questions for MIS_CMS_Registration
        (
            "What is the total registered cane area (in acres) by division and crop type (Plant vs Ratoon) for season 2025?",
            "A management summary showing total registered standing area (Extent in acres) and registered plot count grouped by division and crop cycle ('P' for Plant cane, 'R-1'/'R-2' for Ratoon) across all 3 units for season 2025.",
            "Primary: MIS_AI.dbo.MIS_CMS_Registration",
            "COMPANY_CD, location_cd, season, division, PlantRatoon, Extent, PlotNo",
            "Filter WHERE season = 2025. Group by location_cd, division, PlantRatoon. Aggregate SUM(Extent) AS Total_Registered_Acres, COUNT(PlotNo) AS Total_Plots. Order by location_cd, division, PlantRatoon."
        ),
        (
            "Get the standing cane area grouped by cane age slabs (e.g., <8 months, 8-10 months, 10-12 months, >12 months) as of today.",
            "An agronomy report showing balance standing cane area (Extent in acres) grouped into cane age slabs calculated from DateOfPlantRatoon up to current date for unharvested plots (PlotOverDate IS NULL or > GETDATE()).",
            "Primary: MIS_AI.dbo.MIS_CMS_Registration. Supporting: MIS_CMS_Plot_DisposalExtent (for non-mill disposals).",
            "PlotM_UID, season, location_cd, division, DateOfPlantRatoon, PlotOverDate, Extent, PlantRatoon",
            "Filter WHERE (PlotOverDate IS NULL OR PlotOverDate > GETDATE()) AND season >= 2024. Calculate age in months: DATEDIFF(day, DateOfPlantRatoon, GETDATE()) / 30.4. Group by CASE slabs: '< 8 Months', '8 - 10 Months', '10 - 12 Months', '> 12 Months'. Aggregate SUM(Extent) AS Balance_Area_Acres."
        ),
        (
            "Show variety-wise registered area and drip irrigation adoption percentage across all 3 units.",
            "A sustainability and water management report comparing registered cane acreage by variety, total area under drip irrigation (Dripflag = 1), and drip adoption percentage for Sakthi Nagar, Sivaganga, and Modakurichi.",
            "Primary: MIS_AI.dbo.MIS_CMS_Registration",
            "location_cd, varietyname, Dripflag, Extent",
            "Group by location_cd, varietyname. Aggregate SUM(Extent) AS Total_Acres, SUM(CASE WHEN Dripflag = 1 THEN Extent ELSE 0 END) AS Drip_Acres, and compute ROUND((SUM(CASE WHEN Dripflag = 1 THEN Extent ELSE 0 END) * 100.0) / NULLIF(SUM(Extent), 0), 2) AS Drip_Adoption_Pct. Order by location_cd, Total_Acres DESC."
        ),
        (
            "What is the total number of registered farmers and plot acreage by section and village for Sivaganga unit?",
            "A field operational report for Sivaganga (location_cd = 'SGA') listing cane section, village, distinct farmer count (RyotM_UID), plot count, and total registered extent in acres for season 2025.",
            "Primary: MIS_AI.dbo.MIS_CMS_Registration",
            "location_cd, season, section, village, RyotM_UID, PlotNo, Extent",
            "Filter WHERE location_cd = 'SGA' AND season = 2025. Group by section, village. Aggregate COUNT(DISTINCT RyotM_UID) AS Farmer_Count, COUNT(PlotNo) AS Plot_Count, SUM(Extent) AS Total_Acres. Order by section, Total_Acres DESC."
        )
    ]

    for q in questions:
        ws2.append(list(q))

    # Format ws2
    col_widths_ws2 = {"A": 36, "B": 48, "C": 36, "D": 50, "E": 65}
    for col_letter, width in col_widths_ws2.items():
        ws2.column_dimensions[col_letter].width = width

    for cell in ws2[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = header_border
    ws2.row_dimensions[1].height = 28

    for row_idx in range(2, len(questions) + 2):
        ws2.row_dimensions[row_idx].height = 90
        for col_idx in range(1, 6):
            cell = ws2.cell(row=row_idx, column=col_idx)
            cell.font = regular_font
            cell.alignment = left_align
            cell.border = thin_border

    # Save to both target locations
    export_dir = Path(
        os.getenv("SAKTHI_EXPORT_DIR", str(Path.home() / "Downloads"))
    ).expanduser()
    if not export_dir.is_absolute():
        export_dir = Path(__file__).resolve().parents[1] / export_dir
    export_dir.mkdir(parents=True, exist_ok=True)
    target_orig = export_dir / "Sakthi_Sugars_Question_Mapping_and_Compact_Examples_Only.xlsx"
    target_copy = export_dir / "Sakthi_Sugars_2_Tables_Mapping_and_Compact_Examples.xlsx"

    wb.save(target_orig)
    print(f"Updated: {target_orig}")
    wb.save(target_copy)
    print(f"Saved copy: {target_copy}")

if __name__ == "__main__":
    build_excel()
