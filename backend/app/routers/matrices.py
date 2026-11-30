from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import WRITE_ROLES, api_error, get_current_user, parse_if_match, require_project_role
from app.models import Activity, Evidence, Matrix, MatrixCell, Paper, ProjectRole, User
from app.schemas.matrix import MatrixCellOut, MatrixCellUpdate, MatrixCreate, MatrixListOut, MatrixOut, MatrixPatch, MatrixRowDefinition
from app.services.authorization import authorize_matrix
from app.services.realtime_service import publish_after_commit

router = APIRouter(tags=["Matrices"])
DEFAULT_ROWS = [MatrixRowDefinition(key="research_question", label="研究问题"), MatrixRowDefinition(key="sample", label="样本"), MatrixRowDefinition(key="method", label="方法"), MatrixRowDefinition(key="finding", label="发现"), MatrixRowDefinition(key="limitation", label="局限")]


def serialize_matrix(matrix: Matrix, db: Session) -> MatrixOut:
    cells = db.query(MatrixCell).filter(MatrixCell.matrix_id == matrix.id).order_by(MatrixCell.row_key, MatrixCell.paper_id).all()
    return MatrixOut(id=matrix.id, project_id=matrix.project_id, name=matrix.name, version=matrix.version, rows=matrix.rows, columns=matrix.columns, cells=cells)


@router.get("/projects/{project_id}/matrices", response_model=MatrixListOut)
def list_matrices(
    project_id: UUID,
    cursor: UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    membership=Depends(require_project_role(ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)),
    db: Session = Depends(get_db),
):
    query = db.query(Matrix).filter(Matrix.project_id == project_id).order_by(Matrix.created_at.desc(), Matrix.id.desc())
    if cursor:
        query = query.filter(Matrix.id < cursor)
    items = query.limit(limit + 1).all()
    return MatrixListOut(
        items=[serialize_matrix(item, db) for item in items[:limit]],
        next_cursor=str(items[-1].id) if len(items) > limit else None,
    )


@router.post("/projects/{project_id}/matrices", response_model=MatrixOut, status_code=201)
def create_matrix(project_id: UUID, payload: MatrixCreate, membership=Depends(require_project_role(*WRITE_ROLES)), db: Session = Depends(get_db)):
    paper_ids = list(dict.fromkeys(payload.paper_ids))
    papers = db.query(Paper).filter(Paper.id.in_(paper_ids), Paper.project_id == project_id).all()
    if len(papers) != len(paper_ids):
        raise api_error(400, "INVALID_PAPER", "All papers must belong to the project")
    rows = payload.rows if payload.rows is not None else DEFAULT_ROWS
    keys = [row.key for row in rows]
    if len(set(keys)) != len(keys):
        raise api_error(400, "INVALID_ROWS", "Row keys must be unique")
    matrix = Matrix(project_id=project_id, name=payload.name, rows=[row.model_dump() for row in rows], columns=[str(item) for item in paper_ids])
    db.add(matrix)
    db.flush()
    for row in rows:
        for paper_id in paper_ids:
            db.add(MatrixCell(matrix_id=matrix.id, row_key=row.key, paper_id=paper_id))
    db.add(Activity(project_id=project_id, action="matrix.created", target_type="matrix", target_id=str(matrix.id)))
    db.commit()
    db.refresh(matrix)
    return serialize_matrix(matrix, db)


