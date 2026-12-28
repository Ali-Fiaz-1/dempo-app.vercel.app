"""Part 2.6: settings centre, setup wizard checklist, monitoring notice wording, and employee import from CSV/Excel."""

import io

from openpyxl import Workbook

from app.services import email as mail
from tests.helpers import API, branch_id, find_user

SETTINGS = f"{API}/settings"
IMPORT = f"{API}/employees/import"
PNG_DOT = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="


# ---------- settings ----------

def test_branding_is_public_and_defaults_are_annex_b(client, admin):
    public = client.get(f"{SETTINGS}/branding")
    assert public.status_code == 200 and public.json()["company_name"] == "DEMPO"
    data = client.get(SETTINGS, headers=admin).json()
    assert (data["weight_attendance"], data["weight_active"], data["weight_posture"], data["weight_tasks"]) == (25, 35, 15, 25)
    assert data["data_retention_days"] == 365 and data["brand_color"] == "#4F7CFF"


def test_admin_updates_profile_logo_and_weights(client, admin):
    body = {
        "company_name": "Systematic IT", "brand_color": "#22c3a6", "logo_data_url": PNG_DOT,
        "weight_attendance": 30, "weight_active": 30, "weight_posture": 20, "weight_tasks": 20,
    }
    response = client.patch(SETTINGS, json=body, headers=admin)
    assert response.status_code == 200, response.text
    assert response.json()["brand_color"] == "#22C3A6"
    branding = client.get(f"{SETTINGS}/branding").json()
    assert branding["company_name"] == "Systematic IT" and branding["logo_data_url"] == PNG_DOT
    audit = client.get(f"{API}/audit-logs", params={"action": "settings_updated"}, headers=admin).json()
    assert audit["items"][0]["details"]["weights"] == {"attendance": 30, "active": 30, "posture": 20, "tasks": 20}


def test_weights_must_add_up_to_100_and_come_together(client, admin):
    bad = client.patch(SETTINGS, json={"weight_attendance": 50, "weight_active": 30, "weight_posture": 10, "weight_tasks": 20}, headers=admin)
    assert bad.status_code == 422 and "add up to 100" in bad.text
    partial = client.patch(SETTINGS, json={"weight_attendance": 25}, headers=admin)
    assert partial.status_code == 422 and "all four" in partial.text


def test_logo_must_be_a_small_raster_image(client, admin):
    svg = client.patch(SETTINGS, json={"logo_data_url": "data:image/svg+xml;base64,PHN2Zz4="}, headers=admin)
    assert svg.status_code == 422
    huge = client.patch(SETTINGS, json={"logo_data_url": "data:image/png;base64," + "A" * 300_000}, headers=admin)
    assert huge.status_code == 422 and "too large" in huge.text
    cleared = client.patch(SETTINGS, json={"logo_data_url": ""}, headers=admin)
    assert cleared.status_code == 200 and cleared.json()["logo_data_url"] is None


def test_only_super_admin_changes_settings(client, hr, employee):
    assert client.patch(SETTINGS, json={"company_name": "Nope"}, headers=hr).status_code == 403
    assert client.patch(SETTINGS, json={"company_name": "Nope"}, headers=employee).status_code == 403
    assert client.get(SETTINGS, headers=employee).status_code == 200  # everyone may read
    assert client.get(f"{SETTINGS}/setup", headers=hr).status_code == 403


def test_custom_monitoring_notice_text_is_shown(client, admin, employee):
    default = client.get(f"{API}/auth/monitoring-notice", headers=employee).json()["text"]
    client.patch(SETTINGS, json={"monitoring_notice_text": "Our own wording."}, headers=admin)
    assert client.get(f"{API}/auth/monitoring-notice", headers=employee).json()["text"] == "Our own wording."
    client.patch(SETTINGS, json={"monitoring_notice_text": ""}, headers=admin)
    assert client.get(f"{API}/auth/monitoring-notice", headers=employee).json()["text"] == default


def test_setup_checklist_and_completion(client, admin):
    status = client.get(f"{SETTINGS}/setup", headers=admin).json()
    steps = {s["key"]: s for s in status["steps"]}
    assert steps["branches"]["done"] and steps["branches"]["count"] == 3
    assert steps["employees"]["count"] >= 20
    done = client.post(f"{SETTINGS}/setup/complete", headers=admin).json()
    assert done["completed"] is True
    assert client.get(SETTINGS, headers=admin).json()["setup_completed_at"] is not None


# ---------- import ----------

HEADER = "full_name,email,phone,branch,department,position,joining_date,shift,gender\n"


def upload(client, headers, content: bytes, name="staff.csv", **params):
    return client.post(IMPORT, params=params, files={"file": (name, content, "text/csv")}, headers=headers)


def test_template_downloads_with_columns(client, hr):
    response = client.get(f"{IMPORT}/template", headers=hr)
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/csv")
    assert "full_name,email,phone,branch" in response.text


