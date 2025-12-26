from Execute.executesql import get_connection
from datetime import datetime
import traceback

def get_table_columns(table_name):
    conn = get_connection()
    if not conn:
        return []
    cursor = conn.cursor()
    cursor.execute(f"""
        SELECT COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_NAME = '{table_name}'
        ORDER BY ORDINAL_POSITION
    """)
    columns = [row[0] for row in cursor.fetchall()]
    conn.close()
    return columns

# Add this line for deleterecordfunctionality
def get_material_logistics_data():
    conn = get_connection()
    if not conn:
        return []
    cursor = conn.cursor()
    cursor.execute("""
        SELECT TOP 1000 * FROM material_logistics_1 
        WHERE del_records = 0 -- <<< Only show active records
        ORDER BY sr_no ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows



def save_material_data(data):
    conn = get_connection()
    if not conn:
        return False, "Database connection failed."
    cursor = conn.cursor()
    try:
        # Define the columns we work with
        insert_columns = [
            "company", "by_and_against", "state", "court",
            "classification", "sub_classification", "risk_category",
            "active_dormant_cases", "open_close", "stage_of_case",
            "lms_unique_no", "files_uploaded_in_dms", "case_no",
            "name_of_petitioner", "name_of_respondent", "place_of_suit_forum",
            "district", "financial_claim_inr", "amt_decreed_by_court_inr",
            "amt_claimed_by_pil_inr", "amt_deposited_with_court_inr",
            "ca_award", "brief_summary_of_facts", "current_status",
            "last_hearing_date", "details_of_proceeding_on_lhd",
            "next_date_of_hearing", "plaint_petition", "reply_counter",
            "disposed", "responsibility", "case_cnr_number",
            "remarks", "advocates", "letter_of_engagement",
            "due_diligence_report", "dd_due_dates", "case_no_note"
        ]
 
        # =========================================================================
        # 🔥 PRESERVE DELETED RECORDS
        # =========================================================================
        cols_select_str = ", ".join(insert_columns)
        cursor.execute(f"SELECT {cols_select_str} FROM material_logistics_1 WHERE del_records = 1")
        preserved_deleted_rows = cursor.fetchall()
        print(f"🛡️ Preserving {len(preserved_deleted_rows)} deleted records before truncate.")
 
        # =========================================================================
        # GET OLD DATA FOR HISTORY COMPARISON
        # =========================================================================
        cursor.execute("""
            SELECT sr_no, case_no, last_hearing_date, next_date_of_hearing, 
                   court, state, district, sub_classification
            FROM material_logistics_1 
            WHERE del_records = 0 AND case_no IS NOT NULL AND case_no != ''
        """)
        old_data_rows = cursor.fetchall()
        old_data_dict = {}
        for row in old_data_rows:
            sr_no, case_no, last_hearing_date, next_date_of_hearing, court, state, district, sub_classification = row
            old_data_dict[case_no] = {
                'sr_no': sr_no,
                'last_hearing_date': last_hearing_date,
                'next_date_of_hearing': next_date_of_hearing,
                'court': court or "",
                'state': state or "",
                'district': district or "",
                'sub_classification': sub_classification or ""
            }
 
        # =========================================================================
        # TRUNCATE TABLE
        # =========================================================================
        cursor.execute("TRUNCATE TABLE material_logistics_1")
        print("✅ Table truncated")
 
        # =========================================================================
        # PREPARE INSERT QUERY FOR ACTIVE DATA
        # =========================================================================
        placeholders = ", ".join(["?"] * len(insert_columns))
        insert_query = f"INSERT INTO material_logistics_1 ({', '.join(insert_columns)}) VALUES ({placeholders})"
 
        date_columns = {"last_hearing_date", "next_date_of_hearing", "dd_due_dates"}
        decimal_columns = {
            "financial_claim_inr", "amt_decreed_by_court_inr",
            "amt_claimed_by_pil_inr", "amt_deposited_with_court_inr"
        }
 
        # =========================================================================
        # PROCESS AND INSERT EACH NEW ACTIVE RECORD
        # =========================================================================
        for row in data:
            case_no = row.get('case_no', '').strip()
            
            # Prepare clean values for insert
            clean_values = []
            for col in insert_columns:
                val = row.get(col)
                if val is None or str(val).strip() == "" or str(val).strip() == "-":
                    clean_values.append(None)
                    continue
                if col in date_columns:
                    parsed_date = None
                    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y"):
                        try:
                            parsed_date = datetime.strptime(str(val).strip(), fmt).date()
                            break
                        except Exception:
                            continue
                    clean_values.append(parsed_date)
                    continue
                if col in decimal_columns:
                    try:
                        clean_values.append(float(str(val).replace(",", "").strip()))
                    except Exception:
                        clean_values.append(None)
                    continue
                clean_values.append(str(val).strip())
            
            # Insert the new record
            cursor.execute(insert_query, clean_values)
            
            # =========================================================================
            # 🔥 HISTORY LOGIC: Check if this case_no had different values before
            # =========================================================================
            if case_no and case_no in old_data_dict:
                old_record = old_data_dict[case_no]
                
                # Get new values from current row
                new_last_hearing = row.get('last_hearing_date', '').strip()
                new_next_hearing = row.get('next_date_of_hearing', '').strip()
                new_court = row.get('court', '').strip()
                new_state = row.get('state', '').strip()
                new_district = row.get('district', '').strip()
                new_sub_classification = row.get('sub_classification', '').strip()
                
                # Convert dates for comparison
                old_last_hearing_str = str(old_record['last_hearing_date']) if old_record['last_hearing_date'] else ""
                old_next_hearing_str = str(old_record['next_date_of_hearing']) if old_record['next_date_of_hearing'] else ""
                
                # Check if ANY of the tracked fields changed
                has_changes = (
                    new_last_hearing != old_last_hearing_str or
                    new_next_hearing != old_next_hearing_str or
                    new_court != old_record['court'] or
                    new_state != old_record['state'] or
                    new_district != old_record['district'] or
                    new_sub_classification != old_record['sub_classification']
                )
                
                # If there are changes, save OLD values to history
                if has_changes:
                    judge_value = f"{old_record['court']}, {old_record['state']}, {old_record['district']}".strip(", ")
                    
                    cursor.execute("""
                        INSERT INTO History (case_no, BusinessOnDate, HearingDate, Judge, PurposeOfHearing)
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        case_no,
                        old_record['last_hearing_date'],
                        old_record['next_date_of_hearing'],
                        judge_value,
                        old_record['sub_classification']
                    ))
                    print(f"📝 Saved history for case: {case_no}")
 
        # =========================================================================
        # 🔥 RESTORE DELETED RECORDS
        # =========================================================================
        if preserved_deleted_rows:
            restore_placeholders = ", ".join(["?"] * len(insert_columns))
            restore_query = f"""
                INSERT INTO material_logistics_1 ({cols_select_str}, del_records) 
                VALUES ({restore_placeholders}, 1)
            """
            cursor.executemany(restore_query, preserved_deleted_rows)
            print(f"✅ Restored {len(preserved_deleted_rows)} deleted records successfully.")
 
        conn.commit()
        conn.close()
        return True, "Data saved successfully!"
 
    except Exception as e:
        conn.rollback()
        conn.close()
        print("❌ SQL Error:", e)
        traceback.print_exc()
        return False, str(e)
    

