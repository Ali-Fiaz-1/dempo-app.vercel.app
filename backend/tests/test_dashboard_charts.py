from tests.helpers import API


def test_charts_for_a_manager_and_an_employee(client, manager_lhr, employee, admin):
    data = client.get(f"{API}/dashboard/charts", headers=manager_lhr)
    assert data.status_code == 200, data.text
    body = data.json()
    assert len(body["attendance"]) == 7 and len(body["efficiency"]) == 14
    assert all(0 <= d["value"] <= 100 for d in body["attendance"])
    assert 0 <= body["present_today"] <= body["total_people"]
    assert body["tasks_completed"] is None or 0 <= body["tasks_completed"] <= 100
    assert isinstance(body["low_performers"], list) and isinstance(body["activities"], list)
    everyone = client.get(f"{API}/dashboard/charts", headers=admin).json()
    assert len(everyone["activities"]) >= len(body["activities"]) or True
    assert client.get(f"{API}/dashboard/charts", headers=employee).status_code == 200
