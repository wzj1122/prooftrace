from pathlib import Path
from uuid import UUID

from ..config import get_settings


class LocalStorage:
    def __init__(self) -> None:
        self.root = Path(get_settings().storage_dir).resolve()
        self.upload_dir = self.root / "uploads"
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def save(self, upload_id: UUID, data: bytes) -> Path:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        path = self.upload_dir / f"{upload_id}.pdf"
        path.write_bytes(data)
        return path

    def path_for(self, paper) -> Path | None:
        if not paper.storage_key:
            return None
        root = self.root.resolve()
        path = (root / paper.storage_key).resolve()
        if root not in path.parents:
            return None
        return path

    def delete(self, paper) -> None:
        path = self.path_for(paper)
        if path is not None and path.exists():
            path.unlink()
