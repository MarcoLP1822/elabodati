"""Parser per estratti contributivi e cedolini."""

import re
from pathlib import Path

from core.models import DatiContributivi
from core.utils import parse_importo
from parsers.base import BaseParser


class ContributivoParser(BaseParser):
    """Estrae dati dall'estratto conto contributivo."""

    def can_parse(self, file_path: str | Path) -> bool:
        filename = Path(file_path).stem.lower()
        return any(k in filename for k in ("contributivo", "contributi", "cedolini"))

    def parse(self, file_path: str | Path) -> DatiContributivi:
        file_path = Path(file_path)

        if file_path.suffix.lower() in (".xlsx", ".xls"):
            raise RuntimeError(f"Il file '{file_path.name}' e' un Excel, non un PDF contributivo.")

        text = self.extract_text(file_path)
        tables = self.extract_tables(file_path)

        dati = DatiContributivi()

        # Estrai nome e CF dal testo
        self._parse_anagrafica(text, dati)

        # Prova con tabelle
        if tables:
            self._parse_tables(tables, dati)

        # Fallback su testo
        if not dati.contributi_annuali:
            self._parse_text(text, dati)

        # Calcola totali
        if dati.contributi_annuali:
            dati.montante_maturato = sum(dati.contributi_annuali.values())
            dati.anni_contribuzione = len(dati.contributi_annuali)

        return dati

    def _parse_anagrafica(self, text: str, dati: DatiContributivi):
        """Estrae nome e codice fiscale."""
        # Codice fiscale: 16 caratteri alfanumerici
        cf_match = re.search(r"[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]", text)
        if cf_match:
            dati.codice_fiscale = cf_match.group()

        # Cerca la cassa
        text_lower = text.lower()
        if "enpaf" in text_lower:
            dati.cassa = "ENPAF"
        elif "enpam" in text_lower:
            dati.cassa = "ENPAM"
        elif "inpgi" in text_lower:
            dati.cassa = "INPGI"
        elif "inps" in text_lower:
            dati.cassa = "INPS"

    def _parse_tables(self, tables: list, dati: DatiContributivi):
        """Cerca contributi nelle tabelle."""
        for table in tables:
            for row in table:
                if not row or len(row) < 2:
                    continue

                # Cerca una cella con un anno
                for i, cell in enumerate(row):
                    if cell and re.match(r"^20\d{2}$", str(cell).strip()):
                        anno = int(cell)
                        # Cerca un importo nelle celle successive
                        for j in range(i + 1, len(row)):
                            if row[j]:
                                val = parse_importo(str(row[j]))
                                if val > 0:
                                    dati.contributi_annuali[anno] = dati.contributi_annuali.get(anno, 0) + val
                                    break
                        break

                    # Cerca settimane
                    cell_str = str(cell or "").lower()
                    if "settiman" in cell_str:
                        for j in range(i + 1, len(row)):
                            if row[j] and str(row[j]).strip().isdigit():
                                # Associa settimane all'anno trovato prima
                                pass

    def _parse_text(self, text: str, dati: DatiContributivi):
        """Estrae contributi dal testo libero."""
        lines = text.split("\n")
        for line in lines:
            # Cerca pattern: anno ... importo
            match = re.search(r"(20\d{2}).*?([\d.,]+)\s*$", line)
            if match:
                anno = int(match.group(1))
                valore = parse_importo(match.group(2))
                if valore > 100:  # Filtra valori troppo piccoli
                    dati.contributi_annuali[anno] = dati.contributi_annuali.get(anno, 0) + valore