@router.get("/matrices/{matrix_id}", response_model=MatrixOut)
def get_matrix(matrix_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_matrix(authorize_matrix(db, current_user, matrix_id), db)


@router.patch("/matrices/{matrix_id}/cells/{cell_id}", response_model=MatrixCellOut)
def update_matrix_cell(matrix_id: UUID, cell_id: UUID, payload: MatrixCellUpdate, if_match: str = Header(alias="If-Match"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    matrix = authorize_matrix(db, current_user, matrix_id, action="matrix_write")
    cell = db.query(MatrixCell).filter(MatrixCell.id == cell_id, MatrixCell.matrix_id == matrix.id).one_or_none()
    if cell is None:
        raise api_error(404, "NOT_FOUND", "Matrix cell not found")
    expected = parse_if_match(if_match)
    values = {"version": cell.version + 1, "updated_by": current_user.id}
    for field in ("value", "status", "evidence_ids"):
        if field in payload.model_fields_set:
            value = getattr(payload, field)
            if field == "evidence_ids" and value is not None:
                found = db.query(Evidence).filter(Evidence.id.in_(value), Evidence.project_id == matrix.project_id).all()
                if len(found) != len(set(value)):
                    raise api_error(400, "INVALID_EVIDENCE", "Evidence must belong to the matrix project")
                value = [str(item) for item in value]
            values[field] = value
    result = db.execute(update(MatrixCell).where(MatrixCell.id == cell.id, MatrixCell.version == expected).values(**values))
    if result.rowcount != 1:
        raise api_error(409, "VERSION_CONFLICT", "Matrix cell has been updated by another user")
    matrix.version += 1
    db.add(Activity(project_id=matrix.project_id, actor_id=current_user.id, action="matrix.cell_updated", target_type="matrix_cell", target_id=str(cell.id)))
    db.commit()
    db.refresh(cell)
    return cell


@router.patch("/matrices/{matrix_id}", response_model=MatrixOut)
def patch_matrix(matrix_id: UUID, payload: MatrixPatch, if_match: str = Header(alias="If-Match"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    matrix = authorize_matrix(db, current_user, matrix_id, action="matrix_write")
    values = {"version": matrix.version + 1}
    if "name" in payload.model_fields_set:
        if payload.name is None:
            raise api_error(400, "INVALID_NAME", "Matrix name cannot be null")
        values["name"] = payload.name
    if "rows" in payload.model_fields_set:
        rows = payload.rows or []
        keys = [row.key for row in rows]
        if len(set(keys)) != len(keys):
            raise api_error(400, "INVALID_ROWS", "Row keys must be unique")
        values["rows"] = [row.model_dump() for row in rows]
        db.execute(delete(MatrixCell).where(MatrixCell.matrix_id == matrix.id, MatrixCell.row_key.not_in(keys))) if keys else db.execute(delete(MatrixCell).where(MatrixCell.matrix_id == matrix.id))
        existing = {item[0] for item in db.query(MatrixCell.row_key).filter(MatrixCell.matrix_id == matrix.id).all()}
        for row in rows:
            if row.key not in existing:
                for paper_id in matrix.columns:
                    db.add(MatrixCell(matrix_id=matrix.id, row_key=row.key, paper_id=UUID(paper_id)))
    if "columns" in payload.model_fields_set:
        columns = payload.columns or []
        if db.query(Paper).filter(Paper.id.in_(columns), Paper.project_id == matrix.project_id).count() != len(set(columns)):
            raise api_error(400, "INVALID_PAPER", "All columns must belong to the project")
        values["columns"] = [str(item) for item in columns]
        db.execute(delete(MatrixCell).where(MatrixCell.matrix_id == matrix.id, MatrixCell.paper_id.not_in(columns))) if columns else db.execute(delete(MatrixCell).where(MatrixCell.matrix_id == matrix.id))
        rows = values.get("rows", matrix.rows)
        existing = {(item.row_key, item.paper_id) for item in db.query(MatrixCell.row_key, MatrixCell.paper_id).filter(MatrixCell.matrix_id == matrix.id).all()}
        for row in rows:
            for paper_id in columns:
                if (row["key"], paper_id) not in existing:
                    db.add(MatrixCell(matrix_id=matrix.id, row_key=row["key"], paper_id=paper_id))
    result = db.execute(update(Matrix).where(Matrix.id == matrix.id, Matrix.version == parse_if_match(if_match)).values(**values))
    if result.rowcount != 1:
        raise api_error(409, "VERSION_CONFLICT", "Matrix has been updated by another user")
    db.add(Activity(project_id=matrix.project_id, actor_id=current_user.id, action="matrix.updated", target_type="matrix", target_id=str(matrix.id)))
    db.commit()
    db.refresh(matrix)
    return serialize_matrix(matrix, db)
