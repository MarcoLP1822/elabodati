"""Utility comuni."""

import re
from pathlib import Path


def parse_importo(text: str) -> float:
    """Converte una stringa di importo italiano in float.

    Gestisce formati come:
    - "1.234.567,89"
    - "1234567,89"
    - "(1.234,56)" -> negativo
    - "-1.234,56"
    """
    if not text or not text.strip():
        return 0.0

    text = text.strip()

    negativo = False
    if text.startswith("(") and text.endswith(")"):
        negativo = True
        text = text[1:-1]
    if text.startswith("-"):
        negativo = True
        text = text[1:]

    # Rimuovi separatori migliaia (punti) e converti virgola decimale
    text = text.replace(".", "").replace(",", ".")

    # Rimuovi caratteri non numerici (euro, spazi, ecc.)
    text = re.sub(r"[^\d.]", "", text)

    try:
        val = float(text)
        return -val if negativo else val
    except ValueError:
        return 0.0


def safe_divide(numerator: float, denominator: float) -> float | None:
    """Divisione sicura che restituisce None se il denominatore e' zero."""
    if denominator == 0:
        return None
    return numerator / denominator


def format_euro(value: float) -> str:
    """Formatta un valore in euro italiano."""
    if value < 0:
        return f"-{format_euro(-value)}"
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def format_percentuale(value: float | None) -> str:
    """Formatta un valore come percentuale."""
    if value is None:
        return "N/D"
    return f"{value * 100:.2f}%"


def extract_year_from_filename(filename: str) -> int | None:
    """Estrae l'anno da un nome file."""
    # Cerca pattern anno 4 cifre
    matches = re.findall(r"(20\d{2})", filename)
    if matches:
        return int(matches[0])
    return None


def get_file_extension(path: str | Path) -> str:
    """Restituisce l'estensione del file in minuscolo."""
    return Path(path).suffix.lower()
