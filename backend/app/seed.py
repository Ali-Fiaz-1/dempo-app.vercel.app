"""Load roles and dummy demo data. Safe to run many times: existing rows are kept.

Run: python -m app.seed

All seeded accounts use the password in SEED_PASSWORD (see .env.example).
Every name, email, phone, CNIC and photo here is dummy data for development.
"""

import os
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.permissions import DEFAULT_ROLES, RoleKey
from app.core.security import encrypt_value, hash_password
from app.models import Branch, Camera, Department, Employee, Holiday, LeavePolicy, Role, Shift, User, Zone
from app.services.leave_service import DEFAULT_QUOTAS

SEED_PASSWORD = os.getenv("SEED_PASSWORD", "Dempo@12345")


def avatar(seed: str) -> str:
    return f"https://i.pravatar.cc/300?u={seed}"


BRANCHES = [
    {
        "code": "LHR", "name": "Lahore Head Office", "city": "Lahore",
        "address": "Main Boulevard, Johar Town, Lahore", "phone": "+92 42 3500 0001",
    },
    {"code": "KHI", "name": "Karachi Branch", "city": "Karachi", "address": "Shahrah-e-Faisal, Karachi", "phone": "+92 21 3400 0002"},
    {
        "code": "ISB", "name": "Islamabad Branch", "city": "Islamabad",
        "address": "Jinnah Avenue, Blue Area, Islamabad", "phone": "+92 51 2800 0003",
    },
]

DEPARTMENTS = {
    "LHR": ["Engineering", "Human Resources", "Sales", "Customer Support"],
    "KHI": ["Engineering", "Sales", "Customer Support"],
    "ISB": ["Engineering", "Sales"],
}

# email, full name, role, branch code, department, position, gender
USERS = [
    ("admin@dempo.test", "Ali Raza", RoleKey.SUPER_ADMIN, "LHR", "Engineering", "System Administrator", "male"),
    ("hr@dempo.test", "Sana Malik", RoleKey.HR_MANAGER, "LHR", "Human Resources", "HR Manager", "female"),
    ("manager.lahore@dempo.test", "Usman Tariq", RoleKey.BRANCH_MANAGER, "LHR", "Engineering", "Branch Manager", "male"),
    ("manager.karachi@dempo.test", "Ayesha Khan", RoleKey.BRANCH_MANAGER, "KHI", "Sales", "Branch Manager", "female"),
    ("manager.islamabad@dempo.test", "Bilal Ahmed", RoleKey.BRANCH_MANAGER, "ISB", "Engineering", "Branch Manager", "male"),
    ("employee@dempo.test", "Hira Javed", RoleKey.EMPLOYEE, "LHR", "Engineering", "Flutter Developer", "female"),
]

# full name, branch code, department, position, gender, status
EMPLOYEES = [
    ("Ahmed Hassan", "LHR", "Engineering", "Backend Developer", "male", "active"),
    ("Fatima Noor", "LHR", "Engineering", "UI/UX Designer", "female", "active"),
    ("Hamza Iqbal", "LHR", "Engineering", "QA Engineer", "male", "active"),
    ("Zainab Shah", "LHR", "Sales", "Sales Executive", "female", "active"),
    ("Omar Farooq", "LHR", "Sales", "Sales Executive", "male", "on_leave"),
    ("Maryam Aslam", "LHR", "Customer Support", "Support Agent", "female", "active"),
    ("Danish Ali", "LHR", "Customer Support", "Support Agent", "male", "active"),
    ("Kashif Mehmood", "LHR", "Human Resources", "HR Officer", "male", "inactive"),
    ("Saad Qureshi", "KHI", "Engineering", "Full Stack Developer", "male", "active"),
    ("Nida Siddiqui", "KHI", "Engineering", "DevOps Engineer", "female", "active"),
    ("Faisal Memon", "KHI", "Sales", "Account Manager", "male", "active"),
    ("Rabia Anwar", "KHI", "Customer Support", "Team Lead Support", "female", "active"),
    ("Imran Baig", "KHI", "Customer Support", "Support Agent", "male", "active"),
    ("Hina Rauf", "ISB", "Engineering", "Data Analyst", "female", "active"),
    ("Waqas Haider", "ISB", "Engineering", "AI Engineer", "male", "active"),
    ("Sobia Akram", "ISB", "Sales", "Sales Executive", "female", "active"),
    ("Tariq Jamil", "ISB", "Sales", "Business Developer", "male", "on_leave"),
    ("Areeba Zafar", "ISB", "Engineering", "Mobile Developer", "female", "active"),
]


