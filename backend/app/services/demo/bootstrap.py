import json
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import DocumentPage, Paper, Report, TextBlock
from app.seed import DEFAULT_DATA, seed_database, stable_id

from ..pdf_parser import parse_pdf
from ..report_service import generate_report
from .pdf_fixtures import ensure_pdf


@contextmanager
def demo_advisory_lock(db: Session):
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(761234567891)"))
    elif not db.in_transaction():
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    yield


def bootstrap_demo(db: Session, storage_dir: Path | None = None, data_path: Path = DEFAULT_DATA) -> dict:
    from app.config import get_settings

    root = Path(storage_dir or get_settings().storage_dir).resolve()
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    (root / "uploads").mkdir(parents=True, exist_ok=True)
    (root / "reports").mkdir(parents=True, exist_ok=True)
    with demo_advisory_lock(db):
        seed_database(db, data_path, commit=False)
        generated_pdfs = 0
        parsed_papers = 0
        for item in data["papers"]:
            paper = db.get(Paper, stable_id(item["id"]))
            if paper is None:
                continue
            expected = root / "uploads" / f"{item['id']}-synthetic.pdf"
            if not paper.storage_key:
                paper.storage_key = str(expected.relative_to(root))
            path = Path(paper.storage_key)
            if not path.is_absolute():
                path = root / path
            quotes = [(entry["page_number"], entry["quote"]) for entry in data["evidence"] if entry["paper_id"] == item["id"]]
            generated_pdfs += int(ensure_pdf(path, item["title"], item["page_count"], quotes))
            paper.size_bytes = path.stat().st_size
            blocks = db.query(TextBlock).filter(TextBlock.paper_id == paper.id, TextBlock.parse_version == paper.parse_version).count()
            if blocks == 0:
                for page in parse_pdf(path):
                    db.add(TextBlock(paper_id=paper.id, page_number=page.page_number, parse_version=paper.parse_version, block_index=0, text=page.text, bbox=page.bbox))
                    db.add(DocumentPage(paper_id=paper.id, page_number=page.page_number, parse_version=paper.parse_version, width=page.bbox["width"], height=page.bbox["height"], text=page.text))
                paper.page_count = item["page_count"]
                paper.parse_status = "ready"
                paper.parse_error = None
                parsed_papers += 1
        db.commit()
        regenerated_reports = 0
        for report in db.query(Report).filter(Report.status == "ready", Report.storage_key.is_not(None)).all():
            path = Path(report.storage_key)
            if not path.is_absolute():
                path = root / path
            if not path.is_file():
                generate_report(report.id, db)
                regenerated_reports += 1
    return {"pdfs_generated": generated_pdfs, "papers_parsed": parsed_papers, "reports_regenerated": regenerated_reports}
