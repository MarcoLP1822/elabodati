"""Parser per bilanci depositati e situazioni contabili."""

import re
from pathlib import Path

from core.models import DatiBilancio, VoceBilancio
from core.utils import parse_importo, extract_year_from_filename
from parsers.base import BaseParser


# Mapping voci bilancio abbreviato XBRL / formato deposito CCIAA
SP_ATTIVO_PATTERNS = {
    "immobilizzazioni": [
        r"totale\s*immobilizzazioni",
        r"b\)\s*immobilizzazioni",
        r"immobilizzazioni\s*\(b\)",
    ],
    "attivo_circolante": [
        r"totale\s*attivo\s*circolante",
        r"c\)\s*attivo\s*circolante",
    ],
    "rimanenze": [r"rimanenze", r"i\s*-?\s*rimanenze"],
    "crediti_verso_soci": [
        r"crediti\s*verso\s*soci\s*per\s*versamenti",
        r"crediti\s*v/?\s*soci",
        r"a\)\s*crediti\s*verso\s*soci",
    ],
    "crediti_entro": [
        r"crediti.*esigibili\s*entro",
        r"crediti\s*entro\s*l.*esercizio",
        r"crediti\s*entro\s*12\s*mesi",
        r"ii\s*-?\s*crediti.*entro",
    ],
    "crediti_oltre": [
        r"crediti.*esigibili\s*oltre",
        r"crediti\s*oltre\s*l.*esercizio",
        r"crediti\s*oltre\s*12\s*mesi",
        r"ii\s*-?\s*crediti.*oltre",
    ],
    "crediti": [r"totale\s*crediti", r"ii\s*-?\s*crediti"],
    "liquidita": [
        r"disponibilit.*liquide",
        r"iv\s*-?\s*disponibilit",
        r"depositi\s*bancari",
    ],
    "ratei_risconti_attivo": [
        r"d\)\s*ratei\s*e\s*risconti",
        r"ratei\s*e\s*risconti\s*attiv",
        r"totale\s*ratei\s*e\s*risconti\s*attiv",
    ],
    "totale_attivo": [r"totale\s*attivo", r"totale\s*dell.*attivo"],
}

SP_PASSIVO_PATTERNS = {
    "patrimonio_netto": [
        r"totale\s*patrimonio\s*netto",
        r"a\)\s*patrimonio\s*netto",
    ],
    "capitale_sociale": [r"capitale\s*sociale", r"i\s*-?\s*capitale"],
    "debiti": [r"totale\s*debiti", r"d\)\s*debiti"],
    "debiti_breve": [
        r"debiti.*esigibili\s*entro",
        r"debiti\s*a\s*breve",
        r"debiti\s*entro\s*l.*esercizio",
        r"debiti\s*entro\s*12\s*mesi",
    ],
    "debiti_lungo": [
        r"debiti.*esigibili\s*oltre",
        r"debiti\s*a\s*m/?l",
        r"debiti\s*a\s*medio.*lungo",
        r"debiti\s*oltre\s*l.*esercizio",
        r"debiti\s*oltre\s*12\s*mesi",
    ],
    "tfr": [r"trattamento.*fine.*rapporto", r"t\.?f\.?r\.?\s*$", r"c\)\s*trattamento.*fine.*rapporto"],
    "tfm": [
        r"trattamento.*fine.*mandato",
        r"t\.?f\.?m\.?\s*$",
        r"fondo\s*t\.?f\.?m",
    ],
    "fondi_rischi": [
        r"fondi\s*per\s*rischi\s*e\s*oneri",
        r"b\)\s*fondi\s*per\s*rischi",
        r"totale\s*fondi\s*rischi",
        r"fondi\s*oneri\s*e\s*rischi",
    ],
    "ratei_risconti_passivo": [
        r"e\)\s*ratei\s*e\s*risconti",
        r"ratei\s*e\s*risconti\s*passiv",
        r"totale\s*ratei\s*e\s*risconti\s*passiv",
    ],
    "totale_passivo": [r"totale\s*passivo", r"totale\s*del\s*passivo"],
}

