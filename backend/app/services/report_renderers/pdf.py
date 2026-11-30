import io
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def register_cjk_font() -> str:
    # STSong-Light is a built-in Adobe CJK CID font and needs no container font
    # file; registering it makes ReportLab emit Chinese glyphs instead of boxes.
    if "ProofTraceCJK" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"


def render_pdf(snapshot: dict) -> bytes:
    font = register_cjk_font()
    base = getSampleStyleSheet()
    body = ParagraphStyle("ProofTraceBody", parent=base["BodyText"], fontName=font, fontSize=9, leading=14)
    heading = ParagraphStyle("ProofTraceHeading", parent=base["Heading2"], fontName=font, fontSize=14, leading=20, textColor=colors.HexColor("#355CFF"))
    title = ParagraphStyle("ProofTraceTitle", parent=base["Title"], fontName=font, fontSize=22, leading=30)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    story = [Paragraph("ProofTrace Review Report", title), Spacer(1, 6 * mm), Paragraph(escape(snapshot["project"]["name"]), heading), Paragraph(escape(snapshot["project"]["research_question"]), body), Spacer(1, 6 * mm)]
    stats = snapshot["statistics"]
    table = Table([["Papers", stats["papers"]], ["Claims", stats["claims"]], ["Evidence", stats["evidence"]], ["Issues", stats["issues"]], ["Unresolved", stats["unresolved"]]])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EEF2FF")), ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#355CFF")), ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 9), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    story.extend([table, Spacer(1, 8 * mm), Paragraph("Issues", heading)])
    for issue in snapshot["issues"]:
        story.extend([Paragraph(f"{escape(issue['title'])} [{escape(issue['status'])}]", body), Paragraph(escape(issue["description"]), body), Paragraph(f"Severity: {escape(issue['severity'])} | Type: {escape(issue['type'])} | Evidence: {issue['evidence_count']}", body), Paragraph(f"Resolution: {escape(issue['resolution_summary'] or 'Pending')}", body), Spacer(1, 4 * mm)])
    story.append(Paragraph("Evidence Excerpts", heading))
    for item in snapshot["evidence"][:100]:
        story.append(Paragraph(f"[{escape(item['relation'])}] {escape(item['quote'])} (page {item['page_number']}, {escape(item['anchor_status'])})", body))
    story.extend([Spacer(1, 6 * mm), Paragraph("Unresolved Risks", heading)])
    for item in snapshot["unresolved_risks"]:
        story.append(Paragraph(f"{escape(item['title'])}: {escape(item['description'])}", body))
    doc.build(story)
    return buffer.getvalue()
