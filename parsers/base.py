"""Classe base astratta per tutti i parser."""

import logging
import warnings
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import pdfplumber

# Silenzia i warning CropBox di pdfminer
logging.getLogger("pdfminer").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", message=".*CropBox.*")


class BaseParser(ABC):
    """Interfaccia comune per l'estrazione dati da documenti."""

    @abstractmethod
    def parse(self, file_path: str | Path) -> Any:
        """Estrae i dati dal file e restituisce un modello dati."""
        ...

    @abstractmethod
    def can_parse(self, file_path: str | Path) -> bool:
        """Verifica se questo parser puo' gestire il file."""
        ...

    def extract_text(self, file_path: str | Path) -> str:
        """Estrae tutto il testo da un PDF."""
        text = ""
        try:
            with pdfplumber.open(str(file_path)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            raise RuntimeError(f"Impossibile leggere il PDF '{Path(file_path).name}': {e}") from e
        return text

    def extract_tables(self, file_path: str | Path) -> list[list[list[str]]]:
        """Estrae tutte le tabelle da un PDF. Restituisce lista di tabelle."""
        tables = []
        try:
            with pdfplumber.open(str(file_path)) as pdf:
                for page in pdf.pages:
                    page_tables = page.extract_tables()
                    if page_tables:
                        tables.extend(page_tables)
        except Exception as e:
            raise RuntimeError(f"Impossibile leggere le tabelle da '{Path(file_path).name}': {e}") from e
        return tables
