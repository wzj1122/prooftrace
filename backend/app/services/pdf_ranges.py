from dataclasses import dataclass


@dataclass(frozen=True)
class ByteRange:
    start: int
    end: int


def parse_range(value: str | None, size: int, *, if_range: str | None = None, etag: str | None = None) -> ByteRange | None:
    """Parse a single RFC 7233 byte range; unsupported ranges fall back to 200."""
    if if_range is not None and etag is not None and if_range != etag:
        return None
    if not value or not value.startswith("bytes=") or "," in value:
        return None
    spec = value.removeprefix("bytes=").strip()
    if "-" not in spec:
        return None
    first, last = spec.split("-", 1)
    try:
        if not first:
            length = int(last)
            if length <= 0:
                return None
            return ByteRange(max(0, size - length), size - 1)
        start = int(first)
        end = int(last) if last else size - 1
        if start < 0 or start >= size:
            return None
        return ByteRange(start, min(end, size - 1))
    except ValueError:
        return None
