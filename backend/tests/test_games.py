from tests.helpers import API


def test_only_possible_scores_are_saved(client, employee):
    def post(game, score):
        return client.post(f"{API}/games/score", json={"game": game, "score": score}, headers=employee)

    assert post("snake", 120).status_code == 200
    assert post("snake", 125).status_code == 422  # not a multiple of 10
    assert post("snake", 99_990).status_code == 422  # more than the board can give
    assert post("2048", 1_000).status_code == 200
    assert post("2048", 1_002).status_code == 422  # not a multiple of 4
    assert post("memory", 300).status_code == 200
    assert post("memory", 501).status_code == 422
    assert post("memory", 5).status_code == 422
    assert post("snake", 0).status_code == 422
    board = client.get(f"{API}/games", headers=employee).json()
    assert {b["game"]: b["my_best"] for b in board} == {"snake": 120, "2048": 1000, "memory": 300}


def test_the_company_can_switch_games_off(client, admin, employee):
    assert client.patch(f"{API}/settings", json={"games_enabled": False}, headers=admin).status_code == 200
    assert all(b["enabled"] is False for b in client.get(f"{API}/games", headers=employee).json())
    assert client.post(f"{API}/games/score", json={"game": "snake", "score": 50}, headers=employee).status_code == 403
    client.patch(f"{API}/settings", json={"games_enabled": True}, headers=admin)
    assert client.post(f"{API}/games/score", json={"game": "snake", "score": 50}, headers=employee).status_code == 200
