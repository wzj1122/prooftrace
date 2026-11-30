import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import (
    Activity, Claim, Comment, Evidence, Matrix, MatrixCell, Paper, Project,
    ProjectMember, ReviewIssue, ReviewSession, Task, User,
)

DEFAULT_DATA = Path(os.environ.get("PROOFTRACE_DEMO_DATA", Path(__file__).resolve().parents[2] / "artifacts" / "prooftrace" / "demo_data.json"))


def stable_id(value: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"prooftrace:{value}")


def parse_datetime(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def map_anchor(value: dict | None) -> dict | None:
    if value is None:
        return None
    mapped = dict(value)
    for key in ("paper_id", "claim_id", "matrix_cell_id", "text_block_id"):
        if mapped.get(key):
            mapped[key] = str(stable_id(mapped[key]))
    return mapped


def seed_database(db: Session, data_path: Path = DEFAULT_DATA, *, commit: bool = True) -> bool:
    """Ensure the deterministic demo graph exists without overwriting user edits."""
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    created = False
    project_id = stable_id(data["project"]["id"])
    user_ids = {item["id"]: stable_id(item["id"]) for item in data["users"]}
    for item in data["users"]:
        if db.get(User, user_ids[item["id"]]) is None:
            db.add(User(id=user_ids[item["id"]], email=f"{item['id']}@demo.prooftrace.local", name=item["name"]))
            created = True
    db.flush()

    project_data = data["project"]
    if db.get(Project, project_id) is None:
        db.add(Project(
            id=project_id, name=project_data["name"], research_question=project_data["research_question"],
            description=project_data.get("description"), status=project_data.get("status", "active"),
            created_by=user_ids[project_data["created_by"]], created_at=parse_datetime(project_data.get("created_at")),
            updated_at=parse_datetime(project_data.get("updated_at")),
        ))
        created = True
    roles = {item["id"]: item["role"] for item in data["users"]}
    for user_id in project_data["member_ids"]:
        membership = db.query(ProjectMember).filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user_ids[user_id]).one_or_none()
        if membership is None:
            db.add(ProjectMember(project_id=project_id, user_id=user_ids[user_id], role=roles[user_id]))
            created = True
    db.flush()

    paper_ids = {item["id"]: stable_id(item["id"]) for item in data["papers"]}
    for item in data["papers"]:
        if db.get(Paper, paper_ids[item["id"]]) is None:
            db.add(Paper(
                id=paper_ids[item["id"]], project_id=project_id, title=item["title"], title_zh=item.get("title_zh"),
                authors=item.get("authors"), year=item.get("year"), doi=item.get("doi"),
                file_name=f"{item['id']}-synthetic.pdf", storage_key=f"uploads/{item['id']}-synthetic.pdf",
                size_bytes=item.get("size_bytes", 0), page_count=item["page_count"],
                parse_status=item.get("parse_status", "ready"), parse_version=item.get("parse_version", 1),
            ))
            created = True
    db.flush()

    claim_ids = {item["id"]: stable_id(item["id"]) for item in data["claims"]}
    for item in data["claims"]:
        if db.get(Claim, claim_ids[item["id"]]) is None:
            db.add(Claim(
                id=claim_ids[item["id"]], project_id=project_id, text=item["text"],
                claim_type=item.get("claim_type", "review_claim"), sufficiency=item.get("sufficiency", "not_assessed"),
                created_by=user_ids[project_data["created_by"]],
            ))
            created = True
    db.flush()

    matrix_data = data["matrix"]
    matrix_id = stable_id(matrix_data["id"])
    if db.get(Matrix, matrix_id) is None:
        db.add(Matrix(id=matrix_id, project_id=project_id, name=matrix_data["name"], version=matrix_data.get("version", 1), rows=matrix_data["rows"], columns=[str(paper_ids[item]) for item in matrix_data["columns"]]))
        created = True
    db.flush()
    for item in matrix_data["cells"]:
        if db.get(MatrixCell, stable_id(item["id"])) is None:
            db.add(MatrixCell(
                id=stable_id(item["id"]), matrix_id=matrix_id, row_key=item["row_key"], paper_id=paper_ids[item["paper_id"]],
                value=item["value"], status=item.get("status", "draft"),
                evidence_ids=[str(stable_id(value)) for value in item.get("evidence_ids", [])],
                updated_by=user_ids[project_data["created_by"]],
            ))
            created = True

    db.flush()
    for item in data["evidence"]:
        if db.get(Evidence, stable_id(item["id"])) is None:
            db.add(Evidence(
                id=stable_id(item["id"]), claim_id=claim_ids[item["claim_id"]], project_id=project_id,
                paper_id=paper_ids[item["paper_id"]], relation=item["relation"], quote=item["quote"],
                page_number=item["page_number"], bbox=item.get("bbox"), extraction_version=item.get("extraction_version", 1),
                method_note=item.get("method_note"), confidence=item.get("confidence"), verified=item.get("verified", False),
                verified_by=user_ids[item["verified_by"]] if item.get("verified_by") else None,
                verified_at=parse_datetime(item.get("verified_at")) if item.get("verified") else None,
                anchor_status=item.get("anchor_status", "valid"),
            ))
            created = True
    db.flush()

    session_data = data["review_session"]
    session_id = stable_id(session_data["id"])
    if db.get(ReviewSession, session_id) is None:
        db.add(ReviewSession(
            id=session_id, project_id=project_id, mode=session_data["mode"], title=session_data["title"],
            paper_ids=[str(paper_ids[item]) for item in session_data["paper_ids"]],
            claim_ids=[str(value) for value in claim_ids.values()], status=session_data.get("status", "active"),
            started_at=parse_datetime(session_data.get("started_at")), completed_at=parse_datetime(session_data.get("completed_at")),
        ))
        created = True
    db.flush()

    issue_ids = {item["id"]: stable_id(item["id"]) for item in data["issues"]}
    for item in data["issues"]:
        if db.get(ReviewIssue, issue_ids[item["id"]]) is None:
            anchor = map_anchor(item.get("anchor"))
            db.add(ReviewIssue(
                id=issue_ids[item["id"]], session_id=session_id, project_id=project_id,
                claim_id=anchor["claim_id"] if anchor and anchor.get("claim_id") else None,
                title=item["title"], description=item["description"], issue_type=item["issue_type"], severity=item["severity"],
                status=item["status"], assignee_id=user_ids[item["assignee_id"]] if item.get("assignee_id") else None,
                due_at=parse_datetime(item.get("due_at")), anchor=anchor,
                evidence_ids=[str(stable_id(value)) for value in item.get("evidence_ids", [])],
                suggested_action=item.get("suggested_action"), resolution_criteria=item["resolution_criteria"],
                resolution_summary=item.get("resolution_summary"), source=item.get("source", "human"),
                version=item.get("version", 1), resolved_at=parse_datetime(item.get("resolved_at")),
                created_by=user_ids[item["created_by"]], created_at=parse_datetime(item.get("created_at")),
                updated_at=parse_datetime(item.get("updated_at")),
            ))
            created = True
    db.flush()

    for item in data["tasks"]:
        if db.get(Task, stable_id(item["id"])) is None:
            db.add(Task(
                id=stable_id(item["id"]), issue_id=issue_ids[item["issue_id"]], project_id=project_id, title=item["title"],
                assignee_id=user_ids[item["assignee_id"]] if item.get("assignee_id") else None,
                status=item["status"], priority=item.get("priority", "medium"), due_at=parse_datetime(item.get("due_at")),
                completed_at=parse_datetime(item.get("completed_at")),
            ))
            created = True

    for item in data["comments"]:
        if db.get(Comment, stable_id(item["id"])) is None:
            db.add(Comment(
                id=stable_id(item["id"]), issue_id=issue_ids[item["issue_id"]], author_id=user_ids[item["author_id"]],
                body=item["body"], anchor=map_anchor(item.get("anchor")), created_at=parse_datetime(item.get("created_at")),
            ))
            created = True

    for item in data.get("activity", []):
        if db.get(Activity, stable_id(item["id"])) is None:
            metadata = {key: value for key, value in item.items() if key not in {"id", "project_id", "actor_id", "action", "target_type", "target_id", "created_at"}}
            db.add(Activity(
                id=stable_id(item["id"]), project_id=project_id, actor_id=user_ids.get(item.get("actor_id")),
                action=item["action"], target_type=item["target_type"], target_id=item["target_id"],
                metadata_=metadata, created_at=parse_datetime(item.get("created_at")),
            ))
            created = True
    db.flush()
    if commit:
        db.commit()
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed ProofTrace with synthetic demo data")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    with SessionLocal() as db:
        created = seed_database(db, args.data)
    print(json.dumps({"seeded": created, "data": str(args.data)}))


if __name__ == "__main__":
    main()