CE_PATTERNS = {
    # Ricavi
    "valore_produzione": [
        r"totale\s*valore\s*della?\s*produzione",
        r"a\)\s*valore\s*della?\s*produzione",
    ],
    "ricavi": [r"ricavi\s*delle?\s*vendite", r"1\)\s*ricavi"],
    "altri_ricavi": [r"altri\s*ricavi\s*e\s*proventi", r"5\)\s*altri\s*ricavi"],
    # Costi dettaglio
    "costo_produzione": [
        r"totale\s*costi?\s*della?\s*produzione",
        r"b\)\s*costi?\s*della?\s*produzione",
    ],
    "materie_prime": [
        r"materie\s*prime.*consumo.*merci",
        r"6\)\s*per\s*materie\s*prime",
    ],
    "servizi": [r"7\)\s*per\s*servizi", r"per\s*servizi"],
    "godimento_beni_terzi": [r"8\)\s*per\s*godimento", r"godimento\s*di\s*beni\s*di\s*terzi"],
    "costo_personale": [r"9\)\s*per\s*il\s*personale", r"totale\s*costi?\s*del\s*personale"],
    "salari_stipendi": [r"a\)\s*salari\s*e\s*stipendi", r"salari\s*e\s*stipendi"],
    "oneri_sociali": [r"b\)\s*oneri\s*sociali", r"oneri\s*sociali"],
    "ammortamenti_immateriali": [r"a\).*ammortamento.*immateriali"],
    "ammortamenti_materiali": [r"b\).*ammortamento.*materiali"],
    "svalutazione_crediti": [r"svalutazione\s*dei?\s*crediti", r"d\)\s*svalutazione"],
    "variazione_rimanenze": [r"11\)\s*variazion", r"variazione\s*delle?\s*rimanenze"],
    "accantonamenti": [r"12\)\s*accantonam", r"accantonamenti\s*per\s*rischi"],
    "oneri_diversi": [r"14\)\s*oneri\s*diversi", r"oneri\s*diversi\s*di\s*gestione"],
    # Risultati
    "differenza_ab": [
        r"differenza\s*tra\s*valore\s*e\s*costi",
        r"differenza\s*\(a\s*-?\s*b\)",
    ],
    "oneri_finanziari": [r"interessi\s*e\s*altri\s*oneri\s*finanziari", r"17\-?\s*bis"],
    "proventi_finanziari": [r"totale\s*proventi.*finanziari"],
    "risultato_ante_imposte": [
        r"risultato\s*prima\s*delle?\s*imposte",
        r"risultato\s*ante\s*imposte",
    ],
    "imposte": [r"imposte\s*sul\s*reddito", r"22\)\s*imposte"],
    "utile_perdita": [
        r"utile\s*\(?perdita\)?\s*dell.*esercizio",
        r"23\)\s*utile",
        r"risultato\s*d.*esercizio",
    ],
}


