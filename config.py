"""Configurazione globale dell'applicazione."""

from pathlib import Path

# Directory di base
BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"

# Crea le directory se non esistono
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Tipi di documento supportati
TIPO_DOCUMENTO = {
    "bilancio": "Bilancio depositato",
    "situazione_contabile": "Situazione contabile",
    "rpf": "Redditi Persone Fisiche",
    "rsc": "Redditi Società di Capitali",
    "irap": "IRAP",
    "visura": "Visura camerale",
    "contributivo": "Estratto contributivo",
    "cedolini": "Cedolini paga",
    "costituzione": "Atto costitutivo",
    "centrale_rischi": "Centrale Rischi",
    "altro": "Altro documento",
}

# Categorie indici di bilancio
CATEGORIE_INDICI = {
    "redditivita": ["ROE", "ROI", "ROS", "EBITDA_margin"],
    "liquidita": ["current_ratio", "quick_ratio", "ccn"],
    "indebitamento": ["debt_equity", "pfn_ebitda", "interest_coverage"],
    "crisi": ["dscr", "patrimonio_netto_positivo", "indice_allerta_settoriale"],
}

# Casse previdenziali
CASSE_PREVIDENZIALI = ["INPS", "ENPAF", "ENPAM", "INPGI"]

# Parametri default analisi previdenziale
PREVIDENZIALE_DEFAULTS = {
    "eta_pensione": 67,
    "tasso_rivalutazione": 0.015,
    "tasso_rendimento_montante": 0.02,
    "coefficiente_trasformazione_67": 0.05575,
}
