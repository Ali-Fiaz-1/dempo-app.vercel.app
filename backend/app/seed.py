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
from app.models import Branch, Department, Employee, Role, User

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

    db.commit()


def main() -> None:
    with SessionLocal() as db:
        seed(db)
    print("Seed complete: roles, 3 branches, departments, 6 user accounts and 24 employees.")


if __name__ == "__main__":
    main()
