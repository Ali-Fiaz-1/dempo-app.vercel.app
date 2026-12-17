"""Turn a report table into a CSV, Excel or PDF file (REPT-04)."""

import csv
import io
from dataclasses import dataclass, field
from xml.sax.saxutils import escape


@dataclass
class Table:
    title: str
    subtitle: str
    columns: list[str]
    rows: list[list]
    summary: str = ""
    totals: dict = field(default_factory=dict)


def _cell(value) -> str:
    return "" if value is None else str(value)


def to_csv(t: Table) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(t.columns)
    for row in t.rows:
        # a cell that starts with = + - @ would be read as a formula by Excel
        writer.writerow([("'" + c if isinstance(c, str) and c[:1] in "=+-@" else _cell(c)) for c in row])
    return ("\ufeff" + out.getvalue()).encode("utf-8")


def to_xlsx(t: Table) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = t.title[:31]
    ws.append([t.title])
    ws.append([t.subtitle])
    ws.append([])
    ws.append(t.columns)
    for cell in ws[4]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2937")
    for row in t.rows:
        ws.append([("'" + c if isinstance(c, str) and c[:1] in "=+-@" else c) for c in row])
    ws["A1"].font = Font(bold=True, size=14)
    for i, name in enumerate(t.columns, 1):
        width = max([len(name)] + [len(_cell(r[i - 1])) for r in t.rows[:200]]) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(width, 50)
    ws.freeze_panes = "A5"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def to_pdf(t: Table) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, TableStyle
    from reportlab.platypus import Table as PdfTable

    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=28, title=t.title)
    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=7.5, leading=9)
    story = [Paragraph(escape(t.title), styles["Title"]), Paragraph(escape(t.subtitle), styles["BodyText"])]
    if t.summary:
        story += [Spacer(1, 6), Paragraph(escape(t.summary), styles["BodyText"])]
    story.append(Spacer(1, 8))
    data = [[Paragraph(f"<b>{escape(c)}</b>", small) for c in t.columns]]
    for row in t.rows:
        data.append([Paragraph(escape(_cell(c)), small) for c in row])
    if not t.rows:
        data.append([Paragraph("No data for these filters.", small)] + [""] * (len(t.columns) - 1))
    table = PdfTable(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E5E7EB")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#9CA3AF")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
    ]))
    story.append(table)
    doc.build(story)
    return out.getvalue()


FORMATS = {
    "csv": (to_csv, "text/csv; charset=utf-8", "csv"),
    "xlsx": (to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "pdf": (to_pdf, "application/pdf", "pdf"),
}
