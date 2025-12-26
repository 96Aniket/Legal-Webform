from flask import Blueprint, render_template, send_file
from Execute.executesql import get_connection
import io
from reportlab.platypus import ( # type: ignore
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
)
from reportlab.lib.pagesizes import landscape, A4 # type: ignore
from reportlab.lib import colors # type: ignore
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle # type: ignore
from reportlab.lib.units import inch # type: ignore
from babel.numbers import format_currency # type: ignore
from flask import Blueprint, render_template, send_file, request, jsonify
from Execute.Functions import functions
 
 
 
 
 
download_bp = Blueprint('download_bp', __name__)
 
# ✅ TABLE DEFINITION — Litigation Master Sheet
TABLES = [
    (
        "material_logistics_1",
        "Litigation Master Sheet Report",
        [
            ("sr_no", "Sr. No", 35),
            ("company", "Company", 80),
            ("by_and_against", "By & Against", 70),
            ("state", "State", 60),
            ("court", "Court", 70),
            ("classification", "Classification", 70),
            ("sub_classification", "Sub-Classification", 80),
            ("risk_category", "Risk Category", 70),
            ("active_dormant_cases", "Active / Dormant Cases", 90),
            ("open_close", "Open / Close", 70),
            ("stage_of_case", "Stage of Case", 80),
            ("lms_unique_no", "LMS Unique No.", 70),
            ("files_uploaded_in_dms", "Files Uploaded in DMS", 90),
            ("case_no", "Case No.", 70),
            ("name_of_petitioner", "Name of Petitioner", 90),
            ("name_of_respondent", "Name of Respondent", 90),
            ("place_of_suit_forum", "Place of Suit / Forum", 90),
            ("district", "District", 70),
            ("financial_claim_inr", "Financial Claim (INR)", 80),
            ("amt_decreed_by_court_inr", "Amount Decreed by Court (INR)", 90),
            ("amt_claimed_by_pil_inr", "Amount Claimed by PIL (INR)", 90),
            ("amt_deposited_with_court_inr", "Amount Deposited with Court (INR)", 100),
            ("ca_award", "CA Award", 70),
            ("brief_summary_of_facts", "Brief Summary of Facts", 375),
            ("current_status", "Current Status", 70),
            ("last_hearing_date", "Last Hearing Date", 80),
            ("details_of_proceeding_on_lhd", "Details of Proceeding on Last Hearing Date", 130),
            ("next_date_of_hearing", "Next Date of Hearing", 80),
            ("plaint_petition", "Plaint / Petition", 375),
            ("reply_counter", "Reply / Counter", 90),
            ("disposed", "Disposed", 60),
            ("responsibility", "Responsibility", 80),
            ("case_cnr_number", "Case CNR Number", 90),
            # Removed: financial_claim_impact
            # Removed: amt_decreed_backup
            ("remarks", "Remarks", 100),
            ("advocates", "Advocates", 90),
            ("letter_of_engagement", "Letter of Engagement", 90),
            ("due_diligence_report", "Due Diligence Report", 90),
            ("dd_due_dates", "Due Diligence Due Dates", 90),
            # Removed: share_point
            # Removed: amount_deposited
            # Removed: rs_cr
            # Removed: hardcopy_availability_hc_docs
        ]
    )
]
 
# -------------------- Styles --------------------
styles = getSampleStyleSheet()
 
title_style = ParagraphStyle(
    'TitleStyle',
    parent=styles['Title'],
    fontName='Helvetica-Bold',
    fontSize=16,
    leading=20,
    alignment=1,
    spaceAfter=12,
    textColor=colors.HexColor("#2c3e50")
)
 
table_header_style = ParagraphStyle(
    'TableHeader',
    fontName='Helvetica-Bold',
    fontSize=9,
    alignment=1,
    textColor=colors.black,
    leading=11,
)
 
table_cell_style = ParagraphStyle(
    'TableCell',
    fontName='Helvetica',
    fontSize=8,
    alignment=0,
    leading=10,
)
 
# -------------------- PDF Header/Footer --------------------
def header_footer(canvas, doc):
    canvas.saveState()
    width, height = doc.pagesize
    canvas.setFont('Helvetica', 8)
    canvas.drawRightString(width - inch, 0.55 * inch, f"Page {doc.page}")
    canvas.restoreState()
 
def create_paragraph(text, style):
    return Paragraph(str(text) if text is not None else "", style)
 
