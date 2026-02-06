"""Parser per file Excel."""

from pathlib import Path

import pandas as pd

from parsers.base import BaseParser


class ExcelParser(BaseParser):
    """Estrae dati da file Excel generici."""

    def can_parse(self, file_path: str | Path) -> bool:
        ext = Path(file_path).suffix.lower()
        return ext in (".xlsx", ".xls")

    def parse(self, file_path: str | Path) -> dict[str, pd.DataFrame]:
        """Restituisce un dizionario sheet_name -> DataFrame."""
        file_path = Path(file_path)
        xls = pd.ExcelFile(file_path)
        result = {}
        for sheet in xls.sheet_names:
            result[sheet] = pd.read_excel(xls, sheet_name=sheet)
        return result

    def extract_text(self, file_path):
        """Non applicabile per Excel."""
        return ""

    def extract_tables(self, file_path):
        """Non applicabile per Excel."""
        return []
