"""The monthly report as an A4 PDF (spec §4): the summary, then every expense.

Same data as GET /api/reports/{month}, so it shows only what the public sees:
a paperclip marks the expenses whose receipt is public."""

import io
from datetime import date
from pathlib import Path

from fpdf import FPDF

from app.fmt import money, month_name
from app.models.expense import ExpenseCategory, MonthlyReport
from app.timeutil import local_day

ASSETS = Path(__file__).parent / "assets"

CATEGORY = {
    ExpenseCategory.vet: "Veterinário",
    ExpenseCategory.medication: "Medicação",
    ExpenseCategory.food: "Ração",
    ExpenseCategory.transport: "Transporte",
    ExpenseCategory.foster: "Lar temporário",
    ExpenseCategory.other: "Outros",
}

# Brand colors (styles.css, spec §11)
BROWN = (62, 42, 32)
MUTED = (122, 101, 88)
GREEN = (78, 125, 79)
ORANGE = (242, 140, 40)
CREAM = (255, 246, 233)
ZEBRA = (255, 252, 247)
LINE = (232, 229, 228)

# Phosphor's paperclip, stroked in green.
PAPERCLIP = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" '
    b'stroke="#4E7D4F" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
    b'<path d="M21 11.5l-8.6 8.6a5.5 5.5 0 0 1-7.8-7.8l8.6-8.6a3.7 3.7 0 0 1 5.2 5.2l-8.6 8.6'
    b'a1.8 1.8 0 0 1-2.6-2.6l7.9-7.9"/></svg>'
)

# A4 in points; the design was drawn in CSS px (1px = 0.75pt).
MARGIN_X = 45.0
MARGIN_TOP = 42.0
FOOTER_H = 40.0
CONTENT_W = 595.28 - 2 * MARGIN_X
# Data, Descrição, Categoria, Animal, Valor
COLS = (39.0, 0.0, 87.0, 66.0, 70.0)
COLS = (COLS[0], CONTENT_W - sum(COLS), *COLS[2:])
PAD = 6.0
LINE_H = 12.5


def _day(d: date) -> str:
    return d.strftime("%d/%m")


class _Report(FPDF):
    def __init__(self, title: str, link: str, url: str, generated: date, receipts: bool):
        super().__init__(unit="pt", format="A4")
        self.title_text = title
        self.report_link = link  # shown, without the scheme
        self.report_url = url  # what the link opens
        self.generated = generated
        self.receipts = receipts
        self.set_margins(MARGIN_X, MARGIN_TOP, MARGIN_X)
        self.set_auto_page_break(False)
        self.add_font("Fredoka", "", ASSETS / "fonts" / "Fredoka-SemiBold.ttf")
        self.add_font("Nunito", "", ASSETS / "fonts" / "Nunito-Regular.ttf")
        self.add_font("Nunito", "B", ASSETS / "fonts" / "Nunito-Bold.ttf")
        self.set_title(f"Prestação de contas · {title}")
        self.set_author("Peludinhos | Causa Animal")
        self.set_creator("Peludinhos")
        self.set_lang("pt-BR")

    @property
    def bottom(self) -> float:
        return self.h - MARGIN_TOP - FOOTER_H

    def header(self):
        # Page 1 has the full header (drawn by build()); later pages a short running head.
        if self.page_no() == 1:
            return
        self.set_xy(MARGIN_X, MARGIN_TOP - 6)
        self.set_font("Fredoka", size=11)
        self.set_text_color(*GREEN)
        self.cell(CONTENT_W / 2, 14, "Peludinhos · Prestação de contas")
        self.set_text_color(*BROWN)
        self.cell(CONTENT_W / 2, 14, self.title_text, align="R")
        self._rule(MARGIN_TOP + 14, LINE, 0.75)
        self.set_y(MARGIN_TOP + 26)

    def footer(self):
        y = self.h - MARGIN_TOP - 14
        self._rule(y - 8, LINE, 0.75)
        self.set_font("Nunito", size=9)
        self.set_text_color(*MUTED)
        # "{nb}" is swapped for the page count at the end: measure with a wide stand-in.
        right = f"Gerado em {self.generated:%d/%m/%Y} · Página {self.page_no()} de {{nb}}"
        right_w = self.get_string_width(right.replace("{nb}", "999"))
        x = MARGIN_X
        if self.receipts:
            self.image(io.BytesIO(PAPERCLIP), x, y + 1.5, 9.5, 9.5)
            x += 13
        note = f"Recibo público em {self.report_link}" if self.receipts else f"Também em {self.report_link}"
        room = MARGIN_X + CONTENT_W - right_w - 12 - x
        size = 9.0
        while self.get_string_width(note) > room and size > 6:
            size -= 0.5
            self.set_font("Nunito", size=size)
        self.set_xy(x, y)
        self.cell(room, 12, note, link=self.report_url)
        self.set_font("Nunito", size=9)
        self.set_xy(MARGIN_X, y)
        self.cell(CONTENT_W, 12, right, align="R")

    def _rule(self, y: float, color, width: float):
        self.set_draw_color(*color)
        self.set_line_width(width)
        self.line(MARGIN_X, y, MARGIN_X + CONTENT_W, y)

    def _bar(self, x: float, y: float, w: float, share: float):
        self.set_fill_color(*CREAM)
        self.rect(x, y, w, 3, style="F", round_corners=True, corner_radius=1.5)
        if share > 0:
            self.set_fill_color(*ORANGE)
            self.rect(x, y, max(3, w * share), 3, style="F", round_corners=True, corner_radius=1.5)