def test_dry_run_checks_every_row_and_saves_nothing(client, hr):
    csv_text = HEADER + (
        "Zara Ahmed,zara@example.com,+92 300 1112223,LHR,Engineering,Developer,2026-12-01,General,female\n"
        "Bad Branch,bad@example.com,,XYZ,,,,,\n"
        "Duplicate,hr@dempo.test,,LHR,,,,,\n"
        "Wrong Date,date@example.com,,Karachi Branch Office,,,31/02/2026,,\n"
        "Twin,zara@example.com,,LHR,,,,,\n"
        ",,,,,,,,\n"
    )
    response = upload(client, hr, csv_text.encode())
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["total"] == 5 and data["valid"] == 1 and data["errors"] == 4 and data["created"] == 0
    rows = {r["row"]: r for r in data["rows"]}
    assert rows[2]["status"] == "new"
    assert "does not exist" in rows[3]["errors"][0]
    assert any("already exists" in e for e in rows[4]["errors"])
    assert any("not a date" in e for e in rows[5]["errors"]) or any("does not exist" in e for e in rows[5]["errors"])
    assert any("also on row 2" in e for e in rows[6]["errors"])
    assert client.get(f"{API}/employees", params={"search": "Zara"}, headers=hr).json()["total"] == 0


def test_import_refuses_while_rows_have_errors(client, hr):
    csv_text = HEADER + "Bad Branch,bad@example.com,,XYZ,,,,,\n"
    response = upload(client, hr, csv_text.encode(), dry_run="false")
    assert response.status_code == 422 and "nothing was imported" in response.text


def test_import_creates_employees_and_invites(client, hr, admin):
    csv_text = HEADER + (
        "Zara Ahmed,zara@example.com,+92 300 1112223,LHR,Engineering,Developer,01/12/2026,General,Female\n"
        "Omar Farooq,omar@example.com,,lhr,sales,Sales Rep,,,\n"
    )
    mail.outbox.clear()
    response = upload(client, hr, csv_text.encode(), dry_run="false", invite="true")
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 2 and response.json()["invited"] == 2
    found = client.get(f"{API}/employees", params={"search": "Zara"}, headers=hr).json()["items"][0]
    assert found["department"]["name"] == "Engineering" and found["joining_date"] == "2026-12-01" and found["employee_code"].startswith("EMP")
    assert find_user(client, admin, "omar@example.com")["role"]["key"] == "employee"
    assert len(mail.outbox) == 2 and "/#/activate?token=" in mail.outbox[-1]["body"] and "temporary password:" in mail.outbox[-1]["body"]


def test_excel_file_imports_too(client, hr):
    book = Workbook()
    sheet = book.active
    sheet.append(["Name", "Email", "Branch Code", "Designation"])
    sheet.append(["Hamid Raza", "hamid@example.com", "ISB", "Analyst"])
    buffer = io.BytesIO()
    book.save(buffer)
    response = upload(client, hr, buffer.getvalue(), name="staff.xlsx", dry_run="false")
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 1


def test_import_needs_required_columns_and_known_types(client, hr):
    assert "Missing column" in upload(client, hr, b"name,phone\nA,1\n").text
    assert upload(client, hr, b"x", name="staff.pdf").status_code == 422


def test_branch_manager_cannot_import_and_hr_cannot_without_permission(client, manager_lhr, employee):
    assert upload(client, manager_lhr, HEADER.encode()).status_code == 403
    assert upload(client, employee, HEADER.encode()).status_code == 403


# ---------- office network rule (Part 2.7) ----------

def test_check_in_only_from_the_office_network(client, admin, employee):
    lhr = branch_id(client, admin, "LHR")
    today = client.get(f"{API}/attendance/today", headers=employee).json()
    assert today["network_rule"] is False and today["on_office_network"] is None

    bad = client.patch(f"{API}/branches/{lhr}", json={"office_networks": ["not-an-ip"]}, headers=admin)
    assert bad.status_code == 422
    ok = client.patch(f"{API}/branches/{lhr}", json={"office_networks": ["203.0.113.0/24", "198.51.100.7"]}, headers=admin)
    assert ok.status_code == 200 and ok.json()["office_networks"] == ["203.0.113.0/24", "198.51.100.7/32"]

    outside = {"x-forwarded-for": "192.0.2.10"}
    assert client.get(f"{API}/attendance/today", headers={**employee, **outside}).json()["on_office_network"] is False
    blocked = client.post(f"{API}/attendance/check-in", json={}, headers={**employee, **outside})
    assert blocked.status_code == 403 and "office network" in blocked.text

    inside = {"x-forwarded-for": "203.0.113.55"}
    assert client.get(f"{API}/attendance/today", headers={**employee, **inside}).json()["on_office_network"] is True
    allowed = client.post(f"{API}/attendance/check-in", json={}, headers={**employee, **inside})
    assert allowed.status_code == 200, allowed.text
