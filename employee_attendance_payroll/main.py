"""Command-line entry point for the Employee Attendance & Payroll System."""

import argparse
from pathlib import Path

from payroll import run_payroll


def parse_args():
    parser = argparse.ArgumentParser(
        description="Process employee attendance and generate monthly payroll reports."
    )
    parser.add_argument("--month", required=True, help="Payroll month in YYYY-MM format.")
    parser.add_argument("--working-days", required=True, type=int,
                        help="Number of official working days in the month.")
    parser.add_argument("--data-dir", default="data", help="Folder containing input CSV files.")
    parser.add_argument("--output-dir", default="output", help="Folder for generated reports.")
    return parser.parse_args()


def main():
    args = parse_args()
    if args.working_days <= 0:
        raise SystemExit("Error: working-days must be greater than zero.")

    try:
        summary = run_payroll(
            month=args.month,
            working_days=args.working_days,
            employee_file=Path(args.data_dir) / "employees.csv",
            attendance_file=Path(args.data_dir) / "attendance.csv",
            policy_file=Path(args.data_dir) / "policy.json",
            output_dir=Path(args.output_dir),
        )
    except (ValueError, FileNotFoundError) as error:
        raise SystemExit(f"Error: {error}")

    print("\nPAYROLL PROCESSING COMPLETED")
    print("-" * 38)
    print(f"Month:                  {args.month}")
    print(f"Employees processed:    {summary['employees']}")
    print(f"Total gross/basic pay:  {summary['basic_pay']:.2f}")
    print(f"Total deductions:       {summary['deductions']:.2f}")
    print(f"Total overtime pay:     {summary['overtime_pay']:.2f}")
    print(f"Total net payroll:      {summary['net_pay']:.2f}")
    print(f"Exceptions found:       {summary['exceptions']}")
    print(f"Reports saved in:       {args.output_dir}")


if __name__ == "__main__":
    main()
