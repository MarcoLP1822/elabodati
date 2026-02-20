"""Classificatore automatico di documenti."""

import re
from pathlib import Path

from core.utils import get_file_extension


# Pattern di riconoscimento per nome file
FILENAME_PATTERNS = {
    "bilancio": [r"bilancio[\s_]*depositato", r"bilancio[\s_]*\d{4}"],
    "situazione_contabile": [r"situazione[\s_]*contabile"],
    "rpf": [r"rpf[\s_]*\d{4}", r"redditi?[\s_]*persone?[\s_]*fisiche?"],
    "rsc": [r"rsc[\s_]*\d{4}", r"redditi?[\s_]*societ"],
    "irap": [r"irap[\s_]*\d{4}", r"irap[\s_]*da[\s_]*cassetto"],
    "visura": [r"visura"],
    "contributivo": [r"estratto[\s_]*contributivo", r"contributiv"],
    "cedolini": [r"cedolini?"],
    "costituzione": [r"costituzione", r"atto[\s_]*costitutivo"],
    "centrale_rischi": [r"centrale[\s_]*rischi"],
}

# Pattern di riconoscimento per contenuto PDF
CONTENT_PATTERNS = {
    "bilancio": [
        r"stato\s*patrimoniale",
        r"conto\s*economico",
        r"bilancio.*esercizio",
        r"nota\s*integrativa",
    ],
    "situazione_contabile": [
        r"situazione\s*contabile",
        r"bilancio\s*di\s*verifica",
    ],
    "rpf": [
        r"redditi\s*persone\s*fisiche",
        r"modello\s*redditi\s*pf",
        r"quadro\s*r[a-z]",
    ],
    "rsc": [
        r"redditi\s*societ.*capitali",
        r"modello\s*redditi\s*sc",
    ],
    "irap": [r"imposta\s*regionale", r"modello\s*irap"],
    "visura": [r"visura\s*camerale", r"camera\s*di\s*commercio", r"registro\s*imprese"],
    "contributivo": [
        r"estratto\s*conto\s*contributivo",
        r"contributi\s*versati",
        r"posizione\s*assicurativa",
    ],
    "cedolini": [r"cedolino", r"busta\s*paga", r"retribuzione"],
    "centrale_rischi": [r"centrale.*rischi", r"segnalazioni"],
}


def classifica_documento(file_path: str | Path) -> dict:
    """Classifica un documento in base a nome file e contenuto.

    Returns:
        dict con chiavi: tipo, confidenza, anno, dettagli
    """
    file_path = Path(file_path)
    filename = file_path.stem.lower()
    ext = get_file_extension(file_path)

    result = {
        "tipo": "altro",
        "confidenza": 0.0,
        "anno": None,
        "dettagli": "",
        "file": file_path.name,
    }

    # Step 1: Classifica per nome file
    for tipo, patterns in FILENAME_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, filename, re.IGNORECASE):
                result["tipo"] = tipo
                result["confidenza"] = 0.8
                break
        if result["confidenza"] > 0:
            break

    # Step 2: Estrai anno dal nome file
    anni = re.findall(r"(20\d{2})", filename)
    if anni:
        result["anno"] = int(anni[0])

    # Step 3: Se PDF, verifica/migliora con contenuto
    if ext in (".pdf",) and result["confidenza"] < 0.9:
        try:
            from parsers.base import BaseParser

            class _TempParser(BaseParser):
                def parse(self, fp):
                    pass

                def can_parse(self, fp):
                    return True

            parser = _TempParser()
            text = parser.extract_text(file_path)
            text_lower = text[:3000].lower()  # Primi 3000 caratteri

            for tipo, patterns in CONTENT_PATTERNS.items():
                for pattern in patterns:
                    if re.search(pattern, text_lower):
                        if result["tipo"] == "altro" or result["tipo"] == tipo:
                            result["tipo"] = tipo
                            result["confidenza"] = 0.95
                        break
                if result["confidenza"] >= 0.95:
                    break
        except Exception:
            pass  # Se non riesce a leggere il PDF, usa solo il nome file

    # Step 4: Excel
    if ext in (".xlsx", ".xls"):
        result["tipo"] = "excel"
        result["confidenza"] = 0.7

    return result


def classifica_cartella(folder_path: str | Path) -> list[dict]:
    """Classifica tutti i documenti in una cartella.

    Returns:
        Lista di dict con tipo, confidenza, anno, file
    """
    folder = Path(folder_path)
    risultati = []

    for f in sorted(folder.iterdir()):
        if f.is_file() and f.suffix.lower() in (".pdf", ".xlsx", ".xls"):
            risultati.append(classifica_documento(f))

    return risultati