def _cnic(n: int) -> str:
    return f"35202-{1000000 + n * 7919 % 9000000:07d}-{n % 10}"


def _phone(n: int) -> str:
    return f"+92 300 {1000000 + n * 1237:07d}"


# Company-wide holidays (dummy dates for the demo)
HOLIDAYS = [
    (date(2026, 12, 25), "Quaid-e-Azam Day"),
    (date(2027, 2, 5), "Kashmir Solidarity Day"),
    (date(2027, 3, 23), "Pakistan Day"),
    (date(2027, 5, 1), "Labour Day"),
    (date(2027, 8, 14), "Independence Day"),
]

# One simulated camera per branch: seats (employee email) and two shared zones, as polygons in 0..1 frame units.
CAMERAS = {
    "LHR": ("Lahore office floor", ["employee@dempo.test", "ahmed.hassan@dempo.test"]),
    "KHI": ("Karachi office floor", ["saad.qureshi@dempo.test"]),
    "ISB": ("Islamabad office floor", ["waqas.haider@dempo.test"]),
}
SEAT_POLYGONS = [
    [[0.05, 0.35], [0.35, 0.35], [0.35, 0.95], [0.05, 0.95]],
    [[0.40, 0.35], [0.70, 0.35], [0.70, 0.95], [0.40, 0.95]],
]
ENTRY_POLYGON = [[0.75, 0.40], [0.98, 0.40], [0.98, 0.98], [0.75, 0.98]]
RESTRICTED_POLYGON = [[0.05, 0.02], [0.45, 0.02], [0.45, 0.30], [0.05, 0.30]]


def seed_attendance_and_cameras(db: Session, branches: dict[str, Branch]) -> None:
    """ATND-01 shifts, ATND-08 holidays, CAMR-01/02/08 one simulated camera with seat zones per branch."""
    for branch in branches.values():
        shift = db.scalar(select(Shift).where(Shift.branch_id == branch.id, Shift.name == "General"))
        if shift is None:
            shift = Shift(branch_id=branch.id, name="General", start_time=time(9, 0), end_time=time(18, 0),
                          grace_minutes=10, break_allowance_minutes=60)
            db.add(shift)
            db.flush()
        for employee in db.scalars(select(Employee).where(Employee.branch_id == branch.id, Employee.shift_id.is_(None))):
            employee.shift_id = shift.id

    for leave_type, days in DEFAULT_QUOTAS.items():  # ATND-09 yearly leave quotas
        if db.get(LeavePolicy, leave_type) is None:
            db.add(LeavePolicy(leave_type=leave_type, yearly_days=days))

    for day, name in HOLIDAYS:
        if db.scalar(select(Holiday.id).where(Holiday.holiday_date == day, Holiday.branch_id.is_(None))) is None:
            db.add(Holiday(holiday_date=day, name=name, branch_id=None))

    for code, (camera_name, seat_emails) in CAMERAS.items():
        branch = branches[code]
        camera = db.scalar(select(Camera).where(Camera.branch_id == branch.id, Camera.name == camera_name))
        if camera is None:
            camera = Camera(branch_id=branch.id, name=camera_name, source_type="simulated",
                            simulated_source="pexels_03_working_thinking.mp4", frame_interval_seconds=1, status="online")
            db.add(camera)
            db.flush()
        zones = [(f"Seat {i + 1}", "work_seat", SEAT_POLYGONS[i], email) for i, email in enumerate(seat_emails)]
        zones += [("Main door", "entry_exit", ENTRY_POLYGON, None), ("Server room", "restricted", RESTRICTED_POLYGON, None)]
        for zone_name, zone_type, polygon, email in zones:
            if db.scalar(select(Zone.id).where(Zone.camera_id == camera.id, Zone.name == zone_name)):
                continue
            employee = db.scalar(select(Employee).where(Employee.email == email)) if email else None
            db.add(Zone(camera_id=camera.id, name=zone_name, zone_type=zone_type, polygon=polygon,
                        employee_id=employee.id if employee else None))
    db.flush()


