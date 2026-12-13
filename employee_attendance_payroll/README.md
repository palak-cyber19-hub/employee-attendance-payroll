# Employee Attendance & Payroll Processing System

A beginner-friendly Python command-line project that validates employee attendance, calculates monthly payroll, and generates employee payslips and summary reports.

## Problem statement

HR teams may manually review attendance sheets and calculate monthly salaries. This project automates the repetitive calculations and flags attendance exceptions so payroll can be reviewed more transparently.

## Features

- Stores employee master data in CSV format.
- Reads daily attendance with `Present`, `Absent`, and `Leave` statuses.
- Calculates absence deductions and approved overtime payment.
- Treats missing attendance as an exception, never automatically as `Present`.
- Flags duplicate attendance, missing records, unknown employee IDs, invalid statuses, invalid dates, unapproved overtime, and working-day mismatches.
- Generates employee-wise payslips, a monthly payroll register, a department summary, and an exception report.

## Project structure

```text
employee-attendance-payroll/
├── main.py
├── payroll.py
├── data/
│   ├── employees.csv
│   ├── attendance.csv
│   └── policy.json
├── output/
│   └── payslips/
├── .gitignore
└── README.md
```

The `output` folder is generated when the program runs.

## Requirements

- Python 3.9 or later
- No external Python packages are required.

## How to run

1. Download or clone this repository.
2. Open the project folder in VS Code.
3. Open the terminal in that folder.
4. Run:

```bash
python main.py --month 2026-12 --working-days 22
```

On some systems, use `python3` instead of `python`.

Optional custom paths:

```bash
python main.py --month 2026-12 --working-days 22 --data-dir data --output-dir output
```

## Input files

### `data/employees.csv`

| Column | Description |
|---|---|
| employee_id | Unique employee identifier |
| name | Employee name |
| department | Department name |
| monthly_basic_salary | Monthly basic salary |
| per_day_salary | Salary deduction basis for one absent day |

### `data/attendance.csv`

| Column | Description |
|---|---|
| employee_id | Employee identifier |
| date | Date in `YYYY-MM-DD` format |
| status | `Present`, `Absent`, or `Leave` |
| overtime_hours | Number of overtime hours |
| overtime_approved | `Yes` or `No` |

The sample data includes 10 employees and 22 attendance dates. It also deliberately includes a missing record, a duplicate record, an unknown employee ID, and an unapproved overtime entry so that the exception-report functionality can be demonstrated. Remove or correct these sample exceptions when using real data.

## Salary rules and assumptions

The assignment brief asks for paid leave to follow the supplied policy, but does not provide a specific leave allowance or overtime rate. This sample project therefore makes its assumptions explicit:

- `Present` is paid.
- `Leave` is paid in full; the sample policy has no leave limit.
- `Absent` is unpaid and is deducted using the employee's per-day salary.
- Missing or duplicate attendance entries are excluded from attendance totals and flagged.
- Overtime is paid only when the hours are positive and approval is `Yes`.
- Standard hours per day and the overtime multiplier are stored in `data/policy.json`. The sample uses 8 hours and a 1.5 multiplier.

Formulas:

```text
Absence deduction = Absent days * Per-day salary
Hourly rate       = Per-day salary / Standard hours per day
Overtime pay      = Approved overtime hours * Hourly rate * Overtime multiplier
Net pay           = Monthly basic salary - Absence deduction + Overtime pay
```

The monthly basic salary is the base salary. The per-day salary is used as the deduction basis, as specified in the employee master data. If your organisation uses a different payroll policy, update the policy and calculation rules before processing actual payroll.

## Output files

After running the program, the `output/` folder contains:

- `payroll_register.csv` — one row per employee with attendance and salary details.
- `department_summary.csv` — department-level payroll totals.
- `exception_report.csv` — validation issues requiring review.
- `payslips/` — an individual `.txt` payslip for each employee.

## Python concepts used

- Variables and data types
- Arithmetic operators
- Conditional statements
- Loops
- Lists and dictionaries
- Functions and modular programming
- CSV file handling
- JSON file handling
- Exception handling
- Date validation
- `argparse` for command-line inputs
- `collections.defaultdict` for grouping records

## Important validation note

The program compares employee attendance against the distinct dates present in the attendance file. It can identify a missing employee-date entry when at least one other employee has a record for that date. The supplied working-day count is also compared with the number of distinct dates found. If every employee is missing the same date, the program cannot infer that date from the CSV alone; verify the attendance calendar before finalising payroll.

## Future enhancements

- Add a graphical user interface.
- Export payslips as PDF.
- Store employee and attendance data in a database.
- Add organisation-specific paid-leave limits and overtime approval workflows.
- Add automated unit tests.

## Author

Add your name and academic details here before publishing the repository.