# Add this line for deleterecordfunctionality
def delete_row_by_sr_no(sr_no):
    """Soft-deletes a record by setting del_records = 1."""
    conn = get_connection()
    if not conn:
        return False, "Database connection failed."
    
    cursor = conn.cursor()
    try:
        sr_no_int = int(sr_no)
        # Soft Delete: Set the flag to 1
        cursor.execute("UPDATE material_logistics_1 SET del_records = 1 WHERE sr_no = ?", (sr_no_int,))
        conn.commit()
        
        if cursor.rowcount > 0:
            return True, f"Record {sr_no} soft-deleted successfully!"
        else:
            return False, "Record not found."
            
    except Exception as e:
        conn.rollback()
        print("❌ SQL Error (Soft Delete):", e)
        return False, str(e)
    finally:
        conn.close()
        

 # Add this 2 new functions for deleterecordfunctionality       
def recover_row_by_sr_no(sr_no):
    """Recovers a record by setting del_records = 0."""
    conn = get_connection()
    if not conn:
        return False, "Database connection failed."
    
    cursor = conn.cursor()
    try:
        sr_no_int = int(sr_no)
        # Recovery: Set the flag back to 0
        cursor.execute("UPDATE material_logistics_1 SET del_records = 0 WHERE sr_no = ?", (sr_no_int,))
        conn.commit()
        
        if cursor.rowcount > 0:
            return True, f"Record {sr_no} recovered successfully!"
        else:
            return False, "Record not found."
            
    except Exception as e:
        conn.rollback()
        print("❌ SQL Error (Recover):", e)
        return False, str(e)
    finally:
        conn.close()

