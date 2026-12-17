"""Part 5.2: acceptance checks for the requirements that can be tested through the API (Annex B IDs in the names).
Usage (repo root, API with demo data on http://localhost:8011):  python tools/acceptance.py [base_url]"""
import random, re, sys, uuid, datetime as dt
import httpx

B = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8011"
pw = re.search(r"SEED_PASSWORD=(.*)", open("backend/.env.example").read()).group(1).strip().strip("\"'")
c = httpx.Client(base_url=B + "/api/v1", timeout=90)
results = []


def check(rid, what, ok, note=""):
    results.append((rid, what, bool(ok), note))
    print(("PASS " if ok else "FAIL ") + rid + " " + what + (" -> " + str(note) if not ok and note else ""))


def login(email, password=None):
    r = c.post("/auth/login", json={"email": email, "password": password or pw})
    return r, ({"Authorization": "Bearer " + r.json()["access_token"]} if r.status_code == 200 else None)


_, adm = login("admin@dempo.test"); _, hr = login("hr@dempo.test")
_, mgl = login("manager.lahore@dempo.test"); _, emp = login("employee@dempo.test")
G = lambda p, h, **k: c.get(p, headers=h, **k)
items = lambda r: (r.json().get("items", []) if isinstance(r.json(), dict) else r.json()) if r.status_code == 200 else []

# AUTH
BR = next(b["id"] for b in G("/branches", adm).json() if b["name"].startswith("Lahore"))
tag = uuid.uuid4().hex[:6]
r = c.post("/users", headers=adm, json={"email": f"acc{tag}@dempo.test", "full_name": "Acc Test", "role_key": "employee", "branch_id": BR})
check("AUTH-01", "Super Admin creates a user", r.status_code in (200, 201), r.text[:120])
r2 = c.post("/users", headers=adm, json={"email": f"acc{tag}@dempo.test", "full_name": "Dup", "role_key": "employee", "branch_id": BR})
check("AUTH-01", "duplicate email rejected", r2.status_code in (400, 409, 422), r2.status_code)
r = c.post("/users", headers=hr, json={"email": f"acc2{tag}@dempo.test", "full_name": "Acc Two", "role_key": "super_admin", "branch_id": BR})
check("AUTH-01", "HR cannot create an admin", r.status_code in (400, 403), r.status_code)
r = c.post("/auth/login", json={"email": "employee@dempo.test", "password": "Wrong#1234"})
check("AUTH-02", "wrong password refused", r.status_code == 401, r.status_code)
r = c.post("/auth/login", json={"email": "nobody@dempo.test", "password": "Wrong#1234"})
check("AUTH-03", "unknown user refused with same message class", r.status_code in (401, 423), r.status_code)
check("AUTH-04", "employee refused a manager function (create branch)", c.post("/branches", headers=emp, json={"name": "x", "code": "XX", "city": "x"}).status_code == 403)
check("AUTH-04", "employee refused user list", G("/users", emp).status_code == 403)
lahore = {e["branch"]["name"] for e in items(G("/employees?page_size=50", mgl))}
check("AUTH-04", "Lahore manager sees only own branch employees", lahore and lahore <= {"Lahore Head Office"}, lahore)
karachi_emp = [e for e in items(G("/employees?page_size=50", adm)) if e["branch"]["name"] == "Karachi Branch"]
if karachi_emp:
    check("AUTH-04", "Lahore manager cannot open a Karachi employee", G(f"/employees/{karachi_emp[0]['id']}", mgl).status_code in (403, 404))
r = c.post("/auth/change-password", headers=emp, json={"current_password": pw, "new_password": "weak"})
check("AUTH-09", "weak password rejected", r.status_code in (400, 422), r.status_code)
logs = items(G("/audit-logs?page_size=50", adm)); acts = {l.get("action") for l in logs}
check("AUTH-07", "audit log has login entries", any("login" in str(a) for a in acts), sorted(map(str, acts))[:6])
check("AUTH-07", "employee cannot read audit log", G("/audit-logs", emp).status_code == 403)
u = items(G("/users", adm, params={"search": f"acc{tag}"}))
check("AUTH-01", "user search finds exactly the new user", [x["email"] for x in u] == [f"acc{tag}@dempo.test"], len(u))
v = items(G("/users", adm, params={"search": "hr@dempo.test"}))  # an account that can sign in
check("AUTH-08", "found the account to deactivate", [x["email"] for x in v] == ["hr@dempo.test"], len(v))
if len(v) == 1:
    r = c.post(f"/users/{v[0]['id']}/deactivate", headers=adm); check("AUTH-08", "deactivate user", r.status_code in (200, 204), r.status_code)
    check("AUTH-08", "a deactivated user is refused at sign-in", login("hr@dempo.test")[0].status_code in (401, 403))
    check("AUTH-08", "their open session stops too", G("/employees", hr).status_code in (401, 403))
    r = c.post(f"/users/{v[0]['id']}/activate", headers=adm); check("AUTH-08", "reactivate user", r.status_code in (200, 204), r.status_code)
    r, hr = login("hr@dempo.test"); check("AUTH-08", "the user can sign in again", r.status_code == 200, r.status_code)

