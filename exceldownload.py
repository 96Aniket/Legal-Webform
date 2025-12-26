# excel_bp.py
import pandas as pd  # type: ignore
from flask import Blueprint, send_file, jsonify, request
from Execute.executesql import get_connection
import io
 
excel_bp = Blueprint("excel_bp", __name__)
 
# -------------------- Column Definitions --------------------
COLUMNS = [
    ("sr_no", "Sr No"),
    ("company", "Company"),
    ("by_and_against", "By & Against"),
    ("state", "State"),
    ("court", "Court"),
    ("classification", "Classification"),
    ("sub_classification", "Sub Classification"),
    ("risk_category", "Risk Category"),
    ("active_dormant_cases", "Active / Dormant Cases"),
    ("open_close", "Open / Close"),
    ("stage_of_case", "Stage of Case"),
    ("lms_unique_no", "LMS Unique No"),
    ("files_uploaded_in_dms", "Files Uploaded in DMS"),
    ("case_no", "Case No"),
    ("name_of_petitioner", "Name of Petitioner"),
    ("name_of_respondent", "Name of Respondent"),
    ("place_of_suit_forum", "Place of Suit / Forum"),
    ("district", "District"),
    ("financial_claim_inr", "Financial Claim (INR)"),
    ("amt_decreed_by_court_inr", "Amount Decreed by Court (INR)"),
    ("amt_claimed_by_pil_inr", "Amount Claimed by PIL (INR)"),
    ("amt_deposited_with_court_inr", "Amount Deposited with Court (INR)"),
    ("ca_award", "CA Award"),
    ("brief_summary_of_facts", "Brief Summary of Facts"),
    ("current_status", "Current Status"),
    ("last_hearing_date", "Last Hearing Date"),
    ("details_of_proceeding_on_lhd", "Details of Proceeding on LHD"),
    ("next_date_of_hearing", "Next Date of Hearing"),
    ("plaint_petition", "Plaint / Petition"),
    ("reply_counter", "Reply / Counter"),
    ("disposed", "Disposed"),
    ("responsibility", "Responsibility"),
    ("case_cnr_number", "Case CNR Number"),
    ("remarks", "Remarks"),
    ("advocates", "Advocates"),
    ("letter_of_engagement", "Letter of Engagement"),
    ("due_diligence_report", "Due Diligence Report"),
    ("dd_due_dates", "Due Diligence Due Dates"),
]
 
COLUMN_NAMES = [col[0] for col in COLUMNS]
DISPLAY_NAMES = [col[1] for col in COLUMNS]
 
# -------------------- Fetch Data --------------------
def fetch_table_data():
    """Fetch full table data using only the provided columns"""
    conn = get_connection()
    cursor = conn.cursor()
    col_list = ", ".join(f"[{col}]" for col in COLUMN_NAMES)
    query = f"SELECT {col_list} FROM material_logistics_1"
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    return [tuple(row) for row in rows]
 
