"""Text formats shared by the server-made pages and files (link previews, PDFs)."""

from datetime import date

MONTHS = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)


def money(cents: int) -> str:
    """R$ 1.234,56, as the app shows it."""
    whole, frac = divmod(cents, 100)
    return f"R$ {whole:,}".replace(",", ".") + f",{frac:02d}"


def month_name(month: date) -> str:
    """Novembro"""
    return MONTHS[month.month - 1].capitalize()
