"""Employee documents (EMPL-05). HR and the Super Admin upload and delete; the employee can see their own."""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, has_permission, require
from app.core.config import settings
from app.core.permissions import P
from app.models import Document, Employee, User
from app.schemas.documents import DocumentOut
from app.services import audit, documents

router = APIRouter(prefix="/employees", tags=["Employee documents"])

Manager = Annotated[User, Depends(require(P.EMPLOYEES_MANAGE))]


def _employee(db: Session, employee_id: uuid.UUID) -> Employee:
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    return employee


def _employee_for_reading(db: Session, user: User, employee_id: uuid.UUID) -> Employee:
    """HR and the Super Admin may read everyone's documents; everyone else only their own (404 otherwise)."""
    employee = _employee(db, employee_id)
    if not has_permission(user, P.EMPLOYEES_MANAGE) and employee.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    return employee


def _document(db: Session, employee_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    document = db.get(Document, document_id)
    if document is None or document.employee_id != employee_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    return document


@router.get("/{employee_id}/documents", response_model=list[DocumentOut], summary="Documents of an employee")
def list_documents(employee_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[DocumentOut]:
    _employee_for_reading(db, user, employee_id)
    rows = db.scalars(select(Document).where(Document.employee_id == employee_id).order_by(Document.created_at.desc())).unique()
    return [DocumentOut.model_validate(d) for d in rows]


@router.post("/{employee_id}/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED, summary="Upload a PDF, JPG or PNG (max 10 MB)")
def upload_document(
    employee_id: uuid.UUID, actor: Manager, request: Request, db: DbSession,
    file: Annotated[UploadFile, File(description="PDF, JPG or PNG")],
    title: Annotated[str | None, Form(max_length=150)] = None,
) -> DocumentOut:
    employee = _employee(db, employee_id)
    count = db.scalar(select(func.count()).select_from(Document).where(Document.employee_id == employee.id)) or 0
    if count >= settings.max_documents_per_employee:
        raise HTTPException(status.HTTP_409_CONFLICT, f"An employee can have at most {settings.max_documents_per_employee} documents.")
    data = file.file.read(documents.max_bytes() + 1)
    filename = documents.clean_filename(file.filename)
    content_type = documents.check_upload(filename, data)
    document = Document(
        employee_id=employee.id, title=(title or filename).strip()[:150], filename=filename, content_type=content_type,
        size_bytes=len(data), content=data, uploaded_by_id=actor.id,
    )
    db.add(document)
    db.flush()
    audit.record(
        db, "document_uploaded", user=actor, entity="document", entity_id=document.id,
        details={"employee": employee.employee_code, "file": filename, "bytes": len(data)}, request=request,
    )
    db.commit()
    db.refresh(document)
    return DocumentOut.model_validate(document)


@router.get("/{employee_id}/documents/{document_id}/download", summary="Download a document")
def download_document(employee_id: uuid.UUID, document_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession) -> Response:
    employee = _employee_for_reading(db, user, employee_id)
    document = _document(db, employee.id, document_id)
    audit.record(db, "document_downloaded", user=user, entity="document", entity_id=document.id, details={"employee": employee.employee_code}, request=request)
    db.commit()
    return Response(
        content=document.content, media_type=document.content_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(document.filename)}", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{employee_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a document")
def delete_document(employee_id: uuid.UUID, document_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> None:
    employee = _employee(db, employee_id)
    document = _document(db, employee.id, document_id)
    audit.record(
        db, "document_deleted", user=actor, entity="document", entity_id=document.id,
        details={"employee": employee.employee_code, "file": document.filename}, request=request,
    )
    db.delete(document)
    db.commit()
