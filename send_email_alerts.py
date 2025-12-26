import pyodbc # type: ignore
import pandas as pd # type: ignore
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from email.mime.text import MIMEText
from datetime import datetime, date
from email.utils import formataddr
 
# ---------------------- DATABASE CONFIG ----------------------
DB_CONFIG = {
    "server": r"DESKTOP-PE7348D\SQLEXPRESS",
    "database": "Material",
    "username": "sa",
    "password": "Anu@96",
    "driver": "ODBC Driver 17 for SQL Server"
}
 
# ---------------------- EMAIL CONFIG ----------------------
SENDER_EMAIL = "rpa.supportpil@pipelineinfra.com"
SENDER_NAME = "Legal Team"
 
RECEIVER_EMAILS = ["aditya.budkewar@kosqu.com"]
CC_EMAILS = ["aniket.supekar@kosqu.com"]
 
SMTP_SERVER = "172.16.10.20"
SMTP_PORT = 25
 
# ---------------------- PATH CONFIG ----------------------
EXPORT_DIR = r"D:\Case_Reports"
 
# ---------------------- SQL QUERY ----------------------
QUERY = """
SELECT case_no, next_date_of_hearing, sub_classification, open_close, state, district, court, company, name_of_petitioner, responsibility
FROM material_logistics_1
"""
 
# -------------------------------------------------------
def fetch_cases():
    """Fetch all cases from database."""
    try:
        conn_str = (
            f"DRIVER={{{DB_CONFIG['driver']}}};"
            f"SERVER={DB_CONFIG['server']};"
            f"DATABASE={DB_CONFIG['database']};"
            f"UID={DB_CONFIG['username']};"
            f"PWD={DB_CONFIG['password']}"
        )
        conn = pyodbc.connect(conn_str)
        df = pd.read_sql(QUERY, conn)
        conn.close()
        print("✅ Fetched data from database successfully.")
        return df
    except Exception as e:
        print(f"❌ Database fetch error: {e}")
        return pd.DataFrame()
 
 
def send_email(subject, body, attachment_path=None, is_html=False):
    """Send email via internal Outlook/Exchange SMTP relay."""
    try:
        msg = MIMEMultipart()
        msg["From"] = formataddr((SENDER_NAME, SENDER_EMAIL))
        msg["To"] = ", ".join(RECEIVER_EMAILS)
        msg["Cc"] = ", ".join(CC_EMAILS)
        msg["Subject"] = subject
 
        msg.attach(MIMEText(body, "html" if is_html else "plain"))
 
        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
            part["Content-Disposition"] = f'attachment; filename="{os.path.basename(attachment_path)}"'
            msg.attach(part)
 
        recipients = RECEIVER_EMAILS + CC_EMAILS
 
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.sendmail(SENDER_EMAIL, recipients, msg.as_string())
 
        print(f"📧 Email sent successfully: {subject}")
 
    except Exception as e:
        print(f"❌ Email send failed: {e}")
 
 
def generate_weekly_report(df):
    """Generate Excel report for open and closed cases."""
    try:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        today_str = datetime.now().strftime("%Y-%m-%d")
        file_path = os.path.join(EXPORT_DIR, f"weekly_case_report_{today_str}.xlsx")
 
        with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
            df[df["open_close"].str.lower() == "open"].to_excel(writer, index=False, sheet_name="Open Cases")
            # df[df["open_close"].str.lower() == "close"].to_excel(writer, index=False, sheet_name="Closed Cases")
 
        print(f"✅ Excel report generated: {file_path}")
        return file_path
    except Exception as e:
        print(f"❌ Excel generation failed: {e}")
        return None
 
 
