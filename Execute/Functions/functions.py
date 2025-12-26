from flask import (
    request, session, redirect, url_for, flash,
    jsonify, render_template, send_file
)
from Execute.executesql import get_connection 
from Execute import queries
from download import header_footer, create_table, process_filtered_data, fetch_table_data, TABLES
from Execute.Functions import functions
import io
from reportlab.platypus import SimpleDocTemplate, PageBreak # type: ignore
from reportlab.lib.pagesizes import landscape, A4 # type: ignore
from reportlab.lib.units import inch # type: ignore
from exceldownload import DISPLAY_NAMES , pd , COLUMNS , write_excel

# HELPER FUNCTIONS
def format_column_name(name):
    return name.replace("_", " ").title()

def validate_row(row, required_fields):
    return all(row.get(field) for field in required_fields)

# LOGIN FUNCTION
def login_action():
    username = request.form['username']
    password = request.form['password']

    conn = get_connection()
    if conn is None:
        flash("Database connection failed!", "error")
        return redirect(url_for('routes_bp.login_page'))

    cursor = conn.cursor()
    cursor.execute("SELECT role FROM users WHERE username = ? AND password = ?", (username, password))
    user = cursor.fetchone()
    conn.close()

    if user:
        session['username'] = username
        session['role'] = user[0]
        return redirect(url_for('routes_bp.index'))
    else:
        flash("Invalid username or password", "error")
        return redirect(url_for('routes_bp.login_page'))
# LOAD INDEX DATA
def load_index_data():
    columns = queries.get_table_columns("material_logistics_1")
    data = queries.get_material_logistics_data()
    display_names = {col: col.replace("_", " ").title() for col in columns}
    return columns, data, display_names

# Add this 2 new functions for deleterecordfunctionality
def load_deleted_data():
    """
    Fetches deleted data and prepares column names for display.
    """
    # The queries function returns rows and columns
    data, columns = queries.get_deleted_records_data()
    
    # Generate display names similar to load_index_data
    display_names = {col: col.replace("_", " ").title() for col in columns}
    
    return columns, data, display_names

# RECOVER ROW (Sets del_records = 0)
def recover_row_fn(sr_no):
    if 'username' not in session:
        flash("Session expired or not logged in.", "error")
        return redirect(url_for('routes_bp.login_page'))
    
    try:
        if not sr_no:
            flash("Missing Sr. No for recovery.", "error")
            return redirect(url_for('routes_bp.deleted_records_sheet'))
        
        success, msg = queries.recover_row_by_sr_no(sr_no) 
        
        if success:
            flash(msg, "success")
        else:
            flash(msg, "error")
            
        return redirect(url_for('routes_bp.deleted_records_sheet'))
        
    except Exception as e:
        flash(f"An error occurred during recovery: {str(e)}", "error")
        return redirect(url_for('routes_bp.deleted_records_sheet'))

# SAVE MATERIAL DATA
def save_material_data_fn():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "message": "No data received"}), 400

        success, msg = queries.save_material_data(data)
        return jsonify({"success": success, "message": msg}), (200 if success else 500)
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
# DELETE ROW
def delete_row_fn():
    if 'username' not in session:
        return jsonify({"success": False, "error": "Not logged in"}), 401

    try:
        data = request.get_json()
        sr_no = data.get('sr_no')
        if not sr_no:
            return jsonify({"success": False, "error": "Missing Sr. No"}), 400

        success, msg = queries.delete_row_by_sr_no(sr_no)
        return jsonify({"success": success, "message": msg})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
# LOGOUT
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for('routes_bp.login_page'))

# CASE HISTORY
# def case_history():
#     case_no = request.args.get('case_no')
#     if not case_no:
#         return "Case number not provided", 400

#     # Fetch history records instead of full record
#     record_data, columns = queries.get_case_history(case_no)
#     return render_template('case_history.html', case_no=case_no, record_data=record_data, columns=columns)


def update_case_note_in_db():
    if 'username' not in session:
        return jsonify({"success": False, "message": "Not logged in"}), 401

    data = request.get_json()
    case_no = data.get('case_no')
    note = data.get('note', '')

    if not case_no:
        return jsonify({"success": False, "message": "Case No missing"}), 400

    try:
        success, msg = queries.update_case_no_note_in_db(case_no, note)
        return jsonify({"success": success, "message": msg})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