class BilancioParser(BaseParser):
    """Estrae dati di bilancio da PDF depositati."""

    # Pattern forme societarie italiane
    FORME_SOCIETARIE = [
        r"\bS\.?R\.?L\.?S?\.?\b",  # SRL, SRLS, S.R.L., S.R.L.S.
        r"\bS\.?P\.?A\.?\b",  # SPA, S.P.A.
        r"\bS\.?A\.?S\.?\b",  # SAS, S.A.S.
        r"\bS\.?N\.?C\.?\b",  # SNC, S.N.C.
        r"\bS\.?S\.?\b",  # SS, S.S. (società semplice)
        r"\bS\.?A\.?P\.?A\.?\b",  # SAPA, S.A.P.A.
        r"\bSOCIET[AÀ]\s+COOPERATIVA\b",
        r"\bCOOPERATIVA\b",
        r"\bCONSORZIO\b",
    ]

    def can_parse(self, file_path: str | Path) -> bool:
        filename = Path(file_path).stem.lower()
        return any(
            k in filename
            for k in ("bilancio", "situazione contabile", "situazione_contabile")
        )

    def parse(self, file_path: str | Path) -> DatiBilancio:
        file_path = Path(file_path)
        ext = file_path.suffix.lower()

        if ext in (".xlsx", ".xls"):
            return self._parse_excel(file_path)

        text = self.extract_text(file_path)
        tables = self.extract_tables(file_path)

        anno = extract_year_from_filename(file_path.name)
        dati = DatiBilancio(anno=anno or 0)

        # Estrai denominazione dalle prime righe
        dati.denominazione = self._estrai_denominazione(text)

        # Prova prima con le tabelle
        self._parse_tables(tables, dati)

        # Se non ha trovato abbastanza, prova con il testo
        if dati.totale_attivo == 0:
            self._parse_text(text, dati)

        # Calcola voci derivate
        self._calcola_derivati(dati)

        return dati

    def _estrai_denominazione(self, text: str) -> str:
        """
        Estrae la denominazione sociale dalle prime righe del testo.
        
        Cerca righe contenenti forme societarie (SRL, SPA, etc.) escludendo:
        - Righe con versione software (v.X.X.X)
        - Righe con "bilancio" nel testo
        - Righe troppo corte
        """
        lines = text.split("\n")[:15]  # Prime 15 righe
        
        for line in lines:
            line_stripped = line.strip()
            line_upper = line_stripped.upper()
            
            # Salta righe vuote o troppo corte
            if len(line_stripped) < 5:
                continue
            
            # Salta righe con versione software
            if re.match(r"^v\.\d+", line_stripped, re.IGNORECASE):
                continue
            
            # Salta righe con "bilancio"
            if "bilancio" in line_stripped.lower():
                continue
            
            # Salta righe "Dati anagrafici"
            if "dati anagrafici" in line_stripped.lower():
                continue
            
            # Cerca forme societarie
            for pattern in self.FORME_SOCIETARIE:
                if re.search(pattern, line_upper):
                    # Pulisci la denominazione
                    denominazione = line_stripped.strip()
                    return denominazione
        
        return ""

    def _parse_tables(self, tables: list, dati: DatiBilancio):
        """Cerca le voci di bilancio nelle tabelle estratte."""
        for table in tables:
            for row in table:
                if not row or len(row) < 2:
                    continue
                label = str(row[0] or "").strip().lower()
                # Prendi l'ultimo valore numerico nella riga (anno corrente)
                valore = self._find_value_in_row(row)

                self._match_and_set(label, valore, dati)

    def _parse_text(self, text: str, dati: DatiBilancio):
        """Cerca le voci di bilancio nel testo libero."""
        lines = text.split("\n")
        for line in lines:
            line_lower = line.lower().strip()
            # Cerca un numero alla fine della riga
            nums = re.findall(r"[\d.,]+", line)
            if not nums:
                continue
            valore = parse_importo(nums[-1])
            self._match_and_set(line_lower, valore, dati)

    def _match_and_set(self, label: str, valore: float, dati: DatiBilancio):
        """Cerca match tra label e pattern, e imposta il valore nel modello."""
        all_patterns = {
            **SP_ATTIVO_PATTERNS,
            **SP_PASSIVO_PATTERNS,
            **CE_PATTERNS,
        }
        for field_name, patterns in all_patterns.items():
            for pattern in patterns:
                if re.search(pattern, label, re.IGNORECASE):
                    if hasattr(dati, field_name) and getattr(dati, field_name) == 0:
                        setattr(dati, field_name, valore)
                    return

    def _find_value_in_row(self, row: list) -> float:
        """Trova il valore numerico nella riga della tabella."""
        for cell in reversed(row[1:]):
            if cell is None:
                continue
            val = parse_importo(str(cell))
            if val != 0:
                return val
        return 0.0

    def _parse_excel(self, file_path: Path) -> DatiBilancio:
        """Estrae dati di bilancio da un file Excel."""
        import pandas as pd

        anno = extract_year_from_filename(file_path.name)
        dati = DatiBilancio(anno=anno or 0)

        try:
            xls = pd.ExcelFile(file_path)
            for sheet in xls.sheet_names:
                df = pd.read_excel(xls, sheet_name=sheet, header=None)
                for _, row in df.iterrows():
                    cells = [str(c) if pd.notna(c) else "" for c in row]
                    if len(cells) < 2:
                        continue
                    label = cells[0].lower().strip()
                    # Cerca il primo valore numerico nelle celle successive
                    valore = 0.0
                    for cell in reversed(cells[1:]):
                        v = parse_importo(cell)
                        if v != 0:
                            valore = v
                            break
                    if valore != 0:
                        self._match_and_set(label, valore, dati)
        except Exception as e:
            raise RuntimeError(f"Impossibile leggere Excel '{file_path.name}': {e}") from e

        self._calcola_derivati(dati)
        return dati

    def _calcola_derivati(self, dati: DatiBilancio):
        """Calcola EBITDA, PFN e altri valori derivati."""
        # Ammortamenti totali: preferisci la somma dei dettagli se disponibili
        if dati.ammortamenti_immateriali or dati.ammortamenti_materiali:
            dati.ammortamenti = dati.ammortamenti_immateriali + dati.ammortamenti_materiali

        # EBITDA = differenza A-B + ammortamenti
        if dati.differenza_ab != 0:
            dati.ebitda = dati.differenza_ab + dati.ammortamenti

        # Se non abbiamo totale attivo ma abbiamo le componenti
        if dati.totale_attivo == 0:
            dati.totale_attivo = dati.immobilizzazioni + dati.attivo_circolante

        # Fallback crediti: se non abbiamo crediti_entro ma abbiamo crediti totali
        if dati.crediti_entro == 0 and dati.crediti != 0:
            dati.crediti_entro = dati.crediti

        # Se non abbiamo debiti breve/lungo, assumiamo tutto breve
        if dati.debiti_breve == 0 and dati.debiti_lungo == 0 and dati.debiti != 0:
            dati.debiti_breve = dati.debiti

        # Costo personale totale se abbiamo dettagli
        if dati.costo_personale == 0 and (dati.salari_stipendi or dati.oneri_sociali):
            dati.costo_personale = dati.salari_stipendi + dati.oneri_sociali

        # PFN = debiti finanziari - liquidita (semplificato)
        dati.posizione_finanziaria_netta = dati.debiti - dati.liquidita
