"""Import employees from a CSV or Excel file (Part 2.6).

Two steps from the same endpoint: first `dry_run=true` checks every row and shows what will happen; then
`dry_run=false` saves them. Nothing is saved while any row has an error, so a file goes in whole or not at all.
"""

import csv
import io
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import DbSession, allowed_branch_ids, has_permission, require
from app.api.routes.employees import next_employee_code
from app.core.permissions import P
from app.core.security import encrypt_value
from app.models import Branch, Department, Employee, Role, Shift, User
from app.schemas.employee import EmployeeCreate
from app.services import account_service, audit

router = APIRouter(prefix="/employees/import", tags=["Employees"])

Editor = Annotated[User, Depends(require(P.EMPLOYEES_MANAGE))]

MAX_ROWS = 1000
MAX_BYTES = 2 * 1024 * 1024
COLUMNS = ["full_name", "email", "phone", "branch", "department", "position", "joining_date", "shift", "gender", "cnic", "date_of_birth", "address"]
REQUIRED = ["full_name", "email", "branch"]
ALIASES = {
    "name": "full_name", "employee_name": "full_name", "full name": "full_name",
    "email_address": "email", "mobile": "phone", "phone_number": "phone",
    "branch_code": "branch", "branch_name": "branch", "dept": "department",
    "designation": "position", "job_title": "position", "joined": "joining_date", "joining": "joining_date",
    "dob": "date_of_birth", "birth_date": "date_of_birth",
}
EXAMPLE = {
    "full_name": "Ayesha Siddiqui", "email": "ayesha.siddiqui@example.com", "phone": "+92 300 1234567", "branch": "LHR",
    "department": "Engineering", "position": "Software Engineer", "joining_date": "2026-12-01", "shift": "General",
    "gender": "female", "cnic": "", "date_of_birth": "", "address": "",
}


class ImportRow(BaseModel):
    row: int  # line number in the file (header = 1)
    full_name: str | None
    email: str | None
    branch: str | None
    department: str | None
    position: str | None
    status: str  # "new" | "error"
    errors: list[str]


class ImportResult(BaseModel):
    dry_run: bool
    total: int
    valid: int
    errors: int
    created: int
    invited: int
    rows: list[ImportRow]


@router.get("/template", summary="Empty CSV with the columns the import understands, and one example row")
def template(user: Editor) -> Response:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerow(EXAMPLE)
    return Response(
        content="﻿" + out.getvalue(),  # BOM so Excel opens it as UTF-8
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="dempo-employees-template.csv"'},
    )


def _key(header: str) -> str:
    k = str(header or "").strip().lower().replace("-", "_")
    k = ALIASES.get(k, k)
    k = k.replace(" ", "_")
    return ALIASES.get(k, k)


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _read(name: str, data: bytes) -> list[dict[str, str]]:
    lower = name.lower()
    if lower.endswith(".xlsx"):
        try:
            from openpyxl import load_workbook

            sheet = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
            rows = list(sheet.iter_rows(values_only=True))
        except Exception as exc:  # a damaged or password-protected workbook
            raise HTTPException(422, "This Excel file could not be read. Save it again as .xlsx or .csv.") from exc
    elif lower.endswith(".csv"):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
        rows = list(csv.reader(io.StringIO(text)))
    else:
        raise HTTPException(422, "Upload a .csv or .xlsx file.")
    if not rows:
        raise HTTPException(422, "The file is empty.")
    headers = [_key(h) for h in rows[0]]
    missing = [c for c in REQUIRED if c not in headers]
    if missing:
        raise HTTPException(422, f"Missing column(s): {', '.join(missing)}. Download the template to see the columns.")
    records = []
    for values in rows[1:]:
        record = {h: _text(v) for h, v in zip(headers, values, strict=False) if h in COLUMNS}
        if any(record.values()):
            records.append(record)
    if len(records) > MAX_ROWS:
        raise HTTPException(422, f"At most {MAX_ROWS} employees per file. Split the file and import it in parts.")
    return records


def _date(value: str, field: str, errors: list[str]) -> str | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    errors.append(f"{field.replace('_', ' ').capitalize()} '{value}' is not a date (use YYYY-MM-DD).")
    return None


def _friendly(err: dict) -> str:
    field = ".".join(str(p) for p in err.get("loc", ()) if p != "body") or "row"
    msg = err.get("msg", "is not valid").removeprefix("Value error, ")
    return f"{field.replace('_', ' ').capitalize()}: {msg}"