def send_weekly_summary(df):
    """Send weekly summary email (every Tuesday)."""
    today = date.today()
    if today.weekday() != 5:  # 1 = Tuesday, 2=Wednesday....
        print("ℹ️ Today is not Tuesday — weekly summary skipped.")
        return
 
    body = (
        "Dear Team,\n\n"
        "Please find attached the weekly summary report of all Open and Closed cases.\n\n"
        "Regards,\nLegal Department"
    )
 
    report_path = generate_weekly_report(df)
    if report_path:
        send_email(f"Weekly Case Summary - {today.strftime('%Y-%m-%d')}", body, report_path)
        try:
            os.remove(report_path)
            print(f"🗑️ Deleted report file: {report_path}")
        except Exception as e:
            print(f"⚠️ Failed to delete file: {e}")
 
 
def send_hearing_reminders(df):
    """Send a single combined reminder email for cases 15, 7, or 1 day before next hearing."""
    today = date.today()
    open_cases = df[df["open_close"].str.lower() == "open"]
 
    upcoming_cases = []
 
    for _, row in open_cases.iterrows():
        raw_date = str(row["next_date_of_hearing"]).strip()
        if not raw_date or raw_date.lower() in ["yet to be updated", "na", "null"]:
            continue
 
        try:
            hearing_date = pd.to_datetime(raw_date, errors="coerce").date()
            if not hearing_date:
                continue
 
            days_left = (hearing_date - today).days
 
            print(f"Checking case {row['case_no']} → Hearing: {hearing_date}, Days left: {days_left}")
 
            if days_left in [15, 7, 1]:
                upcoming_cases.append({
                    "case_no": row["case_no"],
                    "sub_classification": row["sub_classification"],
                    "state": row["state"],
                    "district": row["district"],
                    "court": row["court"],
                    "company": row["company"],
                    "petitioner": row["name_of_petitioner"],
                    "responsibility": row["responsibility"],
                    "hearing_date": hearing_date.strftime("%d-%b-%Y"),
                    # "days_left": days_left
                })
        except Exception as e:
            print(f"⚠️ Error processing case {row['case_no']}: {e}")
 
    if not upcoming_cases:
        print("ℹ️ No upcoming hearings within 15, 7, or 1 day(s).")
        return
 
    # Create one HTML table for all cases
    rows_html = ""
    for c in upcoming_cases:
        rows_html += f"""
        <tr style="background-color:#f9f9f9;">
            <td>{c['case_no']}</td>
            <td>{c['sub_classification']}</td>
            <td>{c['state']}</td>
            <td>{c['district']}</td>
            <td>{c['court']}</td>
            <td>{c['company']}</td>
            <td>{c['petitioner']}</td>
            <td>{c['responsibility']}</td>
            <td>{c['hearing_date']}</td>
            <td>{c['days_left']}</td>
        </tr>
        """
 
    body = f"""
    <html>
    <body style="font-family:Segoe UI, sans-serif; font-size:14px;">
        <p>Dear Team,</p>
        <p>This is a reminder that the following cases have upcoming hearings:</p>
 
        <table border="1" cellpadding="8" cellspacing="0" style="border-collapse:collapse; width:100%;">
            <tr style="background-color:#0078D4; color:white; text-align:left;">
                <th>Case No.</th>
                <th>Sub Classification</th>
                <th>State</th>
                <th>District</th>
                <th>Court</th>
                <th>Company</th>
                <th>Petitioner</th>
                <th>Responsible</th>
                <th>Next Hearing Date</th>
                <th>Days Left</th>
            </tr>
            {rows_html}
        </table>
 
        <p style="margin-top:15px;">Please make necessary preparations.</p>
        <p>Regards,<br><b>Legal Department</b></p>
    </body>
    </html>
    """
 
    subject = f"Reminder: {len(upcoming_cases)} Upcoming Hearing(s) - {today.strftime('%Y-%m-%d')}"
    send_email(subject, body, is_html=True)
    print(f"📧 Sent one combined reminder for {len(upcoming_cases)} cases.")
 
 
# -------------------------------------------------------
if __name__ == "__main__":
    print("🚀 Starting Case Email Automation Script...")
    df_cases = fetch_cases()
 
    if not df_cases.empty:
        send_weekly_summary(df_cases)
        send_hearing_reminders(df_cases)
    else:
        print("⚠️ No case data found in database.")
 
    print("✅ Script completed successfully.")
