from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import api_error, get_current_user, require_project_role
from app.models import Claim, Job, ProjectRole, Report, ReviewSession, User
from app.schemas.report import ReportCreate, ReportDownloadOut, ReportListOut, ReportOut
from app.services.authorization import authorize_report
from app.services.idempotency import remember, replay
from app.services.jobs import create_job
from app.services.report_service import EXTENSIONS, MEDIA_TYPES
from app.services.report_snapshot import create_report_record
from app.services.storage import LocalStorage

router = APIRouter(tags=["Reports"])
ALL_ROLES = (ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)
WRITE_ROLES = (ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer)


@router.post("/projects/{project_id}/reports", response_model=ReportOut, status_code=202)
def create_report(project_id: UUID, payload: ReportCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), membership=Depends(require_project_role(*WRITE_ROLES)), db: Session = Depends(get_db)):
    if payload.session_id is not None:
        session = db.get(ReviewSession, payload.session_id)
        if session is None or session.project_id != project_id:
            raise api_error(400, "INVALID_SESSION", "Review session must belong to the project")
    if payload.claim_id is not None:
        claim = db.get(Claim, payload.claim_id)
        if claim is None or claim.project_id != project_id:
            raise api_error(400, "INVALID_CLAIM", "Claim must belong to the report project")
    report = create_report_record(db, project_id, payload.session_id, payload.format, payload.include_resolved, current_user.id, idempotency_key, claim_id=payload.claim_id)
    create_job(db, "generate_report", {"report_id": str(report.id)}, project_id=project_id, created_by=current_user.id, idempotency_key=f"generate-report:{report.id}")
    db.commit()
    db.refresh(report)
    return report


@router.get("/projects/{project_id}/reports", response_model=ReportListOut)
def list_reports(project_id: UUID, cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100), membership=Depends(require_project_role(*ALL_ROLES)), db: Session = Depends(get_db)):
    query = db.query(Report).filter(Report.project_id == project_id).order_by(Report.version.desc(), Report.id)
    if cursor:
        query = query.filter(Report.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    return ReportListOut(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return authorize_report(db, current_user, report_id)


@router.get("/reports/{report_id}/preview")
def preview_report(report_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = authorize_report(db, current_user, report_id)
    if report.snapshot is None:
        raise api_error(409, "SNAPSHOT_NOT_READY", "Report snapshot is not available")
    return report.snapshot


@router.post("/reports/{report_id}/retry", response_model=ReportOut, status_code=202)
def retry_report(report_id: UUID, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = authorize_report(db, current_user, report_id, action="export")
    scope = f"report-retry:{current_user.id}:{report_id}"
    previous = replay(db, scope, idempotency_key, {})
    if previous is not None:
        return previous[1]
    report.status = "queued"
    report.error = None
    job = db.query(Job).filter(Job.idempotency_key == f"generate-report:{report.id}").one_or_none()
    if job is None:
        job = create_job(db, "generate_report", {"report_id": str(report.id)}, project_id=report.project_id, created_by=current_user.id, idempotency_key=f"generate-report:{report.id}")
    job.status = "queued"
    job.finished_at = None
    job.last_error = None
    job.next_run_at = datetime.now(timezone.utc)
    remember(db, scope, idempotency_key, {}, current_user.id, 202, report, str(report.id))
    db.commit()
    db.refresh(report)
    return report


@router.get("/reports/{report_id}/download", response_model=ReportDownloadOut)
def download_report(report_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = authorize_report(db, current_user, report_id, action="export")
    if report.status != "ready":
        raise api_error(409, "REPORT_NOT_READY", "Report is not ready for download")
    extension = EXTENSIONS[report.format]
    return ReportDownloadOut(url=f"/v1/reports/{report.id}/file", expires_at=datetime.now(timezone.utc) + timedelta(minutes=5), media_type=MEDIA_TYPES[report.format], file_name=f"prooftrace-report-v{report.version}.{extension}")


@router.get("/reports/{report_id}/file")
def download_report_file(report_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = authorize_report(db, current_user, report_id, action="export")
    if report.status != "ready" or not report.storage_key:
        raise api_error(409, "REPORT_NOT_READY", "Report is not ready for download")
    path = LocalStorage().path_for(report)
    if path is None or not path.is_file():
        raise api_error(404, "NOT_FOUND", "Report file not found")
    extension = EXTENSIONS[report.format]
    return FileResponse(path, media_type=MEDIA_TYPES[report.format], filename=f"prooftrace-report-v{report.version}.{extension}")