def _check(db: Session, user: User, records: list[dict[str, str]]) -> tuple[list[ImportRow], list[EmployeeCreate]]:
    branches = list(db.scalars(select(Branch)))
    by_branch = {b.code.lower(): b for b in branches} | {b.name.lower(): b for b in branches}
    allowed = allowed_branch_ids(user)
    taken = {e.lower() for e in db.scalars(select(Employee.email))}
    seen: dict[str, int] = {}
    rows: list[ImportRow] = []
    creates: list[EmployeeCreate] = []

    for i, r in enumerate(records, start=2):
        errors: list[str] = []
        email = r.get("email", "").lower()
        branch = by_branch.get(r.get("branch", "").lower())
        if not r.get("branch"):
            errors.append("Branch is required.")
        elif branch is None:
            errors.append(f"Branch '{r['branch']}' does not exist (use its code, e.g. LHR, or its name).")
        elif branch.status != "active":
            errors.append(f"Branch '{branch.name}' is deactivated.")
        elif allowed is not None and branch.id not in allowed:
            errors.append(f"You cannot add employees to {branch.name}.")
        department_id = shift_id = None
        if branch is not None and r.get("department"):
            dept = db.scalar(select(Department).where(Department.branch_id == branch.id, func.lower(Department.name) == r["department"].lower()))
            if dept is None:
                errors.append(f"Department '{r['department']}' does not exist in {branch.name}.")
            else:
                department_id = dept.id
        if branch is not None and r.get("shift"):
            shift = db.scalar(select(Shift).where(Shift.branch_id == branch.id, func.lower(Shift.name) == r["shift"].lower()))
            if shift is None:
                errors.append(f"Shift '{r['shift']}' does not exist in {branch.name}.")
            else:
                shift_id = shift.id
        if email and email in taken:
            errors.append("An employee with this email already exists.")
        if email and email in seen:
            errors.append(f"This email is also on row {seen[email]} of the file.")
        if email:
            seen.setdefault(email, i)
        joining = _date(r.get("joining_date", ""), "joining_date", errors)
        born = _date(r.get("date_of_birth", ""), "date_of_birth", errors)

        candidate = None
        if branch is not None:
            try:
                candidate = EmployeeCreate(
                    full_name=r.get("full_name", ""), email=email, phone=r.get("phone") or None,
                    gender=(r.get("gender") or "").lower() or None, cnic=r.get("cnic") or None, address=r.get("address") or None,
                    branch_id=branch.id, department_id=department_id, shift_id=shift_id, position=r.get("position") or None,
                    joining_date=joining, date_of_birth=born,
                )
            except ValidationError as exc:
                errors.extend(_friendly(e) for e in exc.errors())
        if not errors and candidate is not None:
            creates.append(candidate)
        rows.append(ImportRow(
            row=i, full_name=r.get("full_name") or None, email=email or None, branch=branch.name if branch else (r.get("branch") or None),
            department=r.get("department") or None, position=r.get("position") or None,
            status="error" if errors else "new", errors=errors,
        ))
    return rows, creates


@router.post("", response_model=ImportResult, summary="Check (dry_run=true) or import employees from a CSV or Excel file")
async def import_employees(
    user: Editor,
    request: Request,
    db: DbSession,
    file: Annotated[UploadFile, File(description=".csv or .xlsx, first row = column names")],
    dry_run: Annotated[bool, Query(description="Only check the rows; save nothing")] = True,
    invite: Annotated[bool, Query(description="Also create an Employee account for each and email a set-password link")] = False,
) -> ImportResult:
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is larger than 2 MB.")
    if invite and not has_permission(user, P.USERS_MANAGE, P.USERS_CREATE_EMPLOYEE):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to create accounts.")
    rows, creates = _check(db, user, _read(file.filename or "", data))
    errors = sum(1 for r in rows if r.status == "error")
    result = ImportResult(dry_run=dry_run, total=len(rows), valid=len(creates), errors=errors, created=0, invited=0, rows=rows)
    if dry_run:
        return result
    if errors:
        raise HTTPException(422, f"{errors} row(s) have errors. Fix them and check the file again; nothing was imported.")

    role = db.scalar(select(Role).where(Role.key == "employee")) if invite else None
    accounts: list[User] = []
    for body in creates:
        employee = Employee(
            **body.model_dump(exclude={"cnic", "email"}), email=body.email.lower(),
            cnic_encrypted=encrypt_value(body.cnic), employee_code=next_employee_code(db),
        )
        db.add(employee)
        db.flush()
        if role is not None and db.scalar(select(User.id).where(User.email == employee.email)) is None:
            account = User(
                email=employee.email, full_name=employee.full_name, phone=employee.phone, role_id=role.id, branch_id=employee.branch_id, is_active=True
            )
            db.add(account)
            db.flush()
            employee.user_id = account.id
            accounts.append(account)
    audit.record(
        db, "employees_imported", user=user, entity="employee",
        details={"count": len(creates), "invited": len(accounts), "file": file.filename}, request=request,
    )
    db.commit()
    for account in accounts:
        account_service.invite(db, account, email_the_password=True)  # bulk: the temporary password is in the e-mail
    db.commit()
    result.created = len(creates)
    result.invited = len(accounts)
    return result
