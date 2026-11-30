import os
import tempfile
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Job, Report
from app.models.types import utcnow

from .report_renderers.csv import render_csv
from .report_renderers.graph_png import render_graph_png
from .report_renderers.markdown import render_markdown
from .report_renderers.pdf import render_pdf
from .report_snapshot import build_snapshot, snapshot_hash
from .storage import LocalStorage

EXTENSIONS = {"markdown": "md", "csv": "csv", "pdf": "pdf", "graph_png": "png"}
MEDIA_TYPES = {"markdown": "text/markdown; charset=utf-8", "csv": "text/csv; charset=utf-8", "pdf": "application/pdf", "graph_png": "image/png"}


def render_report(report: Report) -> bytes:
    snapshot = report.snapshot or {}
    return {"markdown": render_markdown, "csv": render_csv, "pdf": render_pdf, "graph_png": render_graph_png}[report.format](snapshot)


def generate_report(report_id: UUID, db: Session) -> None:
    report = db.get(Report, report_id)
    if report is None:
        return
    report.status = "generating"
    report.error = None
    db.commit()
    try:
        if report.snapshot is None:
            report.snapshot = build_snapshot(report, db)
            report.snapshot_hash = snapshot_hash(report.snapshot)
        data = render_report(report)
        root = LocalStorage().root
        report_dir = root / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        destination = report_dir / f"{report.id}.{EXTENSIONS[report.format]}"
        descriptor, temporary = tempfile.mkstemp(prefix=f".{report.id}-", suffix=".part", dir=report_dir)
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(data)
            os.replace(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)
        report.storage_key = str(destination.relative_to(root))
        report.status = "ready"
        report.ready_at = utcnow()
        db.commit()
    except Exception as exc:
        db.rollback()
        report = db.get(Report, report_id)
        report.status = "failed"
        report.error = str(exc)
        db.commit()


def generate_report_job(report_id: UUID, db: Session, job: Job | None = None) -> None:
    generate_report(report_id, db)
    if job is not None:
        job.status = "succeeded" if db.get(Report, report_id).status == "ready" else "failed"
        job.finished_at = utcnow()
        job.lease_until = None
        db.commit()