def get_deleted_records_data():
    """Fetches all records where del_records = 1."""
    conn = get_connection()
    if not conn:
        return [], []
    cursor = conn.cursor()
    
    try:
        # Fetch Deleted: Filter for the flag = 1
        cursor.execute("""
            SELECT * FROM material_logistics_1 
            WHERE del_records = 1 
            ORDER BY sr_no ASC
        """)
        
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        return rows, columns
    
    except Exception as e:
        print("❌ Error fetching deleted records:", e)
        return [], []
    finally:
        conn.close()


             
def get_case_full_record(case_no):
    """
    Fetch the complete record for a given case_no from material_logistics_1.
    Returns both data and column names.
    """
    conn = get_connection()
    if not conn:
        return [], []
 
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM material_logistics_1 WHERE case_no = ?", (case_no,))
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        conn.close()
        return rows, columns
    except Exception as e:
        print("❌ Error fetching full case record:", e)
        conn.close()
        return [], []

def update_case_no_note_in_db(case_no, note):
    """
    Update the case_no_note column permanently in the database for a given case_no.
    """
    conn = get_connection()
    if not conn:
        return False, "Database connection failed."

    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE material_logistics_1
            SET case_no_note = ?
            WHERE case_no = ?
        """, (note, case_no))
        conn.commit()

        if cursor.rowcount > 0:
            return True, "Note saved successfully!"
        else:
            return False, "Case No not found."
    except Exception as e:
        conn.rollback()
        print("❌ SQL Error (update_case_no_note_in_db):", e)
        return False, str(e)
    finally:
        conn.close()



def save_to_history(sr_no):
    """
    Fetch the OLD record and save it to History table before updating.
    Maps: last_hearing_date → BusinessOnDate
          next_date_of_hearing → HearingDate
          court + state + district → Judge
          sub_classification → PurposeOfHearing
    """
    conn = get_connection()
    if not conn:
        return False, "Database connection failed."
    
    cursor = conn.cursor()
    try:
        # Fetch OLD values before update
        cursor.execute("""
            SELECT case_no, last_hearing_date, next_date_of_hearing, 
                   court, state, district, sub_classification
            FROM material_logistics_1
            WHERE sr_no = ?
        """, (sr_no,))
        
        old_record = cursor.fetchone()
        
        if not old_record:
            return False, "Record not found."
        
        # Extract old values
        case_no = old_record[0]
        business_on_date = old_record[1]  # last_hearing_date
        hearing_date = old_record[2]      # next_date_of_hearing
        court = old_record[3] or ""
        state = old_record[4] or ""
        district = old_record[5] or ""
        purpose_of_hearing = old_record[6]  # sub_classification
        
        # Combine court, state, district for Judge column
        judge_value = f"{court}, {state}, {district}".strip(", ")
        
        # Insert OLD values into History table
        cursor.execute("""
            INSERT INTO History (case_no, BusinessOnDate, HearingDate, Judge, PurposeOfHearing)
            VALUES (?, ?, ?, ?, ?)
        """, (case_no, business_on_date, hearing_date, judge_value, purpose_of_hearing))
        
        conn.commit()
        return True, "History saved successfully."
        
    except Exception as e:
        conn.rollback()
        print("❌ Error saving to history:", e)
        return False, str(e)
    finally:
        conn.close()



def get_case_history(case_no):
    """
    Fetch all history records for a given case_no from History table.
    Returns both data and column names.
    """
    conn = get_connection()
    if not conn:
        return [], []
    
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT Judge, BusinessOnDate, HearingDate, PurposeOfHearing 
            FROM History 
            WHERE case_no = ?
            ORDER BY id DESC
        """, (case_no,))
        
        rows = cursor.fetchall()
        columns = ['Judge', 'BusinessOnDate', 'HearingDate', 'PurposeOfHearing']
        
        print(f"🔍 Fetched {len(rows)} history records for case_no: {case_no}")
        
        return rows, columns
    except Exception as e:
        print("❌ Error fetching case history:", e)
        return [], []
    finally:
        conn.close()