# EMPL
rows = items(G("/employees?page_size=50", adm))
check("EMPL-01", "employee list returns rows", len(rows) >= 20, len(rows))
name = rows[0]["full_name"].split()[0]
def search(text):
    return items(G("/employees", adm, params={"search": text, "page_size": 50}))


hit = search(name)
check("EMPL-01", "search by name returns only matches", hit and len(hit) < len(rows) and all(name.lower() in (e["full_name"] + e["email"]).lower() for e in hit), len(hit))
code = rows[0]["employee_code"]
check("EMPL-01", "search by employee ID returns one person", [e["employee_code"] for e in search(code)] == [code])
check("EMPL-01", "a search with no match returns nothing", search("zzz-no-such-person") == [])
bid = rows[0]["branch"]["id"]
r = c.post("/employees", headers=hr, json={"full_name": "Bad Email", "email": "not-an-email", "branch_id": bid, "status": "active"})
check("EMPL-02", "invalid email rejected", r.status_code == 422, r.status_code)
r = c.post("/employees", headers=hr, json={"full_name": "Bad Cnic", "email": f"bc{tag}@dempo.test", "branch_id": bid, "cnic": "123", "status": "active"})
check("EMPL-02", "invalid CNIC rejected", r.status_code == 422, r.status_code)
r = c.post("/employees", headers=hr, json={"full_name": "Good Person", "email": f"gp{tag}@dempo.test", "branch_id": bid, "cnic": "35202-1234567-1", "status": "active"})
check("EMPL-02", "valid employee created", r.status_code in (200, 201), r.text[:150])
eid = r.json().get("id") if r.status_code in (200, 201) else None
if eid:
    d = G(f"/employees/{eid}", adm).json()
    check("EMPL-02", "CNIC readable by HR/admin", d.get("cnic") == "35202-1234567-1", d.get("cnic"))
    dm = G(f"/employees/{eid}", mgl)
    check("EMPL-02", "CNIC masked for a manager", dm.status_code == 200 and "*" in str(dm.json().get("cnic")) and "1234567" not in dm.text, dm.status_code)
check("EMPL-04", "departments list", G("/departments", adm).status_code == 200)

# ATND
check("ATND-01", "shifts exist", len(items(G("/shifts", adm))) >= 1)
today = dt.date.today()
r = G("/attendance/calendar", emp, params={"month": today.strftime("%Y-%m")})
check("ATND-07", "monthly calendar for the employee", r.status_code == 200, r.status_code)
check("ATND-07", "daily summary for HR", G("/attendance/daily", hr).status_code == 200)
hd = (today + dt.timedelta(days=random.randint(150, 600))).isoformat()
r = c.post("/holidays", headers=hr, json={"holiday_date": hd, "name": "Acc Holiday"}); check("ATND-08", "HR adds a holiday", r.status_code in (200, 201), r.text[:100])
check("ATND-08", "holiday appears in the list", any(h["name"] == "Acc Holiday" for h in items(G("/holidays", hr, params={"year": hd[:4]}))))
hid = next((h["id"] for h in items(G("/holidays", hr, params={"year": hd[:4]})) if h["name"] == "Acc Holiday"), None)
if hid: c.delete(f"/holidays/{hid}", headers=hr)
start_d = today + dt.timedelta(days=random.randint(60, 900))
start = start_d.isoformat()
end = (start_d + dt.timedelta(days=6)).isoformat()  # a whole week always has working days (a single random day can be a weekly off)
r = c.post("/leave/requests", headers=emp, json={"leave_type": "annual", "start_date": start, "end_date": end, "reason": "acc"})
check("ATND-09", "employee requests leave", r.status_code in (200, 201), r.text[:150])
if r.status_code in (200, 201):
    lid = r.json()["id"]
    check("ATND-09", "employee cannot approve own leave", c.post(f"/leave/requests/{lid}/approve", headers=emp).status_code == 403)
    ra = c.post(f"/leave/requests/{lid}/approve", headers=mgl, json={})
    check("ATND-09", "manager approves leave", ra.status_code in (200, 204), ra.text[:120])