# -------------------- Database Fetch --------------------
def fetch_table_data(table_name, column_names, n_reciptno):
 
    conn = get_connection()
    cursor = conn.cursor()
    col_list = ", ".join(f"[{col}]" for col in column_names)
    query = f"SELECT {col_list} FROM {table_name}"
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
 
    # Columns needing Indian format
    indian_format_columns = {
        "financial_claim_inr",
        "amt_decreed_by_court_inr",
        "amt_claimed_by_pil_inr",
        "amt_deposited_with_court_inr"
    }
 
    formatted_rows = []
    for row in rows:
        formatted_row = []
        for col_name, value in zip(column_names, row):
 
            # Apply Indian currency formatting
            if col_name in indian_format_columns and value is not None:
                try:
                    formatted_value = format_currency(value, "INR", locale="en_IN").replace("₹", "").strip()
                    formatted_value = formatted_value.split(".")[0]  # remove decimals
                    formatted_row.append(formatted_value)
                except Exception:
                    formatted_row.append(value)
            else:
                formatted_row.append(value)
 
        formatted_rows.append(formatted_row)
 
    return formatted_rows
 
 
# -------------------- Process Filtered Data --------------------
def process_filtered_data(filtered_data, column_names):
    """Convert filtered data from frontend to table format"""
 
    indian_format_columns = {
        "financial_claim_inr",
        "amt_decreed_by_court_inr",
        "amt_claimed_by_pil_inr",
        "amt_deposited_with_court_inr"
    }
 
    formatted_rows = []
    for row_dict in filtered_data:
        formatted_row = []
 
        for col_name in column_names:
            value = row_dict.get(col_name, "")
 
            # Apply formatting for specific INR columns
            if col_name in indian_format_columns and value:
                try:
                    clean_value = str(value).replace(",", "")
                    if clean_value:
                        numeric_value = float(clean_value)
 
                        formatted_value = format_currency(numeric_value, "INR", locale="en_IN").replace("₹", "").strip()
                        formatted_value = formatted_value.split(".")[0]  # remove decimals
                        formatted_row.append(formatted_value)
                    else:
                        formatted_row.append("")
                except Exception:
                    formatted_row.append(value)
 
            else:
                formatted_row.append(value if value else "")
 
        formatted_rows.append(formatted_row)
 
    return formatted_rows
 
 
# -------------------- PDF Table Builder --------------------
def create_table(title, columns, rows):
    # ✅ Define column color groups
    light_green_cols = {
        "company", "by_and_against", "state", "court",
        "classification", "sub_classification", "risk_category",
        "active_dormant_cases", "open_close", "stage_of_case",
        "date_of_filing_of_case", "date_of_disposal_of_case",
        "qtly_compliance_report"
    }
 
    light_purple_cols = {
        "lms_unique_no", "files_uploaded_in_dms"
    }
 
    light_yellow_cols = {
        "case_no", "name_of_petitioner", "name_of_respondent",
        "place_of_suit_forum", "district", "financial_claim_inr",
        "amt_decreed_by_court_inr", "amt_claimed_by_pil_inr",
        "amt_deposited_with_court_inr", "ca_award",
        "brief_summary_of_facts", "current_status",
        "last_hearing_date", "details_of_proceeding_on_lhd",
        "next_date_of_hearing", "plaint_petition", "reply_counter",
        "disposed", "responsibility", "case_cnr_number"
    }
 
    # ✅ Prepare table data
    headers = [create_paragraph(col[1], table_header_style) for col in columns]
    col_widths = [col[2] for col in columns]
 
    data = [headers]
    for row in rows:
        data.append([create_paragraph(cell, table_cell_style) for cell in row])
 
    # ✅ Create table
    table = Table(data, colWidths=col_widths, repeatRows=1)
    table_style = TableStyle([
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),  # header text color
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.black),
    ])
 
    # ✅ Apply background color for each header column
    for idx, (col_name, _, _) in enumerate(columns):
        if col_name in light_green_cols:
            bg_color = colors.HexColor("#C6E0B4")  # light green
        elif col_name in light_purple_cols:
            bg_color = colors.HexColor("#9BC2E6")  # light purple
        elif col_name in light_yellow_cols:
            bg_color = colors.HexColor("#FFD966")  # light yellow
        else:
            bg_color = colors.HexColor("#FCE4D6")  # light orange (default)
 
        # Apply only background (text already black)
        table_style.add('BACKGROUND', (idx, 0), (idx, 0), bg_color)
 
    table.setStyle(table_style)
 
    total_table_width = sum(col_widths)
    return [
        Paragraph(title, title_style),
        Spacer(1, 6),
        table,
        Spacer(1, 12),
    ], total_table_width
 
 