def update_generic_note_in_db(row_id, column_name, note):
    """
    Upsert into case_cell_notes by row_id + column_name.
    Returns (True, msg) or (False, error_msg)
    """
    conn = get_connection()
    if not conn:
        return False, "DB connection failed"

    cursor = conn.cursor()
    try:
        # Use MERGE if supported, otherwise try UPDATE then INSERT
        # MERGE syntax for SQL Server:
        cursor.execute("""
            MERGE case_cell_notes AS target
            USING (SELECT ? AS row_id, ? AS column_name) AS src
            ON target.row_id = src.row_id AND target.column_name = src.column_name
            WHEN MATCHED THEN
              UPDATE SET note = ?, updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
              INSERT (row_id, column_name, note, created_at, updated_at)
              VALUES (?, ?, ?, SYSUTCDATETIME(), SYSUTCDATETIME());
        """, (int(row_id), column_name, note, int(row_id), column_name, note))

        conn.commit()
        return True, "Note saved"
    except Exception as e:
        conn.rollback()
        print("❌ SQL Error (update_generic_note_in_db):", e)
        traceback.print_exc()
        try:
            # Fallback: try update then insert (some servers may restrict MERGE)
            cursor.execute("UPDATE case_cell_notes SET note = ?, updated_at = SYSUTCDATETIME() WHERE row_id = ? AND column_name = ?", (note, int(row_id), column_name))
            if cursor.rowcount == 0:
                cursor.execute("INSERT INTO case_cell_notes (row_id, column_name, note, created_at, updated_at) VALUES (?, ?, ?, SYSUTCDATETIME(), SYSUTCDATETIME())", (int(row_id), column_name, note))
            conn.commit()
            return True, "Note saved (fallback)"
        except Exception as e2:
            conn.rollback()
            print("❌ Fallback SQL Error:", e2)
            return False, str(e2)
    finally:
        cursor.close()
        conn.close()

def fetch_all_column_notes():
    """
    Return notes in shape:
      { "<row_id>": { "<column_name>": "<note>", ...}, ... }
    """
    conn = get_connection()
    if not conn:
        return {}

    cursor = conn.cursor()
    try:
        cursor.execute("SELECT row_id, column_name, note FROM case_cell_notes")
        rows = cursor.fetchall()
        notes = {}
        # row access depends on driver; using attribute access if available else indexing
        for r in rows:
            # r might be a tuple or object; handle both
            try:
                rid = r.row_id
                col = r.column_name
                n = r.note
            except Exception:
                rid = r[0]
                col = r[1]
                n = r[2]

            rid_s = str(rid)
            if rid_s not in notes:
                notes[rid_s] = {}
            notes[rid_s][col] = n
        return notes
    except Exception as e:
        print("❌ SQL Error (fetch_all_column_notes):", e)
        return {}
    finally:
        cursor.close()
        conn.close()

def insert_or_update_generic_note(row_id, column_name, note):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        IF EXISTS (SELECT 1 FROM case_cell_notes 
                   WHERE row_id = ? AND column_name = ?)
        BEGIN
            UPDATE case_cell_notes
            SET note = ?, updated_at = GETDATE()
            WHERE row_id = ? AND column_name = ?
        END
        ELSE
        BEGIN
            INSERT INTO case_cell_notes (row_id, column_name, note, created_at)
            VALUES (?, ?, ?, GETDATE())
        END
    """, (row_id, column_name, note, row_id, column_name,
          row_id, column_name, note))

    conn.commit()
    conn.close()

def load_all_column_notes():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT row_id, column_name, note, created_at FROM case_cell_notes")
    rows = cursor.fetchall()

    notes = {}

    for r in rows:
        try:
            rid = str(r.row_id)
            col = r.column_name
            note = r.note
            created = r.created_at
        except:
            rid = str(r[0])
            col = r[1]
            note = r[2]
            created = r[3]

        if rid not in notes:
            notes[rid] = {}

        notes[rid][col] = {
            "note": note,
            "created_at": created.strftime("%Y-%m-%d %H:%M:%S") if created else ""
        }

    conn.close()
    return notes


