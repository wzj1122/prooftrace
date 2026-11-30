from uuid import UUID

from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.types import CHAR, TypeDecorator


class GUID(TypeDecorator):
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(PGUUID(as_uuid=True) if dialect.name == "postgresql" else CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return str(value) if isinstance(value, UUID) else str(UUID(str(value)))

    def process_result_value(self, value, dialect):
        return UUID(str(value)) if value is not None else None
