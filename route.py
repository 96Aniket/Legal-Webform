from flask import Blueprint, render_template, session, redirect, url_for, flash, jsonify
from Execute.Functions import functions
from Execute.executesql import get_connection

routes_bp = Blueprint('routes_bp', __name__)
# BASIC ROUTES
@routes_bp.route('/')
@routes_bp.route('/login', methods=['GET'])
def login_page():
    return render_template('login.html')

@routes_bp.route('/index')
def index():
    if 'username' not in session:
        flash("Please log in first!", "error")
        return redirect(url_for('routes_bp.login_page'))

    username = session.get('username', 'User')
    role = session.get('role', 'viewer')

    columns, data, display_names = functions.load_index_data()
    editable_columns = []

    return render_template(
        "index.html",
        columns=columns,
        data=data,
        role=role,
        editable_columns=editable_columns,
        display_names=display_names,
        username=username
    )
# ADD FUNCTIONS AS ROUTES
routes_bp.add_url_rule('/login', view_func=functions.login_action, methods=['POST'])
routes_bp.add_url_rule('/save_material_data', view_func=functions.save_material_data_fn, methods=['POST'])

routes_bp.add_url_rule('/delete_row', view_func=functions.delete_row_fn, methods=['POST'])
routes_bp.add_url_rule('/logout', view_func=functions.logout, methods=['GET'])
routes_bp.add_url_rule('/case_history', view_func=functions.case_history, methods=['GET'])
routes_bp.add_url_rule('/update_case_note', view_func=functions.update_case_note_in_db, methods=['POST'])
routes_bp.add_url_rule('/get_case_notes', view_func=functions.fetch_case_notes, methods=['GET'])
routes_bp.add_url_rule('/download_all_reports', view_func=functions.download_all_reports, methods=['GET'])
routes_bp.add_url_rule('/download_filtered_pdf', view_func=functions.download_filtered_pdf, methods=['POST'])
routes_bp.add_url_rule('/download_excel', view_func=functions.download_excel, methods=['GET'])
routes_bp.add_url_rule('/download_filtered_excel', view_func=functions.download_filtered_excel, methods=['POST'])
#These 3 new Routes added for deletefunctionality.
routes_bp.add_url_rule('/deleted_records',view_func=functions.deleted_records_sheet,methods=['GET'])
routes_bp.add_url_rule('/soft_delete/<int:sr_no>',view_func=functions.soft_delete_record,methods=['POST'])
routes_bp.add_url_rule('/recover_record/<int:sr_no>',view_func=functions.recover_record,methods=['POST'])


# in route.py (or wherever you register routes)
routes_bp.add_url_rule('/update_generic_note', view_func=functions.update_generic_note_in_db, methods=['POST'])
routes_bp.add_url_rule('/get_all_column_notes', view_func=functions.fetch_all_column_notes, methods=['GET'])


