import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db

router = APIRouter(tags=["Health"])


def storage_ready() -> bool:
    try:
        root = Path(get_settings().storage_dir)
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=root, prefix=".ready-", delete=False) as handle:
            handle.write(b"ok")
            temporary = handle.name
        os.unlink(temporary)
        return True
    except OSError:
        return False


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    checks = {"database": False, "storage": storage_ready()}
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception:
        pass
    status = "ready" if all(checks.values()) else "not_ready"
    return JSONResponse(status_code=200 if all(checks.values()) else 503, content={"status": status, "checks": checks})