def _table_header(pdf: _Report):
    y = pdf.get_y()
    pdf.set_font("Fredoka", size=9)
    pdf.set_text_color(*BROWN)
    pdf.set_char_spacing(0.5)
    x = MARGIN_X
    for i, (label, w) in enumerate(
        zip(("DATA", "DESCRIÇÃO", "CATEGORIA", "ANIMAL", "VALOR"), COLS, strict=True)
    ):
        pdf.set_xy(x + (0 if i == 0 else PAD), y)
        pdf.cell(w - (PAD if i in (0, 4) else 2 * PAD), 20, label, align="R" if i == 4 else "L")
        x += w
    pdf.set_char_spacing(0)
    pdf._rule(y + 20, BROWN, 1.5)
    pdf.set_y(y + 21)


def _lines(pdf: _Report, w: float, text: str) -> list[str]:
    lines = pdf.multi_cell(w, LINE_H, text, dry_run=True, output="LINES")
    return [str(line) for line in lines] if isinstance(lines, list) and lines else [""]


def build(report: MonthlyReport, base_url: str, generated: date) -> bytes:
    """base_url: the site with its scheme, e.g. "https://peludinhos.example.com"."""
    base_url = base_url.rstrip("/")
    month = date.fromisoformat(f"{report.month}-01")
    title = f"{month_name(month)} de {month.year}"
    url = f"{base_url}/prestacao-de-contas/{report.month}"
    receipts = any(e.receipt for e in report.expenses)
    pdf = _Report(title, url.split("://", 1)[-1], url, generated, receipts)
    pdf.alias_nb_pages()
    pdf.add_page()

    # Header: logo left, month right, green rule.
    logo_h = 45.0
    pdf.image(ASSETS / "logo-horizontal.png", MARGIN_X, MARGIN_TOP, h=logo_h)
    pdf.set_xy(MARGIN_X, MARGIN_TOP + 4)
    pdf.set_font("Fredoka", size=10)
    pdf.set_char_spacing(1.3)
    pdf.set_text_color(*GREEN)
    pdf.cell(CONTENT_W, 14, "PRESTAÇÃO DE CONTAS", align="R")
    pdf.set_char_spacing(0)
    pdf.set_xy(MARGIN_X, MARGIN_TOP + 18)
    pdf.set_font("Fredoka", size=22.5)
    pdf.set_text_color(*BROWN)
    pdf.cell(CONTENT_W, 26, title, align="R")
    y = MARGIN_TOP + logo_h + 13.5
    pdf._rule(y, GREEN, 3)
    y += 18

    # Summary: total box, then one tile per category (3 per row).
    count = len(report.expenses)
    cats = report.by_category
    rows = max(1, -(-len(cats) // 3))
    tile_h, gap = 46.0, 6.0
    box_w = 150.0
    box_h = max(rows * tile_h + (rows - 1) * gap, 72.0)
    pdf.set_fill_color(*CREAM)
    pdf.rect(MARGIN_X, y, box_w, box_h, style="F", round_corners=True, corner_radius=12)
    mid = y + box_h / 2
    pdf.set_text_color(*MUTED)
    pdf.set_font("Nunito", size=10)
    pdf.set_xy(MARGIN_X + 13, mid - 30)
    pdf.cell(box_w - 26, 13, "Total gasto")
    pdf.set_text_color(*BROWN)
    pdf.set_font("Fredoka", size=23)
    pdf.set_xy(MARGIN_X + 13, mid - 16)
    pdf.cell(box_w - 26, 28, money(report.total_cents))
    pdf.set_text_color(*MUTED)
    pdf.set_font("Nunito", size=10)
    pdf.set_xy(MARGIN_X + 13, mid + 13)
    pdf.cell(box_w - 26, 13, f"{count} {'lançamento' if count == 1 else 'lançamentos'}")

    tiles_x = MARGIN_X + box_w + 12
    tile_w = (MARGIN_X + CONTENT_W - tiles_x - 2 * gap) / 3
    for i, c in enumerate(cats):
        tx = tiles_x + (i % 3) * (tile_w + gap)
        ty = y + (i // 3) * (tile_h + gap)
        share = c.total_cents / report.total_cents if report.total_cents else 0
        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.75)
        pdf.rect(tx, ty, tile_w, tile_h, style="D", round_corners=True, corner_radius=9)
        pdf.set_font("Nunito", size=9.5)
        pdf.set_text_color(*BROWN)
        pdf.set_xy(tx + 9, ty + 6)
        pdf.cell(tile_w - 18, 12, CATEGORY[c.category])
        pdf.set_text_color(*MUTED)
        pdf.set_xy(tx + 9, ty + 6)
        pdf.cell(tile_w - 18, 12, f"{round(share * 100)}%", align="R")
        pdf.set_font("Nunito", "B", size=11)
        pdf.set_text_color(*BROWN)
        pdf.set_xy(tx + 9, ty + 19)
        pdf.cell(tile_w - 18, 14, money(c.total_cents))
        pdf._bar(tx + 9, ty + 36, tile_w - 18, share)
    if not cats:
        pdf.set_font("Nunito", size=11)
        pdf.set_text_color(*MUTED)
        pdf.set_xy(tiles_x, mid - 7)
        pdf.cell(tile_w * 3, 14, "Nenhum gasto neste mês.")
    y += box_h + 16

    # Rescues and adoptions, by name.
    pdf.set_xy(MARGIN_X, y)
    pdf.set_text_color(*BROWN)
    parts = []
    if report.rescues:
        parts.append(("Resgates no mês: ", ", ".join(a.name for a in report.rescues)))
    if report.adoptions:
        names = list(dict.fromkeys(a.name for a in report.adoptions))
        parts.append(("Adoções: ", ", ".join(names)))
    for i, (label, names) in enumerate(parts):
        if i:
            pdf.set_font("Nunito", size=10.5)
            pdf.write(15, "  ·  ")
        pdf.set_font("Nunito", "B", size=10.5)
        pdf.write(15, label)
        pdf.set_font("Nunito", size=10.5)
        pdf.write(15, names)
    if parts:
        y = pdf.get_y() + 15 + 14
    pdf.set_y(y)

    if not report.expenses:
        return bytes(pdf.output())

    # Every expense, oldest first, with the header row again on each new page.
    _table_header(pdf)
    expenses = sorted(report.expenses, key=lambda e: (e.spent_at, e.created_at))
    for n, e in enumerate(expenses):
        desc = e.description.strip() or CATEGORY[e.category]
        cells = [
            _day(local_day(e.spent_at)),
            desc,
            CATEGORY[e.category],
            e.animal.name if e.animal else "—",
            money(e.amount_cents),
        ]
        pdf.set_font("Nunito", size=10)
        clip = 13.0 if e.receipt else 0.0
        wrapped = [
            _lines(pdf, COLS[0] - PAD, cells[0]),
            _lines(pdf, COLS[1] - 2 * PAD - clip, desc),
            _lines(pdf, COLS[2] - 2 * PAD, cells[2]),
            _lines(pdf, COLS[3] - 2 * PAD, cells[3]),
            [cells[4]],
        ]
        row_h = max(len(w) for w in wrapped) * LINE_H + 2 * PAD
        if pdf.get_y() + row_h > pdf.bottom:
            pdf.add_page()
            _table_header(pdf)
        top = pdf.get_y()
        if n % 2:
            pdf.set_fill_color(*ZEBRA)
            pdf.rect(MARGIN_X, top, CONTENT_W, row_h, style="F")
        x = MARGIN_X
        for i, lines in enumerate(wrapped):
            w = COLS[i]
            left = x if i == 0 else x + PAD
            inner = w - (PAD if i in (0, 4) else 2 * PAD)
            pdf.set_font("Nunito", "B" if i == 4 else "", size=10)
            pdf.set_text_color(*(MUTED if i == 0 else BROWN))
            for k, line in enumerate(lines):
                pdf.set_xy(left, top + PAD + k * LINE_H)
                pdf.cell(inner, LINE_H, line, align="R" if i == 4 else "L")
            if i == 1 and e.receipt:
                end = left + pdf.get_string_width(lines[-1]) + 4
                clip_y = top + PAD + (len(lines) - 1) * LINE_H + 1.5
                receipt_url = e.receipt.url
                if receipt_url.startswith("/"):
                    receipt_url = base_url + receipt_url
                pdf.image(io.BytesIO(PAPERCLIP), end, clip_y, 9.5, 9.5, link=receipt_url)
            x += w
        pdf._rule(top + row_h, LINE, 0.75)
        pdf.set_y(top + row_h)

    if pdf.get_y() + 34 > pdf.bottom:
        pdf.add_page()
        pdf._rule(pdf.get_y(), BROWN, 1.5)
    else:
        pdf._rule(pdf.get_y(), BROWN, 1.5)
    top = pdf.get_y() + 8
    pdf.set_text_color(*BROWN)
    pdf.set_xy(MARGIN_X, top)
    pdf.set_font("Fredoka", size=11.5)
    pdf.cell(CONTENT_W / 2, 16, f"Total de {month_name(month).lower()}")
    pdf.set_font("Fredoka", size=13)
    pdf.cell(CONTENT_W / 2, 16, money(report.total_cents), align="R")
    return bytes(pdf.output())
