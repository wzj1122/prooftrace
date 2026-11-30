import base64
import binascii
import json
import re
from datetime import datetime
from typing import Any
from uuid import UUID

from app.dependencies import api_error


def encode_cursor(*values: datetime | UUID | int | str) -> str:
    serialized = [
        value.isoformat() if isinstance(value, datetime)
        else str(value) if isinstance(value, UUID)
        else value
        for value in values
    ]
    raw = json.dumps(serialized, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(value: str | None, *types: type) -> tuple[Any, ...] | None:
    if value is None:
        return None
    try:
        if not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", value):
            raise ValueError
        raw = base64.b64decode(value.encode("ascii"), altchars=b"-_", validate=True)
        if base64.urlsafe_b64encode(raw).decode("ascii") != value:
            raise ValueError
        decoded = json.loads(raw.decode("utf-8"))
        if not isinstance(decoded, list) or len(decoded) != len(types):
            raise ValueError
        result = []
        for item, expected_type in zip(decoded, types, strict=True):
            if expected_type is datetime:
                if not isinstance(item, str):
                    raise ValueError
                result.append(datetime.fromisoformat(item))
            elif expected_type is UUID:
                if not isinstance(item, str):
                    raise ValueError
                result.append(UUID(item))
            elif expected_type is int:
                if type(item) is not int:
                    raise ValueError
                result.append(item)
            elif expected_type is str:
                if not isinstance(item, str):
                    raise ValueError
                result.append(item)
            else:
                raise ValueError
        return tuple(result)
    except (ValueError, TypeError, UnicodeError, binascii.Error):
        raise api_error(400, "INVALID_CURSOR", "Cursor is malformed")