def ensure_roles(db: Session) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for key, spec in DEFAULT_ROLES.items():
        role = db.scalar(select(Role).where(Role.key == key))
        if role is None:
            role = Role(key=key, is_system=True, **{k: v for k, v in spec.items()})
            role.permissions = [str(p) for p in spec["permissions"]]
            role.scope = str(spec["scope"])
            db.add(role)
        roles[key] = role
    db.flush()
    return roles


def seed(db: Session) -> None:
    roles = ensure_roles(db)

    branches: dict[str, Branch] = {}
    for spec in BRANCHES:
        branch = db.scalar(select(Branch).where(Branch.code == spec["code"]))
        if branch is None:
            branch = Branch(**spec, work_start=time(9, 0), work_end=time(18, 0))
            db.add(branch)
        branches[spec["code"]] = branch
    db.flush()

    departments: dict[tuple[str, str], Department] = {}
    for code, names in DEPARTMENTS.items():
        for name in names:
            dept = db.scalar(select(Department).where(Department.branch_id == branches[code].id, Department.name == name))
            if dept is None:
                dept = Department(branch_id=branches[code].id, name=name)
                db.add(dept)
            departments[(code, name)] = dept
    db.flush()

    existing_codes = list(db.scalars(select(Employee.employee_code)))
    counter = len(existing_codes)

    def add_employee(full_name, email, code, dept, position, gender, status, user=None):
        nonlocal counter
        if db.scalar(select(Employee).where(Employee.email == email)):
            return
        counter += 1
        db.add(
            Employee(
                employee_code=f"EMP{counter:03d}",
                user_id=user.id if user else None,
                branch_id=branches[code].id,
                department_id=departments[(code, dept)].id,
                full_name=full_name,
                email=email,
                phone=_phone(counter),
                gender=gender,
                date_of_birth=date(1990 + counter % 10, 1 + counter % 12, 1 + counter % 27),
                cnic_encrypted=encrypt_value(_cnic(counter)),
                address=f"House {counter}, Street {counter % 20 + 1}, {branches[code].city}",
                position=position,
                joining_date=date(2022 + counter % 4, 1 + counter % 12, 1),
                status=status,
                photo_url=avatar(email),
            )
        )
        db.flush()

    password_hash = hash_password(SEED_PASSWORD)
    for email, name, role_key, code, dept, position, gender in USERS:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email, full_name=name, phone=None, avatar_url=avatar(email), password_hash=password_hash,
                role_id=roles[role_key].id, branch_id=branches[code].id, is_active=True,
            )
            db.add(user)
            db.flush()
        add_employee(name, email, code, dept, position, gender, "active", user)
        if role_key == RoleKey.BRANCH_MANAGER and branches[code].manager_id is None:
            branches[code].manager_id = user.id

    for name, code, dept, position, gender, status in EMPLOYEES:
        email = name.lower().replace(" ", ".") + "@dempo.test"
        add_employee(name, email, code, dept, position, gender, status)

    seed_attendance_and_cameras(db, branches)
    db.commit()


def main() -> None:
    with SessionLocal() as db:
        seed(db)
    print("Seed complete: roles, 3 branches, 9 departments, 6 accounts, 24 employees, shifts, holidays and 3 cameras.")


if __name__ == "__main__":
    main()