# FETCH CASE NOTES
def fetch_case_notes():
    conn = get_connection()
    if not conn:
        return jsonify({})

    cursor = conn.cursor()
    try:
        cursor.execute("SELECT case_no, case_no_note FROM material_logistics_1")
        rows = cursor.fetchall()
        notes_dict = {row.case_no: row.case_no_note for row in rows if row.case_no_note}
        return jsonify(notes_dict)
    except Exception as e:
        print("❌ Error fetching case notes:", e)
        return jsonify({})
    finally:
        conn.close()
# DOWNLOAD ALL REPORTS (PDF)
def download_all_reports():
    try:
        data = request.get_json()
        selected_columns = data.get("selected_columns", [])

        pdf_buffer = generate_pdf(selected_columns=selected_columns)

        return send_file(
            pdf_buffer,
            as_attachment=True,
            download_name="Litigation_Master_Sheet_Report.pdf",
            mimetype="application/pdf"
        )
    except Exception as e:
        print(f"Error generating PDF: {e}")
        return f"Error generating PDF: {str(e)}", 500
# DOWNLOAD FILTERED REPORT (PDF)
def download_filtered_pdf():
    """Download PDF with filtered data from frontend"""
    try:
        data = request.get_json()
        filtered_data = data.get('filtered_data', [])
        selected_columns = data.get("selected_columns", [])


        if not filtered_data:
            return jsonify({"success": False, "message": "No data to download"}), 400

        pdf_buffer = generate_pdf(filtered_data=filtered_data, selected_columns=selected_columns)

        return send_file(
            pdf_buffer,
            as_attachment=True,
            download_name="Litigation_Master_Sheet_Filtered.pdf",
            mimetype="application/pdf"
        )
    except Exception as e:
        print(f"Error generating filtered PDF: {e}")
        return jsonify({"success": False, "message": str(e)}), 500
# GENERATE PDF LOGIC
def generate_pdf(filtered_data=None, selected_columns=None):
    buffer = io.BytesIO()
    elements = []
    max_table_width = 0

    selected_columns = selected_columns or []   # Ensure not None

    for table_name, title, columns in TABLES:

        # 🔥 1️⃣ Filter columns based on selected columns
        if selected_columns:
            filtered_cols = [col for col in columns if col[0] in selected_columns]
        else:
            filtered_cols = columns   # No filter → all columns

        column_names = [col[0] for col in filtered_cols]

        # 🔥 2️⃣ Get row data (filtered table or full table)
        rows = (
            process_filtered_data(filtered_data, column_names)
            if filtered_data else
            fetch_table_data(table_name, column_names, None)
        )

        # 🔥 3️⃣ Create PDF table using filtered columns
        table_elements, table_width = create_table(title, filtered_cols, rows)

        elements.extend(table_elements)
        elements.append(PageBreak())

        max_table_width = max(max_table_width, table_width)

    # Remove unnecessary last page break
    if elements and isinstance(elements[-1], PageBreak):
        elements.pop()

    base_height = landscape(A4)[1]
    dynamic_page_size = (
        max(max_table_width + inch, landscape(A4)[0]),
        base_height
    )

    doc = SimpleDocTemplate(
        buffer,
        pagesize=dynamic_page_size,
        leftMargin=inch / 2,
        rightMargin=inch / 2,
        topMargin=inch / 2,
        bottomMargin=inch / 2
    )

    doc.build(elements, onFirstPage=header_footer, onLaterPages=header_footer)
    buffer.seek(0)
    return buffer