r = c.post("/leave/requests", headers=emp, json={"leave_type": "annual", "start_date": start, "end_date": (today + dt.timedelta(days=20)).isoformat()})
check("ATND-09", "end before start rejected", r.status_code in (400, 422), r.status_code)

# TASK
me_e = next(e for e in rows if e["email"] == "employee@dempo.test")
r = c.post("/tasks", headers=mgl, json={"title": "Acc task", "assignee_id": me_e["id"], "due_at": (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(days=2)).isoformat() + "Z", "priority": "high"})
check("TASK-01", "manager assigns a task", r.status_code in (200, 201), r.text[:150])
if r.status_code in (200, 201):
    t = r.json()["id"]
    check("TASK-02", "employee sees the task", any(x["id"] == t for x in items(G("/tasks", emp))))
    m = c.post(f"/tasks/{t}/move", headers=emp, json={"to": "in_progress"}); check("TASK-02", "employee moves it", m.status_code in (200, 204), m.text[:100])
    check("TASK-03", "comment added", c.post(f"/tasks/{t}/comments", headers=emp, json={"body": "ok"}).status_code in (200, 201))
    check("TASK-04", "task stats", G("/tasks/stats", mgl).status_code == 200)
    c.delete(f"/tasks/{t}", headers=mgl)

# DASH / SCOR / REPT / ALRT
check("DASH-01", "admin dashboard summary", G("/dashboard/summary", adm).status_code == 200)
check("DASH-02", "employee own dashboard", G("/dashboard/me", emp).status_code == 200)
check("DASH-03", "HR dashboard", G("/dashboard/hr", hr).status_code == 200)
check("SCOR-01", "score rules readable", G("/score-rules", adm).status_code == 200)
rk = G("/scores/rankings", adm, params={"period": "week"}); check("SCOR-06", "rankings (week)", rk.status_code == 200 and "top" in rk.json())
check("SCOR-05", "employee sees own score", G("/scores/me", emp).status_code == 200)
check("SCOR-05", "employee cannot see another's score", G(f"/scores/employee/{rows[3]['id']}", emp).status_code in (403, 404))
for k in ("performance", "attendance", "tasks", "posture", "branches"):
    r = G(f"/reports/{k}", adm); check("REPT-01", f"report {k}", r.status_code == 200, r.status_code)
MAGIC = {"csv": b"\xef\xbb\xbf", "xlsx": b"PK", "pdf": b"%PDF"}
for fmt in MAGIC:
    r = G("/reports/performance/export", adm, params={"format": fmt}); check("REPT-04", f"export {fmt}", r.status_code == 200 and r.content.startswith(MAGIC[fmt]), r.status_code)
check("REPT-04", "employee report holds only their own data", G("/reports/employee", emp).json().get("summary", "").startswith("1 employees"))
check("ALRT-01", "alerts list", G("/alerts", adm).status_code == 200)
mine = items(G("/alerts", emp, params={"page_size": 50}))
check("ALRT-06", "an employee sees only their own alerts", all(a.get("employee_name") in (None, "Hira Javed") for a in mine), {a.get("employee_name") for a in mine})
check("AGNT-01", "suggestions list", G("/suggestions", adm).status_code == 200)
r = c.post("/suggestions/run", headers=adm); check("AGNT-01", "suggestions run", r.status_code in (200, 201), r.text[:100])
check("NFR-08", "health page", httpx.get(B + "/health").status_code == 200)
check("ANNC-01", "announcements list", G("/announcements", emp).status_code == 200)
check("ALRT-09", "notifications + unread count", G("/notifications/unread-count", emp).status_code == 200)

bad = [r for r in results if not r[2]]
print(f"\n{len(results)-len(bad)}/{len(results)} passed"); [print("  FAIL", *b[:2], b[3]) for b in bad]