# -------------------- Helper: Excel Writer --------------------
def write_excel(df, sheet_name="Sheet1"):
    """Write DataFrame to Excel with old styles, header colors, borders and a styled Sheet 'Monthly Summary' with totals."""
    output = io.BytesIO()
    writer = pd.ExcelWriter(output, engine="xlsxwriter")
    df.to_excel(writer, sheet_name=sheet_name, index=False, startrow=0)

    workbook = writer.book
    worksheet = writer.sheets[sheet_name]

    # ---------------- Header coloring logic (unchanged) ----------------
    light_green_cols = {
        "Company", "By & Against", "State", "Court",
        "Classification", "Sub Classification", "Risk Category",
        "Active / Dormant Cases", "Open / Close", "Stage of Case"
    }
    light_purple_cols = {"LMS Unique No", "Files Uploaded in DMS"}
    light_yellow_cols = {
        "Case No", "Name of Petitioner", "Name of Respondent",
        "Place of Suit / Forum", "District", "Financial Claim (INR)",
        "Amount Decreed by Court (INR)", "Amount Claimed by PIL (INR)",
        "Amount Deposited with Court (INR)", "CA Award",
        "Brief Summary of Facts", "Current Status", "Last Hearing Date",
        "Details of Proceeding on LHD", "Next Date of Hearing",
        "Plaint / Petition", "Reply / Counter", "Disposed",
        "Responsibility", "Case CNR Number"
    }

    header_formats = {
        "green": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#C6E0B4", "border": 1}),
        "purple": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#9BC2E6", "border": 1}),
        "yellow": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#FFD966", "border": 1}),
        "orange": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#FCE4D6", "border": 1})
    }

    bordered_text = workbook.add_format({"text_wrap": True, "valign": "top", "align": "left", "border": 1})
    bordered_number = workbook.add_format({"num_format": '#,##,##0.00', "align": "right", "border": 1})

    # Write headers with color (df.columns likely DISPLAY_NAMES — we keep printing whatever df has)
    for idx, col in enumerate(df.columns):
        if col in light_green_cols:
            fmt = header_formats["green"]
        elif col in light_purple_cols:
            fmt = header_formats["purple"]
        elif col in light_yellow_cols:
            fmt = header_formats["yellow"]
        else:
            fmt = header_formats["orange"]
        worksheet.write(0, idx, col, fmt)

    # Write data with borders (existing behavior)
    bordered_number_int = workbook.add_format({
        "border": 1,
        "num_format": '#,##,##0'   # Indian integer format, no decimals
    })

    number_cols = [
        "Financial Claim (INR)", "Amount Decreed by Court (INR)",
        "Amount Claimed by PIL (INR)", "Amount Deposited with Court (INR)"
    ]

    for row_idx, row in enumerate(df.itertuples(index=False), start=1):
        for col_idx, value in enumerate(row):
            col_name = df.columns[col_idx]
            if col_name in number_cols:
                try:
                    clean_value = str(value).replace(",", "") if value not in (None, "") else "0"
                    int_value = int(float(clean_value))
                    worksheet.write_number(row_idx, col_idx, int_value, bordered_number_int)
                except Exception:
                    worksheet.write(row_idx, col_idx, value, bordered_text)
            else:
                worksheet.write(row_idx, col_idx, value, bordered_text)

    # Auto-width & freeze
    for idx, col in enumerate(df.columns):
        max_len = max(df[col].astype(str).map(len).max(), len(col)) + 2
        worksheet.set_column(idx, idx, min(max_len, 70))
    worksheet.freeze_panes(1, 0)

    # ---------------- Normalize df columns to machine names ----------------
    # Create a safe copy and map columns to the machine-friendly COLUMN_NAMES
    df2 = df.copy()

    # Build mapping: lower(display_name) -> machine_name, lower(machine_name) -> machine_name
    display_to_machine = {}
    for machine, display in zip(COLUMN_NAMES, DISPLAY_NAMES):
        display_to_machine[display.lower()] = machine
        display_to_machine[machine.lower()] = machine

    # new columns list
    new_cols = []
    for col in df2.columns:
        key = col.lower()
        if key in display_to_machine:
            new_cols.append(display_to_machine[key])
        else:
            # fallback: keep original (but lower)
            new_cols.append(col if col in COLUMN_NAMES else col.lower())
    df2.columns = new_cols

    # Ensure numeric column exists and is numeric
    if "financial_claim_inr" in df2.columns:
        df2["financial_claim_inr"] = pd.to_numeric(df2["financial_claim_inr"].replace("", 0).fillna(0), errors="coerce").fillna(0)
    else:
        df2["financial_claim_inr"] = 0

    # Ensure other important columns exist
    for col in ("court", "classification", "active_dormant_cases", "by_and_against", "company", "sub_classification", "state", "disposed"):
        if col not in df2.columns:
            df2[col] = ""

    # ------------------ SHEET-2 CALCULATIONS ------------------

    # Helper safe functions
    def safe_count(mask):
        try:
            return int(mask.sum())
        except Exception:
            return 0

    def safe_sum(mask):
        try:
            return float(df2.loc[mask, "financial_claim_inr"].sum())
        except Exception:
            return 0.0

    # ---------- LEFT TABLE CALCULATIONS ----------
    left_conditions = [
        ("court == 'Supreme Court'"),
        ("court == 'High Court'"),
        ("court == 'PNGRB'"),
        ("classification.str.contains('rou', case=False, na=False)"),
        ("court.str.contains('civil', case=False, na=False)"),
        ("court == 'Magistrate'"),
        ("court == 'Labour'"),
        ("disposed == 'Yes'"),
        ("active_dormant_cases == 'Active'"),
        ("by_and_against == 'BY'"),
        ("by_and_against == 'AGAINST'"),
        ("company == 'EWPL'"),
        ("sub_classification == 'PIL'"),
        ("sub_classification == 'PIL' and by_and_against == 'BY'"),
        ("sub_classification == 'PIL' and by_and_against == 'AGAINST'")
    ]

    left_results = []
    for cond in left_conditions:
        try:
            mask = df2.query(cond).index.to_series().notnull()  # boolean mask-ish
            count = df2.query(cond).shape[0]
            amt = float(df2.query(cond)["financial_claim_inr"].sum())
        except Exception:
            # fallback by evaluating expression carefully
            try:
                sel = df2.loc[df2.eval(cond)]
                count = sel.shape[0]
                amt = float(sel["financial_claim_inr"].sum())
            except Exception:
                count = 0
                amt = 0.0
        left_results.append((count, amt))

    # ---------- RIGHT TABLE CALCULATIONS (State-wise) ----------
    states = ["Andhra Pradesh", "Telangana", "Karnataka", "Maharashtra", "Gujarat", "Supreme Court", "Regulatory"]
    right_results = []
    for st in states:
        ongoing_mask = (df2["state"] == st) & (df2["active_dormant_cases"].str.lower() == "active")
        dormant_mask = (df2["state"] == st) & (df2["active_dormant_cases"].str.lower() == "dormant")

        ocases = safe_count(ongoing_mask)
        oamt = safe_sum(ongoing_mask)
        dcases = safe_count(dormant_mask)
        damt = safe_sum(dormant_mask)

        right_results.append([st, ocases, oamt, dcases, damt])

    # TOTAL row
    total_ongoing_cases = sum(r[1] for r in right_results)
    total_ongoing_amt = sum(r[2] for r in right_results)
    total_dormant_cases = sum(r[3] for r in right_results)
    total_dormant_amt = sum(r[4] for r in right_results)
    right_results.append(["TOTAL", total_ongoing_cases, total_ongoing_amt, total_dormant_cases, total_dormant_amt])

    # ------------------------ SHEET 2: Monthly Summary ------------------------
    summary = workbook.add_worksheet("Monthly Summary")

    title_fmt = workbook.add_format({
        "bold": True,
        "font_size": 14,
        "align": "center",
        "valign": "vcenter",
        "bg_color": "#305496",
        "font_color": "white"
    })

    section_title_fmt = workbook.add_format({
        "bold": True,
        "font_size": 11,
        "align": "left",
        "valign": "vcenter"
    })

    header_fmt = workbook.add_format({
        "bold": True,
        "bg_color": "#D9D9D9",
        "border": 1,
        "align": "center",
        "valign": "vcenter"
    })

    blue_header_fmt = workbook.add_format({
        "bold": True,
        "bg_color": "#D9E1F2",
        "border": 1,
        "align": "center",
        "valign": "vcenter",
        "text_wrap": True
    })

    cell_fmt = workbook.add_format({
        "border": 1,
        "align": "left",
        "valign": "vcenter"
    })

    number_fmt = workbook.add_format({
        "border": 1,
        "align": "right",
        "valign": "vcenter",
        "num_format": "#,##0.00"
    })

    bold_border = workbook.add_format({
        "bold": True,
        "border": 1
    })

    red_fmt = workbook.add_format({
        "border": 1,
        "font_color": "red",
        "align": "right"
    })

    # Title row
    summary.merge_range("A1:L1", "MMR & BIG India as on {DATE}", title_fmt)
    summary.set_row(0, 25)

    # Left table header
    summary.write("A3", "Litigation Overview as on {DATE}", section_title_fmt)
    summary.write("A5", "", header_fmt)
    summary.write("B5", "No. of Cases", header_fmt)
    summary.write("C5", "Claim Amt (in Rs. Cr.)", header_fmt)

    left_rows_labels = [
        "Supreme Court", "High Court", "PNGRB",
        "Dist Court (RoU Compensation Cases)", "Dist Court (Civil cases)",
        "Magistrate (Criminal cases)", "Labour", "Decreed Cases",
        "Total Pending cases", "(a) Cases filed 'BY'", "(b) Cases filed 'AGAINST'",
        "EWPL cases out of total pending cases", "PIL cases out of total pending cases",
        "(a) Cases filed by PIL", "(b) Cases filed against PIL"
    ]

    r = 6
    for i, label in enumerate(left_rows_labels):
        fmt = bold_border if "Total Pending" in label else cell_fmt
        summary.write(r, 0, label, fmt)
        # write counts and amounts from left_results (safe indexing)
        count_val, amt_val = (left_results[i] if i < len(left_results) else (0, 0.0))
        summary.write(r, 1, count_val, fmt)
        summary.write(r, 2, amt_val, number_fmt)
        r += 1

    # Right table header & merged titles
    summary.merge_range("G3:L3", "Classification of Total Pending cases", section_title_fmt)
    summary.merge_range("G4:I4", "Ongoing litigation\n(likely hearing of cases in)", blue_header_fmt)
    summary.merge_range("J4:K4", "Dormant\n(likely hearing of cases in)", blue_header_fmt)

    summary.write("G5", "State", header_fmt)
    summary.write("H5", "No. of cases", header_fmt)
    summary.write("I5", "Amt involved in cr", header_fmt)
    summary.write("J5", "No. of cases", header_fmt)
    summary.write("K5", "Amt involved in cr", header_fmt)

    r = 6
    for row in right_results:
        st, ocases, oamt, dcases, damt = row
        fmt = bold_border if str(st).upper() == "TOTAL" else cell_fmt
        summary.write(r, 6, st, fmt)
        summary.write(r, 7, ocases, fmt)
        summary.write(r, 8, oamt, number_fmt)
        summary.write(r, 9, dcases, fmt)
        summary.write(r, 10, damt, number_fmt)
        r += 1

    # Column widths
    summary.set_column("A:A", 45)
    summary.set_column("B:C", 18)
    summary.set_column("G:G", 20)
    summary.set_column("H:K", 18)

    # Finish
    writer.close()
    output.seek(0)
    return output

    """Write DataFrame to Excel with old styles, header colors, borders"""
    output = io.BytesIO()
    writer = pd.ExcelWriter(output, engine="xlsxwriter")
    df.to_excel(writer, sheet_name=sheet_name, index=False, startrow=0)
 
    workbook = writer.book
    worksheet = writer.sheets[sheet_name]
 
    # Header colors
    light_green_cols = {
        "Company", "By & Against", "State", "Court",
        "Classification", "Sub Classification", "Risk Category",
        "Active / Dormant Cases", "Open / Close", "Stage of Case"
    }
    light_purple_cols = {"LMS Unique No", "Files Uploaded in DMS"}
    light_yellow_cols = {
        "Case No", "Name of Petitioner", "Name of Respondent",
        "Place of Suit / Forum", "District", "Financial Claim (INR)",
        "Amount Decreed by Court (INR)", "Amount Claimed by PIL (INR)",
        "Amount Deposited with Court (INR)", "CA Award",
        "Brief Summary of Facts", "Current Status", "Last Hearing Date",
        "Details of Proceeding on LHD", "Next Date of Hearing",
        "Plaint / Petition", "Reply / Counter", "Disposed",
        "Responsibility", "Case CNR Number"
    }
 
    header_formats = {
        "green": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#C6E0B4", "border": 1}),
        "purple": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#9BC2E6", "border": 1}),
        "yellow": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#FFD966", "border": 1}),
        "orange": workbook.add_format({"bold": True, "text_wrap": True, "valign": "top", "fg_color": "#FCE4D6", "border": 1})
    }
 
    bordered_text = workbook.add_format({"text_wrap": True, "valign": "top", "align": "left", "border": 1})
    bordered_number = workbook.add_format({"num_format": '#,##,##0.00', "align": "right", "border": 1})
 
    # Write headers with color
    for idx, col in enumerate(df.columns):
        if col in light_green_cols:
            fmt = header_formats["green"]
        elif col in light_purple_cols:
            fmt = header_formats["purple"]
        elif col in light_yellow_cols:
            fmt = header_formats["yellow"]
        else:
            fmt = header_formats["orange"]
        worksheet.write(0, idx, col, fmt)
 
    # Write data with borders
    # Integer + Indian comma format (no decimals)
    bordered_number = workbook.add_format({
        "border": 1,
        "num_format": '#,##,##0'   # <-- Indian format (lakhs/crores) with NO decimals
    })
 
    number_cols = [
        "Financial Claim (INR)", "Amount Decreed by Court (INR)",
        "Amount Claimed by PIL (INR)", "Amount Deposited with Court (INR)"
    ]
 
    for row_idx, row in enumerate(df.itertuples(index=False), start=1):
        for col_idx, value in enumerate(row):
            col_name = df.columns[col_idx]
 
            if col_name in number_cols:
                try:
                    # Remove existing commas
                    clean_value = str(value).replace(",", "") if value else "0"
 
                    # Convert float → int (remove any decimal parts)
                    int_value = int(float(clean_value))
 
                    # Write clean integer with Indian commas
                    worksheet.write_number(row_idx, col_idx, int_value, bordered_number)
 
                except Exception:
                    worksheet.write(row_idx, col_idx, value, bordered_text)
 
            else:
                worksheet.write(row_idx, col_idx, value, bordered_text)
 
 
 
    # Auto-width
    for idx, col in enumerate(df.columns):
        max_len = max(df[col].astype(str).map(len).max(), len(col)) + 2
        worksheet.set_column(idx, idx, min(max_len, 70))
    worksheet.freeze_panes(1, 0)

        # ------------------ SHEET-2 CALCULATIONS ------------------

    # Convert df columns to lowercase for safer filtering
    df2 = df.copy()
    df2.columns = [c.lower() for c in df2.columns]

    def count_cases(filter_cond):
        return df2.query(filter_cond).shape[0]

    def sum_amount(filter_cond):
        try:
            return float(df2.query(filter_cond)["financial_claim_inr"].fillna(0).sum())
        except:
            return 0

    # ---------- LEFT TABLE CALCULATIONS ----------

    left_values = [
        ("court == 'Supreme Court'",),
        ("court == 'High Court'",),
        ("court == 'PNGRB'",),
        ("classification.str.contains('rou', case=False, na=False)",),
        ("court.str.contains('civil', case=False, na=False)",),
        ("court == 'Magistrate'",),
        ("court == 'Labour'",),
        ("disposed == 'Yes'",),
        ("active_dormant_cases == 'Active'",),
        ("by_and_against == 'BY'",),
        ("by_and_against == 'AGAINST'",),
        ("company == 'EWPL'",),
        ("sub_classification == 'PIL'",),
        ("sub_classification == 'PIL' and by_and_against == 'BY'",),
        ("sub_classification == 'PIL' and by_and_against == 'AGAINST'",)
    ]

    left_results = []
    for cond in left_values:
        cond = cond[0]
        left_results.append([
            count_cases(cond),
            sum_amount(cond)
        ])

    # ---------- RIGHT TABLE CALCULATIONS (State-wise) ----------

    states = ["Andhra Pradesh", "Telangana", "Karnataka",
              "Maharashtra", "Gujarat", "Supreme Court", "Regulatory"]

    right_results = []

    for st in states:
        ongoing = df2[(df2["state"] == st) & (df2["active_dormant_cases"] == "Active")]
        dormant = df2[(df2["state"] == st) & (df2["active_dormant_cases"] == "Dormant")]

        right_results.append([
            st,
            len(ongoing),
            float(ongoing["financial_claim_inr"].fillna(0).sum()),
            len(dormant),
            float(dormant["financial_claim_inr"].fillna(0).sum())
        ])

    # Add TOTAL row
    total_ongoing_cases = sum(r[1] for r in right_results)
    total_ongoing_amt = sum(r[2] for r in right_results)
    total_dormant_cases = sum(r[3] for r in right_results)
    total_dormant_amt = sum(r[4] for r in right_results)

    right_results.append([
        "TOTAL",
        total_ongoing_cases,
        total_ongoing_amt,
        total_dormant_cases,
        total_dormant_amt
    ])


        # ------------------------ SHEET 2: Monthly Summary ------------------------
    summary = workbook.add_worksheet("Monthly Summary")

    # ------------------------ FORMATS ------------------------
    title_fmt = workbook.add_format({
        "bold": True,
        "font_size": 14,
        "align": "center",
        "valign": "vcenter",
        "bg_color": "#305496",   # Dark Blue (same as screenshot)
        "font_color": "white"
    })

    section_title_fmt = workbook.add_format({
        "bold": True,
        "font_size": 11,
        "align": "left",
        "valign": "vcenter"
    })

    header_fmt = workbook.add_format({
        "bold": True,
        "bg_color": "#D9D9D9",  # Light grey header (same as screenshot)
        "border": 1,
        "align": "center",
        "valign": "vcenter"
    })

    blue_header_fmt = workbook.add_format({
        "bold": True,
        "bg_color": "#D9E1F2",  # Light blue header block
        "border": 1,
        "align": "center",
        "valign": "vcenter",
        "text_wrap": True
    })

    cell_fmt = workbook.add_format({
        "border": 1,
        "align": "left",
        "valign": "vcenter"
    })

    number_fmt = workbook.add_format({
        "border": 1,
        "align": "right",
        "valign": "vcenter",
        "num_format": "#,##0.00"
    })

    bold_border = workbook.add_format({
        "bold": True,
        "border": 1
    })

    red_fmt = workbook.add_format({
        "border": 1,
        "font_color": "red",
        "align": "right"
    })

    # ------------------------ TITLE ROW ------------------------
    summary.merge_range("A1:L1", "MMR & BIG India as on <DATE>", title_fmt)
    summary.set_row(0, 25)

    # ------------------------ LEFT TABLE ------------------------
    summary.write("A3", "Litigation Overview as on <DATE>", section_title_fmt)

    # Header Row
    summary.write("A5", "", header_fmt)
    summary.write("B5", "No. of Cases", header_fmt)
    summary.write("C5", "Claim Amt (in Rs. Cr.)", header_fmt)

    left_rows = [
        "Supreme Court",
        "High Court",
        "PNGRB",
        "Dist Court (RoU Compensation Cases)",
        "Dist Court (Civil cases)",
        "Magistrate (Criminal cases)",
        "Labour",
        "Decreed Cases",
        "Total Pending cases",
        "(a) Cases filed 'BY'",
        "(b) Cases filed 'AGAINST'",
        "EWPL cases out of total pending cases",
        "PIL cases out of total pending cases",
        "(a) Cases filed by PIL",
        "(b) Cases filed against PIL"
    ]

    r = 6
    for row in right_results:
        st, ocases, oamt, dcases, damt = row
        fmt = bold_border if st == "TOTAL" else cell_fmt

        summary.write(r, 6, st, fmt)
        summary.write(r, 7, ocases, fmt)
        summary.write(r, 8, oamt, number_fmt)
        summary.write(r, 9, dcases, fmt)
        summary.write(r, 10, damt, number_fmt)

        r += 1


    # ------------------------ RIGHT TABLE ------------------------
    summary.merge_range("G3:L3", "Classification of Total Pending cases", section_title_fmt)

    summary.merge_range("G4:I4", "Ongoing litigation\n(likely hearing of cases in)", blue_header_fmt)
    summary.merge_range("J4:K4", "Dormant\n(likely hearing of cases in)", blue_header_fmt)

    summary.write("G5", "State", header_fmt)
    summary.write("H5", "No. of cases", header_fmt)
    summary.write("I5", "Amt involved in cr", header_fmt)
    summary.write("J5", "No. of cases", header_fmt)
    summary.write("K5", "Amt involved in cr", header_fmt)

    state_rows = [
        "Andhra Pradesh",
        "Telangana",
        "Karnataka",
        "Maharashtra",
        "Gujarat",
        "Supreme Court",
        "Regulatory",
        "TOTAL"
    ]

    r = 6
    for state in state_rows:
        is_total = (state == "TOTAL")
        fmt = bold_border if is_total else cell_fmt

        summary.write(r, 6, state, fmt)
        summary.write(r, 7, "", fmt)
        summary.write(r, 8, "", fmt)
        summary.write(r, 9, "", fmt)
        summary.write(r, 10, "", fmt)

        r += 1

    # ------------------------ WIDTHS ------------------------
    summary.set_column("A:A", 45)
    summary.set_column("B:C", 18)
    summary.set_column("G:G", 20)
    summary.set_column("H:K", 18)

 
    writer.close()
    output.seek(0)
    return output
