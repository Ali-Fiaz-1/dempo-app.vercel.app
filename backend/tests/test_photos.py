"""Profile photos (AUTH-06, EMPL-02)."""

import base64

from tests.conftest import auth_headers
from tests.helpers import API, find_employee

# a real 1x1 PNG
PNG = base64.b64encode(
    bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000201a5f645400000000049454e44ae426082")
).decode()
PNG_URL = f"data:image/png;base64,{PNG}"


def test_user_sets_shows_and_removes_own_photo(client):
    emp = auth_headers(client, "employee@dempo.test")
    r = client.put(f"{API}/auth/me/photo", headers=emp, json={"image": PNG_URL})
    assert r.status_code == 200, r.text
    url = r.json()["avatar_url"]
    assert url.startswith("/api/v1/photos/")

    image = client.get(url)  # no sign-in needed: the address is the secret
    assert image.status_code == 200 and image.headers["content-type"] == "image/png" and image.content.startswith(b"\x89PNG")
    assert "immutable" in image.headers["cache-control"]

    admin = auth_headers(client, "admin@dempo.test")
    assert find_employee(client, admin, "employee@dempo.test")["photo_url"] == url  # the employee record shows it too

    new = client.put(f"{API}/auth/me/photo", headers=emp, json={"image": PNG_URL}).json()["avatar_url"]
    assert new != url and client.get(url).status_code == 404  # the old image is deleted when replaced

    r = client.delete(f"{API}/auth/me/photo", headers=emp)
    assert r.status_code == 200 and r.json()["avatar_url"] is None and client.get(new).status_code == 404


def test_only_real_small_images_are_accepted(client):
    emp = auth_headers(client, "employee@dempo.test")
    fake = base64.b64encode(b"<script>alert(1)</script>").decode()
    for bad in (f"data:image/png;base64,{fake}", "data:text/html;base64,PGI+", "https://evil.example/x.png", "not an image", f"data:image/svg+xml;base64,{PNG}"):
        assert client.put(f"{API}/auth/me/photo", headers=emp, json={"image": bad}).status_code == 422, bad
    big = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * (301 * 1024)).decode()
    r = client.put(f"{API}/auth/me/photo", headers=emp, json={"image": f"data:image/png;base64,{big}"})
    assert r.status_code == 422 and "300 KB" in r.text
    assert client.put(f"{API}/auth/me/photo", json={"image": PNG_URL}).status_code in (401, 403)
    assert client.get(f"{API}/photos/00000000-0000-0000-0000-000000000000").status_code == 404


def test_users_cannot_point_their_photo_at_any_web_address(client):
    emp = auth_headers(client, "employee@dempo.test")
    client.patch(f"{API}/auth/me", headers=emp, json={"avatar_url": "https://tracker.example/pixel.png"})
    assert client.get(f"{API}/auth/me", headers=emp).json()["avatar_url"] != "https://tracker.example/pixel.png"


def test_hr_sets_an_employee_photo_but_a_manager_cannot(client):
    hr = auth_headers(client, "hr@dempo.test")
    admin = auth_headers(client, "admin@dempo.test")
    person = find_employee(client, admin, "employee@dempo.test")
    r = client.put(f"{API}/employees/{person['id']}/photo", headers=hr, json={"image": PNG_URL})
    assert r.status_code == 200 and r.json()["photo_url"].startswith("/api/v1/photos/")
    assert client.get(f"{API}/auth/me", headers=auth_headers(client, "employee@dempo.test")).json()["avatar_url"] == r.json()["photo_url"]
    assert client.put(f"{API}/employees/{person['id']}/photo", headers=auth_headers(client, "employee@dempo.test"), json={"image": PNG_URL}).status_code == 403
    assert client.put(f"{API}/employees/{person['id']}/photo", headers=auth_headers(client, "manager.lahore@dempo.test"), json={"image": PNG_URL}).status_code == 403
    r = client.delete(f"{API}/employees/{person['id']}/photo", headers=hr)
    assert r.status_code == 200 and r.json()["photo_url"] is None
