import hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import WRITE_ROLES, api_error, get_current_user, require_project_role
from app.models import Evidence, Paper, ProjectRole, TextBlock, Upload, User
from app.schemas.paper import PaperListOut, PaperOut, PaperPageOut, PaperSearchOut, PaperUploadCreate, PaperUploadOut, UploadInstruction
from app.services.authorization import authorize_paper
from app.services.pagination import decode_cursor, encode_cursor
from app.services.pdf_ranges import parse_range
from app.services.storage import LocalStorage
from app.services.upload_service import complete_upload, create_upload, receive_upload

router = APIRouter(tags=["Papers"])


@router.post("/projects/{project_id}/papers", response_model=PaperUploadOut, status_code=201)
def create_paper_upload(
    project_id: UUID, payload: PaperUploadCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    membership=Depends(require_project_role(*WRITE_ROLES)), current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    if payload.content_type.lower() != "application/pdf":
        raise api_error(400, "INVALID_CONTENT_TYPE", "Only PDF uploads are supported")
    paper, upload = create_upload(db, project_id, current_user.id, payload, idempotency_key)
    return PaperUploadOut(paper=paper, upload=UploadInstruction(
        url=f"/v1/uploads/{paper.id}", method="PUT", headers={"Content-Type": "application/pdf"}, expires_at=upload.expires_at,
    ))


@router.get("/projects/{project_id}/papers", response_model=PaperListOut)
def list_papers(project_id: UUID, cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100),
                membership=Depends(require_project_role(ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)), db: Session = Depends(get_db)):
    query = db.query(Paper).filter(Paper.project_id == project_id).order_by(Paper.created_at.desc(), Paper.id)
    if cursor:
        query = query.filter(Paper.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    next_cursor = str(items[-1].id) if len(items) > limit else None
    return PaperListOut(items=items[:limit], next_cursor=next_cursor)


@router.put("/uploads/{upload_id}", response_model=PaperOut, status_code=202)
async def put_paper_upload(upload_id: UUID, request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paper = authorize_paper(db, current_user, upload_id, write=True)
    upload = db.query(Upload).filter(Upload.paper_id == paper.id).one_or_none()
    if upload is None:
        raise api_error(404, "NOT_FOUND", "Upload not found")
    expires_at = upload.expires_at if upload.expires_at.tzinfo else upload.expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise api_error(410, "UPLOAD_EXPIRED", "Upload has expired")
    return await receive_upload(db, upload, request)


@router.post("/uploads/{upload_id}/complete", response_model=PaperOut, status_code=202)
def complete_paper_upload(upload_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paper = authorize_paper(db, current_user, upload_id, write=True)
    upload = db.query(Upload).filter(Upload.paper_id == paper.id).one_or_none()
    if upload is None:
        raise api_error(404, "NOT_FOUND", "Upload not found")
    return complete_upload(db, upload, current_user.id)


@router.get("/papers/{paper_id}", response_model=PaperOut)
def get_paper(paper_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return authorize_paper(db, current_user, paper_id)


@router.delete("/papers/{paper_id}", status_code=204)
def delete_paper(paper_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paper = authorize_paper(db, current_user, paper_id, write=True)
    LocalStorage().delete(paper)
    db.query(TextBlock).filter(TextBlock.paper_id == paper.id).delete()
    db.delete(paper)
    db.commit()
    return Response(status_code=204)


@router.post("/papers/{paper_id}/reparse", response_model=PaperOut, status_code=202)
def reparse_paper(paper_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paper = authorize_paper(db, current_user, paper_id, write=True)
    upload = db.query(Upload).filter(Upload.paper_id == paper.id).one_or_none()
    if upload is None or upload.status != "completed":
        raise api_error(400, "UPLOAD_INCOMPLETE", "No completed PDF is available")
    db.query(Evidence).filter(Evidence.paper_id == paper.id).update({Evidence.anchor_status: "needs_recheck"}, synchronize_session=False)
    # A new durable job is required for each parse version; remove the old completed
    # job's idempotency key rather than reusing it.
    from app.models import Job
    db.query(Job).filter(Job.idempotency_key == f"parse-paper:{upload.id}").update({Job.idempotency_key: None}, synchronize_session=False)
    paper.parse_status = "queued"
    db.commit()
    return complete_upload(db, upload, current_user.id)


@router.get("/papers/{paper_id}/pages/{page_number}", response_model=PaperPageOut)
def get_paper_page(paper_id: UUID, page_number: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paper = authorize_paper(db, current_user, paper_id)
    if page_number < 1 or page_number > paper.page_count:
        raise api_error(404, "NOT_FOUND", "Page not found")
    blocks = db.query(TextBlock).filter(TextBlock.paper_id == paper.id, TextBlock.page_number == page_number, TextBlock.parse_version == paper.parse_version).order_by(TextBlock.block_index).all()
    return PaperPageOut(paper_id=paper.id, page_number=page_number, blocks=blocks)


@router.get("/papers/{paper_id}/content")
def get_paper_content(paper_id: UUID, range_header: str | None = Header(default=None, alias="Range"), if_range: str | None = Header(default=None, alias="If-Range"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paper = authorize_paper(db, current_user, paper_id)
    path = LocalStorage().path_for(paper)
    if path is None or not path.is_file():
        raise api_error(404, "NOT_FOUND", "Paper content not found")
    size = path.stat().st_size
    etag = '"' + hashlib.sha256(f"{paper.id}:{paper.storage_key}:{size}".encode()).hexdigest()[:32] + '"'
    selected = parse_range(range_header, size, if_range=if_range, etag=etag)
    with path.open("rb") as source:
        if selected is None:
            data = source.read()
        else:
            source.seek(selected.start)
            data = source.read(selected.end - selected.start + 1)
    headers = {"Accept-Ranges": "bytes", "ETag": etag, "Cache-Control": "private, no-cache"}
    if selected is not None:
        headers["Content-Range"] = f"bytes {selected.start}-{selected.end}/{size}"
        return Response(data, status_code=206, headers=headers, media_type="application/pdf")
    return Response(data, headers=headers, media_type="application/pdf")


@router.get("/papers/{paper_id}/search", response_model=PaperSearchOut)
def search_paper(paper_id: UUID, q: str = Query(min_length=1, max_length=500), cursor: str | None = None, limit: int = Query(default=20, ge=1, le=100), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    paper = authorize_paper(db, current_user, paper_id)
    query = db.query(TextBlock).filter(TextBlock.paper_id == paper.id, TextBlock.parse_version == paper.parse_version, TextBlock.text.contains(q)).order_by(TextBlock.page_number, TextBlock.block_index)
    decoded = decode_cursor(cursor, int, int)
    if decoded:
        page_number, block_index = decoded
        query = query.filter(or_(
            TextBlock.page_number > page_number,
            and_(TextBlock.page_number == page_number, TextBlock.block_index > block_index),
        ))
    items = query.limit(limit + 1).all()
    page_items = items[:limit]
    next_cursor = encode_cursor(page_items[-1].page_number, page_items[-1].block_index) if len(items) > limit else None
    return PaperSearchOut(items=page_items, next_cursor=next_cursor)
