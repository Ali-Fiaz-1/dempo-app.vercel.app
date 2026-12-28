"""Part 3.1: face enrolment, liveness, matching, alerts, branch rule, HR reset and the kiosk."""

import random

from tests.helpers import API, branch_id, find_employee

FACE = f"{API}/face"


def person(seed: int) -> list[float]:
    rng = random.Random(seed)
    return [rng.gauss(0, 0.15) for _ in range(128)]


def frames(base: list[float], count: int = 4, noise: float = 0.01, seed: int = 99) -> list[list[float]]:
    rng = random.Random(seed)
    return [[x + rng.gauss(0, noise) for x in base] for _ in range(count)]


def capture(client, headers, base, *, path="challenge", target="enrol", **kw):
    challenge = client.post(f"{FACE}/{path}", headers=headers)
    assert challenge.status_code == 200, challenge.text
    return client.post(f"{FACE}/{target}", json={"challenge_id": challenge.json()["challenge_id"], "frames": frames(base, **kw)}, headers=headers)


def test_enrol_then_verify_and_status(client, employee):
    assert client.get(f"{FACE}/me", headers=employee).json() == {"enrolled": False, "enrolled_at": None, "face_mode": "button"}
    assert capture(client, employee, person(1)).status_code == 200
    me = client.get(f"{FACE}/me", headers=employee).json()
    assert me["enrolled"] is True and me["enrolled_at"]

    ok = capture(client, employee, person(1), target="verify")
    assert ok.status_code == 200 and ok.json()["matched"] is True and ok.json()["face_token"]
    wrong = capture(client, employee, person(2), target="verify")
    assert wrong.status_code == 200 and wrong.json()["matched"] is False and wrong.json()["face_token"] is None


def test_the_face_code_is_stored_encrypted(client, employee, db_session):
    capture(client, employee, person(1))
    from app.models import FaceProfile

    with db_session() as db:
        stored = db.query(FaceProfile).one().encoding_encrypted
    assert stored and "[" not in stored and "0." not in stored[:20]


def test_challenge_is_single_use_and_bad_frames_are_refused(client, employee):
    challenge = client.post(f"{FACE}/challenge", headers=employee).json()
    body = {"challenge_id": challenge["challenge_id"], "frames": frames(person(1))}
    assert client.post(f"{FACE}/enrol", json=body, headers=employee).status_code == 200
    again = client.post(f"{FACE}/enrol", json=body, headers=employee)
    assert again.status_code == 409 and "expired" in again.text

    assert capture(client, employee, person(1), count=2).status_code == 422  # too few frames
    still = frames(person(1), count=4, noise=0.0)  # identical copies = a still picture
    c = client.post(f"{FACE}/challenge", headers=employee).json()
    assert client.post(f"{FACE}/enrol", json={"challenge_id": c["challenge_id"], "frames": still}, headers=employee).status_code == 422
    mixed = frames(person(1), count=2) + frames(person(2), count=2)
    c = client.post(f"{FACE}/challenge", headers=employee).json()
    assert client.post(f"{FACE}/enrol", json={"challenge_id": c["challenge_id"], "frames": mixed}, headers=employee).status_code == 422
    c = client.post(f"{FACE}/challenge", headers=employee).json()
    assert client.post(f"{FACE}/enrol", json={"challenge_id": c["challenge_id"], "frames": [[1.0] * 5] * 3}, headers=employee).status_code == 422


def test_challenge_belongs_to_the_person_who_asked(client, employee, manager_lhr):
    challenge = client.post(f"{FACE}/challenge", headers=employee).json()
    stolen = client.post(f"{FACE}/enrol", json={"challenge_id": challenge["challenge_id"], "frames": frames(person(5))}, headers=manager_lhr)
    assert stolen.status_code == 409


def test_one_face_one_account_and_hr_is_told(client, employee, manager_lhr, hr):
    assert capture(client, employee, person(1)).status_code == 200
    clash = capture(client, manager_lhr, person(1), seed=7)
    assert clash.status_code == 409 and "already enrolled" in clash.text
    notes = client.get(f"{API}/notifications", params={"tab": "alerts"}, headers=hr).json()["items"]
    assert any(n["kind"] == "face_duplicate" for n in notes)
    assert capture(client, manager_lhr, person(3)).status_code == 200


def test_mismatch_raises_an_alert_and_an_audit_entry(client, employee, hr, admin):
    capture(client, employee, person(1))
    capture(client, employee, person(2), target="verify")
    assert any(n["kind"] == "face_mismatch" for n in client.get(f"{API}/notifications", params={"tab": "alerts"}, headers=hr).json()["items"])
    audit = client.get(f"{API}/audit-logs", params={"action": "face_mismatch"}, headers=admin).json()
    assert audit["total"] == 1


