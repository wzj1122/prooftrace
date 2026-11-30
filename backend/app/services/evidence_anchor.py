import math
import re
import unicodedata
from pathlib import Path

import pdfplumber

from app.dependencies import api_error
from app.services.pdf_parser import parse_pdf, word_bbox


def _tokens(value: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return [token for token in re.split(r"\s+", normalized) if re.search(r"\w", token)]


def _overlap(a: dict, b: dict) -> float:
    left = max(a["x"], b["x"])
    top = max(a["y"], b["y"])
    right = min(a["x"] + a["width"], b["x"] + b["width"])
    bottom = min(a["y"] + a["height"], b["y"] + b["height"])
    return max(0.0, right - left) * max(0.0, bottom - top)


def validate_client_bbox(value, computed: dict, page_width: float, page_height: float) -> None:
    if value is None:
        return
    data = value.model_dump() if hasattr(value, "model_dump") else dict(value)
    coordinates = [data.get(key) for key in ("x", "y", "width", "height")]
    if any(not isinstance(number, (int, float)) or not math.isfinite(number) for number in coordinates):
        raise api_error(400, "INVALID_BBOX", "Bounding box must contain finite numbers")
    x, y, width, height = map(float, coordinates)
    if width <= 0 or height <= 0 or x < 0 or y < 0 or x + width > page_width + 0.01 or y + height > page_height + 0.01:
        raise api_error(400, "INVALID_BBOX", "Bounding box must be positive and inside the page")
    if _overlap(data, computed) <= 0:
        raise api_error(400, "INVALID_BBOX", "Bounding box does not overlap the quoted text")


def compute_anchor(path: Path, page_number: int, quote: str, client_bbox=None) -> dict:
    """Locate a normalized quote in real PDF words and return its server bbox."""
    pages = parse_pdf(path)
    if page_number < 1 or page_number > len(pages):
        raise api_error(400, "INVALID_ANCHOR", "The source page is not available")
    page = pages[page_number - 1]
    wanted = _tokens(quote)
    words = [word for block in page.blocks for word in block.words]
    actual = [_tokens(str(word["text"])) for word in words]
    flattened = [token for tokens in actual for token in tokens]
    start = None
    for index in range(max(0, len(flattened) - len(wanted) + 1)):
        if flattened[index:index + len(wanted)] == wanted:
            start = index
            break
    if not wanted or start is None:
        raise api_error(400, "INVALID_ANCHOR", "Quote does not occur in the selected page")
    end = start + len(wanted)
    selected_words: list[dict] = []
    cursor = 0
    for word, tokens in zip(words, actual):
        if cursor < end and cursor + len(tokens) > start:
            selected_words.append(word)
        cursor += len(tokens)
    bbox = word_bbox(selected_words)
    validate_client_bbox(client_bbox, bbox, page.bbox["width"], page.bbox["height"])
    return bbox
