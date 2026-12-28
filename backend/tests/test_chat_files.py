"""Files in chat: type checked from the content, 5 MB limit, private DMs stay private."""

from tests.helpers import API, find_user

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def send(client, headers, filename="pic.png", data=PNG, **form):
    return client.post(f"{API}/chat/messages/file", files={"file": (filename, data)}, data={"channel": "all", **form}, headers=headers)


def test_send_and_download_a_picture_in_everyone(client, employee, hr):
    sent = send(client, employee, body="the plan")
    assert sent.status_code == 201, sent.text
    att = sent.json()["attachment"]
    assert att["filename"] == "pic.png" and att["is_image"] is True and att["size_bytes"] == len(PNG)
    listed = client.get(f"{API}/chat/messages?channel=all", headers=hr).json()
    assert listed[-1]["attachment"]["id"] == att["id"] and listed[-1]["body"] == "the plan"
    got = client.get(f"{API}/chat/messages/{sent.json()['id']}/file", headers=hr)
    assert got.status_code == 200 and got.content == PNG and got.headers["content-type"] == "image/png"
    assert "attachment" in got.headers["content-disposition"] and got.headers["x-content-type-options"] == "nosniff"


def test_a_file_alone_is_fine_and_a_text_only_message_has_no_attachment(client, employee):
    sent = send(client, employee)
    assert sent.status_code == 201 and sent.json()["body"] == ""
    plain = client.post(f"{API}/chat/messages", json={"channel": "all", "body": "hi"}, headers=employee).json()
    assert plain["attachment"] is None


def test_wrong_files_are_refused(client, employee):
    assert send(client, employee, "virus.exe", b"MZ\x90\x00").status_code == 422
    assert send(client, employee, "fake.png", b"not really a picture").status_code == 422
    assert send(client, employee, "empty.pdf", b"").status_code == 422
    assert send(client, employee, "big.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024)).status_code == 422
    assert send(client, employee, "notes.txt", b"\xff\xfe\x00bad").status_code == 422
    assert send(client, employee, "notes.txt", "hello سلام".encode()).status_code == 201
    assert send(client, employee, "sheet.xlsx", b"PK\x03\x04rest").status_code == 201
    assert send(client, employee, "p.webp", b"RIFF\x00\x00\x00\x00WEBPVP8 ").status_code == 201


def test_direct_message_files_are_private_even_from_the_super_admin(client, hr, employee, admin, manager_lhr):
    hira = find_user(client, hr, "employee@dempo.test")
    sent = send(client, hr, "report.pdf", b"%PDF-1.4 secret", channel="dm", recipient_id=hira["id"])
    assert sent.status_code == 201, sent.text
    url = f"{API}/chat/messages/{sent.json()['id']}/file"
    assert client.get(url, headers=employee).status_code == 200
    assert client.get(url, headers=hr).status_code == 200
    assert client.get(url, headers=admin).status_code == 404
    assert client.get(url, headers=manager_lhr).status_code == 404


def test_branch_files_stay_in_the_branch(client, manager_lhr, manager_khi, employee):
    sent = send(client, manager_lhr, channel="branch")
    assert sent.status_code == 201
    url = f"{API}/chat/messages/{sent.json()['id']}/file"
    assert client.get(url, headers=employee).status_code == 200  # Lahore employee
    assert client.get(url, headers=manager_khi).status_code == 404


def test_deleting_the_message_deletes_the_file(client, employee):
    sent = send(client, employee).json()
    assert client.delete(f"{API}/chat/messages/{sent['id']}", headers=employee).status_code == 204
    assert client.get(f"{API}/chat/messages/{sent['id']}/file", headers=employee).status_code == 404
