"""Parser per dichiarazioni dei redditi (RPF, RSC, IRAP)."""

import re
from pathlib import Path

from core.models import DatiDichiarazione
from core.utils import parse_importo, extract_year_from_filename
from parsers.base import BaseParser


RPF_PATTERNS = {
    "reddito_complessivo": [r"reddito\s*complessivo", r"rigo\s*rn1"],
    "reddito_imponibile": [r"reddito\s*imponibile", r"rigo\s*rn4"],
    "imposta_netta": [r"imposta\s*netta", r"rigo\s*rn26"],
    "reddito_lavoro_autonomo": [r"reddito.*lavoro\s*autonomo", r"quadro\s*re"],
    "reddito_impresa": [r"reddito.*impresa", r"quadro\s*rf", r"quadro\s*rg"],
    "reddito_partecipazione": [r"reddito.*partecipazione", r"quadro\s*rh"],
}

RSC_PATTERNS = {
    "reddito_complessivo": [r"reddito\s*complessivo"],
    "reddito_imponibile": [r"reddito\s*imponibile"],
    "imposta_netta": [r"imposta\s*netta", r"ires\s*dovuta"],
    "volume_affari": [r"volume\s*d.*affari"],
}

ISA_PATTERNS = {
    "punteggio_isa": [r"punteggio.*isa", r"voto\s*isa", r"indice.*affidabilit"],
}


class DichiarazioniParser(BaseParser):
    """Estrae dati da dichiarazioni dei redditi."""

    def can_parse(self, file_path: str | Path) -> bool:
        filename = Path(file_path).stem.lower()
        return any(k in filename for k in ("rpf", "rsc", "irap", "isa"))

    def parse(self, file_path: str | Path) -> DatiDichiarazione:
        file_path = Path(file_path)

        if file_path.suffix.lower() in (".xlsx", ".xls"):
            raise RuntimeError(f"Il file '{file_path.name}' e' un Excel, non una dichiarazione PDF.")

        filename = file_path.stem.lower()
        text = self.extract_text(file_path)

        dati = DatiDichiarazione()

        # Determina tipo
        if "rpf" in filename or "redditi persone" in filename.lower():
            dati.tipo = "RPF"
            patterns = RPF_PATTERNS
        elif "rsc" in filename:
            dati.tipo = "RSC"
            patterns = RSC_PATTERNS
        elif "irap" in filename:
            dati.tipo = "IRAP"
            patterns = {}
        else:
            dati.tipo = "ALTRO"
            patterns = {}

        # Anno
        anno = extract_year_from_filename(file_path.name)
        if anno:
            dati.anno_dichiarazione = anno
            dati.anno_reddito = anno - 1

        # Estrai valori dalle tabelle
        tables = self.extract_tables(file_path)
        self._parse_tables(tables, dati, patterns)

        # Fallback su testo
        if dati.reddito_complessivo == 0:
            self._parse_text(text, dati, patterns)

        # ISA
        self._parse_isa(text, dati)

        return dati

    def _parse_tables(self, tables: list, dati: DatiDichiarazione, patterns: dict):
        """Cerca voci nelle tabelle."""
        for table in tables:
            for row in table:
                if not row or len(row) < 2:
                    continue
                label = str(row[0] or "").lower()
                for field_name, pats in patterns.items():
                    for pat in pats:
                        if re.search(pat, label, re.IGNORECASE):
                            for cell in reversed(row[1:]):
                                if cell:
                                    val = parse_importo(str(cell))
                                    if val != 0 and getattr(dati, field_name) == 0:
                                        setattr(dati, field_name, val)
                                    break

    def _parse_text(self, text: str, dati: DatiDichiarazione, patterns: dict):
        """Cerca voci nel testo libero."""
        lines = text.split("\n")
        for line in lines:
            line_lower = line.lower()
            for field_name, pats in patterns.items():
                for pat in pats:
                    if re.search(pat, line_lower):
                        nums = re.findall(r"[\d.,]+", line)
                        if nums:
                            val = parse_importo(nums[-1])
                            if val != 0 and getattr(dati, field_name) == 0:
                                setattr(dati, field_name, val)
                        break

    def _parse_isa(self, text: str, dati: DatiDichiarazione):
        """Estrae punteggio ISA."""
        for pat in ISA_PATTERNS["punteggio_isa"]:
            match = re.search(pat + r".*?([\d.,]+)", text, re.IGNORECASE)
            if match:
                val = parse_importo(match.group(1))
                if 0 < val <= 10:
                    dati.punteggio_isa = val
                    return
