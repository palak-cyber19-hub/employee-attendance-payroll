"""Core attendance validation and payroll calculations."""

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

VALID_STATUSES = {"Present", "Absent", "Leave"}


def read_csv(file_path):
    """Read a CSV file and return its rows as dictionaries."""
    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")
    with file_path.open("r", newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def write_csv(file_path, fieldnames, rows):
    """Write dictionaries to a CSV file."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def load_policy(policy_file):
    if not policy_file.exists():
        raise FileNotFoundError(f"Policy file not found: {policy_file}")
    with policy_file.open("r", encoding="utf-8") as file:
        policy = json.load(file)

    required = ("standard_hours_per_day", "overtime_multiplier")
    for key in required:
        if key not in policy or float(policy[key]) <= 0:
            raise ValueError(f"Policy must contain a positive value for '{key}'.")
    return policy


def validate_month(month):
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError as error:
        raise ValueError("Month must use YYYY-MM format, for example 2026-12.") from error


def money(value):
    return round(float(value), 2)


def run_payroll(month, working_days, employee_file, attendance_file,
                policy_file, output_dir):
    """Validate input records, calculate payroll and create all required reports."""
    validate_month(month)
    if working_days <= 0:
        raise ValueError("Working-day count must be greater than zero.")

    policy = load_policy(policy_file)
    employees = read_csv(employee_file)
    attendance = read_csv(attendance_file)

    if not employees:
        raise ValueError("Employee master file contains no employee records.")

    employee_map = {}
    exceptions = []

    # Validate and index employee master data.
    for row_number, employee in enumerate(employees, start=2):
        employee_id = employee.get("employee_id", "").strip()
        if not employee_id:
            exceptions.append({
                "type": "Invalid employee master record",
                "employee_id": "",
                "date": "",
                "details": f"Employee ID is missing on employees.csv row {row_number}."
            })
            continue
        if employee_id in employee_map:
            exceptions.append({
                "type": "Duplicate employee ID",
                "employee_id": employee_id,
                "date": "",
                "details": f"Duplicate employee ID on employees.csv row {row_number}."
            })
            continue
        try:
            basic = float(employee["monthly_basic_salary"])
            per_day = float(employee["per_day_salary"])
            if basic < 0 or per_day < 0:
                raise ValueError
        except (KeyError, ValueError):
            exceptions.append({
                "type": "Invalid salary data",
                "employee_id": employee_id,
                "date": "",
                "details": "Monthly basic salary and per-day salary must be valid non-negative numbers."
            })
            continue
        employee_map[employee_id] = {
            **employee,
            "employee_id": employee_id,
            "monthly_basic_salary": basic,
            "per_day_salary": per_day,
        }

    # Group attendance rows by employee and date to identify duplicates.
    grouped = defaultdict(list)
    all_dates = set()
    for row_number, record in enumerate(attendance, start=2):
        employee_id = record.get("employee_id", "").strip()
        date_text = record.get("date", "").strip()

        if employee_id not in employee_map:
            exceptions.append({
                "type": "Unknown employee ID",
                "employee_id": employee_id,
                "date": date_text,
                "details": f"Attendance row {row_number} refers to an employee absent from the master file."
            })
            continue

        try:
            record_date = datetime.strptime(date_text, "%Y-%m-%d").date()
        except ValueError:
            exceptions.append({
                "type": "Invalid attendance date",
                "employee_id": employee_id,
                "date": date_text,
                "details": f"Attendance row {row_number} has an invalid date; expected YYYY-MM-DD."
            })
            continue

        if record_date.strftime("%Y-%m") != month:
            exceptions.append({
                "type": "Date outside payroll month",
                "employee_id": employee_id,
                "date": date_text,
                "details": f"Attendance row {row_number} is outside payroll month {month}."
            })
            continue

        all_dates.add(date_text)
        grouped[(employee_id, date_text)].append(record)

    if len(all_dates) != working_days:
        exceptions.append({
            "type": "Working-day count mismatch",
            "employee_id": "",
            "date": "",
            "details": (
                f"The attendance file contains {len(all_dates)} distinct dates, "
                f"but {working_days} working days were supplied. Check the input."
            )
        })

    # Each employee is checked against the dates represented in the attendance file.
    # A duplicate employee/date pair is excluded from salary calculations.
    clean_records = defaultdict(list)
    for (employee_id, date_text), records in grouped.items():
        if len(records) > 1:
            exceptions.append({
                "type": "Duplicate attendance entry",
                "employee_id": employee_id,
                "date": date_text,
                "details": f"{len(records)} entries exist for this employee on the same date; all are excluded."
            })
            continue

        record = records[0]
        status = record.get("status", "").strip().title()
        if status not in VALID_STATUSES:
            exceptions.append({
                "type": "Invalid attendance status",
                "employee_id": employee_id,
                "date": date_text,
                "details": f"Status '{record.get('status', '')}' is not Present, Absent or Leave."
            })
            continue

        try:
            overtime_hours = float(record.get("overtime_hours", 0) or 0)
        except ValueError:
            overtime_hours = -1

        approved_text = record.get("overtime_approved", "No").strip().lower()
        overtime_approved = approved_text in {"yes", "true", "1", "approved"}

        if overtime_hours < 0:
            exceptions.append({
                "type": "Invalid overtime hours",
                "employee_id": employee_id,
                "date": date_text,
                "details": "Overtime hours cannot be negative or non-numeric; overtime excluded."
            })
            overtime_hours = 0
        elif overtime_hours > 0 and not overtime_approved:
            exceptions.append({
                "type": "Unapproved overtime",
                "employee_id": employee_id,
                "date": date_text,
                "details": "Positive overtime was recorded but not approved; overtime payment excluded."
            })
            overtime_hours = 0

        clean_records[employee_id].append({
            "date": date_text,
            "status": status,
            "overtime_hours": overtime_hours,
            "overtime_approved": overtime_approved,
        })

    payroll_rows = []
    payslip_rows = []
    department_totals = defaultdict(lambda: {
        "employees": 0, "basic_pay": 0.0, "deductions": 0.0,
        "overtime_pay": 0.0, "net_pay": 0.0
    })

    for employee_id, employee in employee_map.items():
        records = clean_records[employee_id]
        recorded_dates = {record["date"] for record in records}
        missing_dates = sorted(all_dates - recorded_dates)

        for missing_date in missing_dates:
            exceptions.append({
                "type": "Missing attendance entry",
                "employee_id": employee_id,
                "date": missing_date,
                "details": "No attendance record exists; it has not been treated as Present."
            })

        present_days = sum(record["status"] == "Present" for record in records)
        absent_days = sum(record["status"] == "Absent" for record in records)
        leave_days = sum(record["status"] == "Leave" for record in records)
        payable_days = present_days + leave_days

        per_day = employee["per_day_salary"]
        basic_salary = employee["monthly_basic_salary"]
        deductions = absent_days * per_day
        approved_ot_hours = sum(record["overtime_hours"] for record in records)
        hourly_rate = per_day / float(policy["standard_hours_per_day"])
        overtime_pay = approved_ot_hours * hourly_rate * float(policy["overtime_multiplier"])
        net_pay = basic_salary - deductions + overtime_pay

        if net_pay < 0:
            exceptions.append({
                "type": "Negative net pay",
                "employee_id": employee_id,
                "date": "",
                "details": "Calculated net pay is below zero; review salary and attendance inputs."
            })

        row = {
            "employee_id": employee_id,
            "name": employee.get("name", ""),
            "department": employee.get("department", ""),
            "working_days": working_days,
            "present_days": present_days,
            "absent_days": absent_days,
            "paid_leave_days": leave_days,
            "payable_days": payable_days,
            "monthly_basic_salary": money(basic_salary),
            "absence_deduction": money(deductions),
            "approved_overtime_hours": money(approved_ot_hours),
            "overtime_pay": money(overtime_pay),
            "net_pay": money(net_pay),
        }
        payroll_rows.append(row)
        payslip_rows.append(row)

        dept = department_totals[row["department"]]
        dept["employees"] += 1
        dept["basic_pay"] += basic_salary
        dept["deductions"] += deductions
        dept["overtime_pay"] += overtime_pay
        dept["net_pay"] += net_pay

    output_dir.mkdir(parents=True, exist_ok=True)
    payroll_fields = list(payroll_rows[0].keys())
    write_csv(output_dir / "payroll_register.csv", payroll_fields, payroll_rows)

    department_rows = []
    for department, totals in sorted(department_totals.items()):
        department_rows.append({
            "department": department,
            "employees": totals["employees"],
            "basic_pay": money(totals["basic_pay"]),
            "deductions": money(totals["deductions"]),
            "overtime_pay": money(totals["overtime_pay"]),
            "net_pay": money(totals["net_pay"]),
        })
    write_csv(
        output_dir / "department_summary.csv",
        ["department", "employees", "basic_pay", "deductions", "overtime_pay", "net_pay"],
        department_rows,
    )

    write_csv(
        output_dir / "exception_report.csv",
        ["type", "employee_id", "date", "details"],
        exceptions,
    )

    # Generate one readable text payslip for every employee.
    payslip_dir = output_dir / "payslips"
    payslip_dir.mkdir(parents=True, exist_ok=True)
    for row in payslip_rows:
        content = [
            "EMPLOYEE MONTHLY PAYSLIP",
            "=" * 36,
            f"Payroll month: {month}",
            f"Employee ID:   {row['employee_id']}",
            f"Employee name: {row['name']}",
            f"Department:    {row['department']}",
            "-" * 36,
            f"Working days:             {row['working_days']}",
            f"Present days:             {row['present_days']}",
            f"Absent days:              {row['absent_days']}",
            f"Paid leave days:          {row['paid_leave_days']}",
            f"Payable days:             {row['payable_days']}",
            "-" * 36,
            f"Monthly basic salary:     {row['monthly_basic_salary']:.2f}",
            f"Absence deduction:        {row['absence_deduction']:.2f}",
            f"Approved overtime hours:  {row['approved_overtime_hours']:.2f}",
            f"Overtime payment:         {row['overtime_pay']:.2f}",
            "=" * 36,
            f"NET PAY:                  {row['net_pay']:.2f}",
            "",
            "Note: Missing or duplicate attendance entries are listed in the exception report.",
        ]
        (payslip_dir / f"{row['employee_id']}_{month}_payslip.txt").write_text(
            "\n".join(content), encoding="utf-8"
        )

    return {
        "employees": len(payroll_rows),
        "basic_pay": money(sum(row["monthly_basic_salary"] for row in payroll_rows)),
        "deductions": money(sum(row["absence_deduction"] for row in payroll_rows)),
        "overtime_pay": money(sum(row["overtime_pay"] for row in payroll_rows)),
        "net_pay": money(sum(row["net_pay"] for row in payroll_rows)),
        "exceptions": len(exceptions),
    }
