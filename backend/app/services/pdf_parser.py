from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median

import pdfplumber


class TextExtractionError(ValueError):
    """The PDF has no usable text layer; OCR is intentionally not attempted."""


@dataclass
class BlockExtraction:
    text: str
    bbox: dict[str, float]
    words: list[dict] = field(default_factory=list)


@dataclass
class PageExtraction:
    page_number: int
    text: str
    bbox: dict[str, float]
    blocks: list[BlockExtraction] = field(default_factory=list)


def _bbox(items: Iterable[dict]) -> dict[str, float]:
    values = list(items)
    if not values:
        return {"x": 0.0, "y": 0.0, "width": 0.0, "height": 0.0}
    x0 = min(float(item["x0"]) for item in values)
    top = min(float(item["top"]) for item in values)
    x1 = max(float(item["x1"]) for item in values)
    bottom = max(float(item["bottom"]) for item in values)
    return {"x": x0, "y": top, "width": x1 - x0, "height": bottom - top}


def _lines(words: list[dict]) -> list[list[dict]]:
    lines: list[list[dict]] = []
    for word in sorted(words, key=lambda item: (float(item["top"]), float(item["x0"]))):
        if not lines or abs(float(word["top"]) - float(lines[-1][0]["top"])) > 3:
            lines.append([word])
        else:
            lines[-1].append(word)
    for line in lines:
        line.sort(key=lambda item: float(item["x0"]))
    return lines


def parse_pdf(path: Path) -> list[PageExtraction]:
    """Extract real page dimensions, ordered words and vertically separated blocks.

    Coordinates are PDF points with a top-left origin, matching PDF.js. A blank or
    image-only document raises instead of fabricating text or claiming OCR success.
    """
    pages: list[PageExtraction] = []
    with pdfplumber.open(str(path)) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
            page_bbox = {"x": 0.0, "y": 0.0, "width": float(page.width), "height": float(page.height)}
            if not words:
                pages.append(PageExtraction(number, "", page_bbox, []))
                continue
            lines = _lines(words)
            heights = [float(word["bottom"]) - float(word["top"]) for word in words]
            typical_height = max(median(heights), 1.0)
            groups: list[list[list[dict]]] = [[]]
            previous_bottom: float | None = None
            for line in lines:
                top = min(float(word["top"]) for word in line)
                bottom = max(float(word["bottom"]) for word in line)
                if previous_bottom is not None and top - previous_bottom > typical_height * 1.6:
                    groups.append([])
                groups[-1].append(line)
                previous_bottom = bottom
            blocks: list[BlockExtraction] = []
            for group in groups:
                block_words = [word for line in group for word in line]
                blocks.append(BlockExtraction(
                    text="\n".join(" ".join(word["text"] for word in line) for line in group),
                    bbox=_bbox(block_words), words=block_words,
                ))
            pages.append(PageExtraction(number, "\n\n".join(block.text for block in blocks), page_bbox, blocks))
    if not pages or not any(page.text.strip() for page in pages):
        raise TextExtractionError("TEXT_EXTRACTION_FAILED: PDF has no extractable text layer")
    return pages


def word_bbox(words: Iterable[dict]) -> dict[str, float]:
    return _bbox(words)


def persist_extraction(db, paper, pages: list[PageExtraction]) -> None:
    """Compatibility bridge for the foundation worker's one-block parse handler.

    Keeps every extracted block and page dimension in one transaction. The upload
    service uses this until the foundation worker accepts the multi-block shape.
    """
    from app.models import DocumentPage, Evidence, TextBlock

    paper.parse_version += 1
    version = paper.parse_version
    db.query(TextBlock).filter(TextBlock.paper_id == paper.id, TextBlock.parse_version == version).delete()
    db.query(DocumentPage).filter(DocumentPage.paper_id == paper.id, DocumentPage.parse_version == version).delete()
    for page in pages:
        db.add(DocumentPage(
            paper_id=paper.id, page_number=page.page_number, parse_version=version,
            width=page.bbox["width"], height=page.bbox["height"], text=page.text,
        ))
        for index, block in enumerate(page.blocks):
            db.add(TextBlock(
                paper_id=paper.id, page_number=page.page_number, parse_version=version,
                block_index=index, block_type="paragraph", text=block.text,
                bbox=block.bbox, confidence=1.0,
            ))
    db.query(Evidence).filter(Evidence.paper_id == paper.id).update(
        {Evidence.anchor_status: "needs_recheck", Evidence.verified: False,
         Evidence.verified_by: None, Evidence.verified_at: None}, synchronize_session=False,
    )
    paper.page_count = len(pages)
    paper.parse_status = "ready"
    paper.parse_error = None
