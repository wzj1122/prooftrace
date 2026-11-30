import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

from app.seed import DEFAULT_DATA

try:
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    FONT = "STSong-Light"
except Exception:
    FONT = "Helvetica"


def generate_pdf(path: Path, title: str, page_count: int, quotes: list[tuple[int, str]]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.pdf")
    pdf = canvas.Canvas(str(temporary), pagesize=A4, invariant=1, pageCompression=1)
    pdf.setTitle(title)
    pdf.setAuthor("ProofTrace Demo Team")
    pdf.setSubject("Synthetic demonstration document; not real research")
    by_page: dict[int, list[str]] = {}
    for page, quote in quotes:
        by_page.setdefault(page, []).append(quote)
    for number in range(1, page_count + 1):
        pdf.setFont(FONT, 15)
        pdf.drawString(72, 790, title[:80])
        pdf.setFont(FONT, 10)
        pdf.drawString(72, 765, f"ProofTrace synthetic paper - page {number}/{page_count}")
        pdf.drawString(72, 745, "Synthetic content only. Do not cite as academic evidence.")
        y = 700
        for quote in by_page.get(number, []):
            pdf.setFont(FONT, 8)
            pdf.drawString(72, y, quote)
            y -= 32
        if not by_page.get(number):
            paragraphs = [
                "This document is generated deterministically for the ProofTrace demonstration.",
                "The study design, participants, findings, and limitations are entirely synthetic.",
                "No statements in this document describe a real study or real participants.",
            ]
            for index, paragraph in enumerate(paragraphs):
                pdf.drawString(72, y, paragraph[:48])
                pdf.drawString(72, y - 18, paragraph[48:])
                y -= 70
        pdf.showPage()
    pdf.save()
    temporary.replace(path)
    return path


def generate_all_fixtures(directory: Path, data_path: Path = DEFAULT_DATA) -> dict[str, Path]:
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    directory = Path(directory)
    output: dict[str, Path] = {}
    for paper in data["papers"]:
        quotes = [(item["page_number"], item["quote"]) for item in data["evidence"] if item["paper_id"] == paper["id"]]
        output[paper["id"]] = generate_pdf(directory / f"{paper['id']}-synthetic.pdf", paper["title"], paper["page_count"], quotes)
    return output


def ensure_pdf(path: Path, title: str, page_count: int, quotes: list[tuple[int, str]]) -> bool:
    if Path(path).is_file() and Path(path).stat().st_size > 0:
        return False
    generate_pdf(path, title, page_count, quotes)
    return True
