"""EMPL-05: employee documents (PDF, JPG, PNG; up to 10 MB each; up to 50 files)."""

from app.core.config import settings
from tests.helpers import API, find_employee

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 40


def upload(client, headers, employee_id, name="contract.pdf", data=PDF, title=None, mime="application/octet-stream"):
    return client.post(
        f"{API}/employees/{employee_id}/documents", files={"file": (name, data, mime)}, data={"title": title} if title else None, headers=headers
    )


def hira(client, headers):
    return find_employee(client, headers, "employee@dempo.test")["id"]


def test_hr_uploads_lists_downloads_and_deletes(client, hr, admin):
    person = hira(client, hr)
    created = upload(client, hr, person, "contract.pdf", PDF, title="Employment contract")
    assert created.status_code == 201, created.text
    doc = created.json()
    assert doc["title"] == "Employment contract" and doc["content_type"] == "application/pdf"
    assert doc["size_bytes"] == len(PDF) and doc["uploaded_by"]["full_name"] == "Sana Malik"

    assert upload(client, admin, person, "photo.png", PNG).json()["title"] == "photo.png"  # the title defaults to the file name
    assert upload(client, hr, person, "scan.jpeg", JPG).status_code == 201
    listed = client.get(f"{API}/employees/{person}/documents", headers=hr).json()
    assert [d["filename"] for d in listed] == ["scan.jpeg", "photo.png", "contract.pdf"]  # newest first

    download = client.get(f"{API}/employees/{person}/documents/{doc['id']}/download", headers=hr)
    assert download.status_code == 200 and download.content == PDF
    assert download.headers["content-type"] == "application/pdf" and "attachment" in download.headers["content-disposition"]
    assert download.headers["x-content-type-options"] == "nosniff"

    assert client.delete(f"{API}/employees/{person}/documents/{doc['id']}", headers=hr).status_code == 204
    assert client.get(f"{API}/employees/{person}/documents/{doc['id']}/download", headers=hr).status_code == 404
    assert len(client.get(f"{API}/employees/{person}/documents", headers=hr).json()) == 2


def test_employee_sees_only_their_own_documents(client, hr, employee, manager_lhr):
    mine, theirs = hira(client, hr), find_employee(client, hr, "ahmed.hassan@dempo.test")["id"]
    own_doc = upload(client, hr, mine).json()
    other_doc = upload(client, hr, theirs, "other.pdf").json()

    assert [d["id"] for d in client.get(f"{API}/employees/{mine}/documents", headers=employee).json()] == [own_doc["id"]]
    assert client.get(f"{API}/employees/{mine}/documents/{own_doc['id']}/download", headers=employee).content == PDF
    assert client.get(f"{API}/employees/{theirs}/documents", headers=employee).status_code == 404
    assert client.get(f"{API}/employees/{theirs}/documents/{other_doc['id']}/download", headers=employee).status_code == 404
    assert client.get(f"{API}/employees/{mine}/documents", headers=manager_lhr).status_code == 404  # a branch manager has no access


def test_employee_and_manager_cannot_upload_or_delete(client, hr, employee, manager_lhr):
    person = hira(client, hr)
    doc = upload(client, hr, person).json()
    assert upload(client, employee, person).status_code == 403
    assert upload(client, manager_lhr, person).status_code == 403
    assert client.delete(f"{API}/employees/{person}/documents/{doc['id']}", headers=employee).status_code == 403
    assert client.delete(f"{API}/employees/{person}/documents/{doc['id']}", headers=manager_lhr).status_code == 403


def test_only_pdf_jpg_png_that_match_their_content(client, hr):
    person = hira(client, hr)
    assert upload(client, hr, person, "run.exe", b"MZ" + b"\x00" * 40).status_code == 422
    assert upload(client, hr, person, "notes.txt", b"hello").status_code == 422
    assert upload(client, hr, person, "fake.pdf", b"MZ\x90\x00 this is a program").status_code == 422  # renamed program
    assert upload(client, hr, person, "photo.png", PDF).status_code == 422  # a PDF named .png
    assert upload(client, hr, person, "empty.pdf", b"").status_code == 422
    assert upload(client, hr, person, "no_extension", PDF).status_code == 422


def test_size_and_count_limits(client, hr, monkeypatch):
    person = hira(client, hr)
    monkeypatch.setattr(settings, "max_document_mb", 1)
    assert upload(client, hr, person, "big.pdf", PDF + b"0" * (1024 * 1024)).status_code == 422
    assert upload(client, hr, person, "ok.pdf", PDF + b"0" * 1000).status_code == 201

    monkeypatch.setattr(settings, "max_documents_per_employee", 2)
    assert upload(client, hr, person, "second.pdf").status_code == 201
    third = upload(client, hr, person, "third.pdf")
    assert third.status_code == 409 and "at most 2" in third.json()["detail"]


def test_file_names_are_cleaned(client, hr):
    person = hira(client, hr)
    assert upload(client, hr, person, "../../etc/evil.pdf").json()["filename"] == "evil.pdf"
    assert upload(client, hr, person, "C:\\Users\\x\\my résumé (1).pdf").json()["filename"] == "my résumé _1_.pdf"


def test_documents_of_unknown_employee_or_document(client, hr):
    nobody = "00000000-0000-0000-0000-000000000000"
    assert upload(client, hr, nobody).status_code == 404
    assert client.get(f"{API}/employees/{hira(client, hr)}/documents/{nobody}/download", headers=hr).status_code == 404


def test_document_actions_are_audited(client, hr, admin):
    person = hira(client, hr)
    doc = upload(client, hr, person).json()
    client.get(f"{API}/employees/{person}/documents/{doc['id']}/download", headers=hr)
    client.delete(f"{API}/employees/{person}/documents/{doc['id']}", headers=hr)
    actions = [a["action"] for a in client.get(f"{API}/audit-logs?page_size=100", headers=admin).json()["items"]]
    assert {"document_uploaded", "document_downloaded", "document_deleted"} <= set(actions)