def download_excel():
    """Download full Excel with all rows"""
    try:
        rows = fetch_table_data()
        if not rows:
            return jsonify({"error": "No data found"}), 404

        df = pd.DataFrame(rows, columns=DISPLAY_NAMES)

        # Convert numeric columns
        indian_comma_cols = [
            "Financial Claim (INR)",
            "Amount Decreed by Court (INR)",
            "Amount Claimed by PIL (INR)",
            "Amount Deposited with Court (INR)"
        ]
        for col in indian_comma_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        output = write_excel(df, sheet_name="Litigation Master Sheet")
        return send_file(
            output,
            as_attachment=True,
            download_name="Litigation_Master_Sheet.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    except Exception as e:
        print(f"❌ Error generating Excel: {e}")
        return jsonify({"error": str(e)}), 500

def download_filtered_excel():
    """Download Excel with frontend filtered data"""
    try:
        data = request.get_json()
        filtered_data = data.get("filtered_data", [])
        selected_columns = data.get("selected_columns", [])

        if not filtered_data:
            return jsonify({"error": "No filtered data provided"}), 400

        # 1️⃣ Filter COLUMNS based on selected columns
        if selected_columns:
            filtered_cols = [col for col in COLUMNS if col[0] in selected_columns]
        else:
            filtered_cols = COLUMNS   # No filter → use all columns

        # 2️⃣ Extract only required INTERNAL column keys
        COLUMN_KEYS = [c[0] for c in filtered_cols]

        # 3️⃣ Extract only required DISPLAY NAMES
        DISPLAY_NAMES_FILTERED = [c[1] for c in filtered_cols]

        # 4️⃣ Build rows using selected column order
        rows = []
        for row_dict in filtered_data:
            rows.append([row_dict.get(col, "") for col in COLUMN_KEYS])

        # 5️⃣ Create DataFrame using filtered column names
        df = pd.DataFrame(rows, columns=DISPLAY_NAMES_FILTERED)

        # 6️⃣ Export filtered Excel
        output = write_excel(df, sheet_name="Filtered Data")
        return send_file(
            output,
            as_attachment=True,
            download_name="Litigation_Master_Sheet_Filtered.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    except Exception as e:
        print(f"❌ Error generating filtered Excel: {e}")
        return jsonify({"error": str(e)}), 500

#deletedFunctionlity functions
def deleted_records_sheet():
    if 'username' not in session:
        flash("Please log in first!", "error")
        return redirect(url_for('routes_bp.login_page'))

    username = session.get('username', 'User')

    # CRITICAL FIX: The loading logic from load_deleted_data is correctly called here:
    data, columns = queries.get_deleted_records_data()
    display_names = {col: col.replace("_", " ").title() for col in columns}

    return render_template(
        'deleted_records.html',
        columns=columns,
        data=data,
        display_names=display_names,
        username=username
    )

def soft_delete_record(sr_no):
    if 'username' not in session:
        flash("Please log in first!", "error")
        return redirect(url_for('routes_bp.login_page'))

    success, msg = queries.delete_row_by_sr_no(sr_no)

    if success:
        flash(msg, "success")
    else:
        flash(msg, "error")

    return redirect(url_for('routes_bp.index'))

def recover_record(sr_no):
    if 'username' not in session:
        flash("Please log in first!", "error")
        return redirect(url_for('routes_bp.login_page'))

    success, msg = queries.recover_row_by_sr_no(sr_no)

    if success:
        flash(msg, "success")
    else:
        flash(msg, "error")

    return redirect(url_for('routes_bp.deleted_records_sheet'))

def case_history():
    case_no = request.args.get('case_no')
    print(f"🔍 case_history called with case_no: {case_no}")
    
    if not case_no:
        return "Case number not provided", 400

    # Fetch history records
    record_data, columns = queries.get_case_history(case_no)
    
    print(f"✅ Retrieved {len(record_data)} records")
    print(f"   Columns: {columns}")
    print(f"   Data: {record_data}")
    
    return render_template(
        'case_history.html', 
        case_no=case_no, 
        record_data=record_data, 
        columns=columns
    )



def update_generic_note_in_db():
    data = request.get_json()
    row_id = data.get("row_id")
    column_name = data.get("column_name")
    note = data.get("note")

    queries.insert_or_update_generic_note(row_id, column_name, note)
    return jsonify({"status": "success"})

def fetch_all_column_notes():
    notes = queries.load_all_column_notes()
    return jsonify(notes)
    conn = get_connection()
    if not conn:
        return jsonify({})

    cursor = conn.cursor()
    try:
        # Use a dedicated query function to fetch notes
        notes = queries.fetch_all_column_notes()
        return jsonify(notes)
    except Exception as e:
        print("❌ Error fetching all column notes:", e)
        return jsonify({})
    finally:
        cursor.close()
        conn.close()