def test_verify_needs_an_enrolled_face(client, employee):
    assert capture(client, employee, person(1), target="verify").status_code == 409


def test_branch_face_rule_controls_check_in(client, admin, employee, clock):
    clock.set("2026-12-16 09:05")  # a Wednesday
    lhr = branch_id(client, admin, "LHR")
    assert client.patch(f"{API}/branches/{lhr}", json={"face_mode": "face"}, headers=admin).status_code == 200
    assert client.get(f"{API}/attendance/today", headers=employee).json()["face_mode"] == "face"

    refused = client.post(f"{API}/attendance/check-in", json={}, headers=employee)
    assert refused.status_code == 403 and "face" in refused.text.lower()

    capture(client, employee, person(1))
    wrong = capture(client, employee, person(2), target="verify").json()
    assert wrong["face_token"] is None
    token = capture(client, employee, person(1), target="verify").json()["face_token"]
    ok = client.post(f"{API}/attendance/check-in", json={"face_token": token}, headers=employee)
    assert ok.status_code == 200 and ok.json()["check_in_source"] == "face"

    assert client.post(f"{API}/attendance/check-out", headers=employee).status_code == 403
    token = capture(client, employee, person(1), target="verify").json()["face_token"]
    out = client.post(f"{API}/attendance/check-out", json={"face_token": token}, headers=employee)
    assert out.status_code == 200 and out.json()["check_out_source"] == "face"


def test_face_or_button_allows_both(client, admin, employee, clock):
    clock.set("2026-12-16 09:05")
    lhr = branch_id(client, admin, "LHR")
    client.patch(f"{API}/branches/{lhr}", json={"face_mode": "face_or_button"}, headers=admin)
    ok = client.post(f"{API}/attendance/check-in", json={}, headers=employee)
    assert ok.status_code == 200 and ok.json()["check_in_source"] == "manual"


def test_someone_elses_token_does_not_work(client, admin, employee, manager_lhr, clock):
    clock.set("2026-12-16 09:05")
    lhr = branch_id(client, admin, "LHR")
    client.patch(f"{API}/branches/{lhr}", json={"face_mode": "face"}, headers=admin)
    capture(client, manager_lhr, person(3))
    token = capture(client, manager_lhr, person(3), target="verify").json()["face_token"]
    assert client.post(f"{API}/attendance/check-in", json={"face_token": token}, headers=employee).status_code == 403
    assert client.post(f"{API}/attendance/check-in", json={"face_token": "nonsense"}, headers=employee).status_code == 403


def test_hr_sees_enrolment_and_can_reset(client, employee, hr, manager_lhr):
    capture(client, employee, person(1))
    rows = client.get(f"{FACE}/enrolment", headers=hr).json()
    me = next(r for r in rows if r["employee_name"] == "Hira Javed")
    assert me["enrolled"] is True
    assert client.delete(f"{FACE}/{me['employee_id']}", headers=employee).status_code == 403
    assert client.delete(f"{FACE}/{me['employee_id']}", headers=hr).status_code == 204
    assert client.delete(f"{FACE}/{me['employee_id']}", headers=hr).status_code == 404
    assert client.get(f"{FACE}/me", headers=employee).json()["enrolled"] is False
    assert capture(client, employee, person(2)).status_code == 200  # can enrol again


def test_kiosk_checks_in_then_out_and_ignores_strangers(client, admin, employee, manager_lhr, clock):
    clock.set("2026-12-16 09:05")
    capture(client, employee, person(1))
    emp = find_employee(client, admin, "employee@dempo.test")

    def punch(base, seed=11):
        c = client.post(f"{FACE}/kiosk/challenge", headers=manager_lhr).json()
        return client.post(f"{FACE}/kiosk/punch", json={"challenge_id": c["challenge_id"], "frames": frames(base, seed=seed)}, headers=manager_lhr)

    stranger = punch(person(9)).json()
    assert stranger["recognised"] is False
    first = punch(person(1)).json()
    assert first["recognised"] and first["action"] == "check_in" and first["employee_name"] == emp["full_name"]
    assert first["message"].startswith("Welcome") and "on time" in first["message"]  # 09:05 is inside the grace period
    clock.set("2026-12-16 18:02")
    second = punch(person(1), seed=12).json()
    assert second["action"] == "check_out" and "Goodbye" in second["message"] and "worked 8 h" in second["message"]
    third = punch(person(1), seed=13).json()
    assert third["recognised"] and third["action"] is None and "already checked out" in third["message"]
    assert client.post(f"{FACE}/kiosk/challenge", headers=employee).status_code == 403
