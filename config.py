"""Configurazione globale dell'applicazione."""

import os
from pathlib import Path

# Directory di base
BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"

# Crea le directory se non esistono
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Security — Upload
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
MAX_FILES_PER_SESSION = int(os.getenv("MAX_FILES_PER_SESSION", "30"))

# Security — Agent
AGENT_MAX_ITERATIONS = int(os.getenv("AGENT_MAX_ITERATIONS", "15"))

# Environment: "production" | "development"
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")

# Data retention (GDPR)
UPLOAD_RETENTION_HOURS = int(os.getenv("UPLOAD_RETENTION_HOURS", "24"))
OUTPUT_RETENTION_HOURS = int(os.getenv("OUTPUT_RETENTION_HOURS", "48"))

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

# Parametri default analisi previdenziale
PREVIDENZIALE_DEFAULTS = {
    "eta_pensione": 67,
    "tasso_rivalutazione": 0.015,
    "tasso_rendimento_montante": 0.02,
    "coefficiente_trasformazione_67": 0.05575,
}

# Template Pianificazione Fiscale (Beta)
TEMPLATE_BETA_PATH = BASE_DIR / "templates" / "Pianificazione Fiscale_Foglio di Lavoro_Versione Beta.xlsx"

# Costanti fiscali italiane 2025
FISCAL_CONSTANTS = {
    # IRPEF - 3 scaglioni strutturali 2025
    "irpef_brackets": [(28_000, 0.23), (50_000, 0.35), (float("inf"), 0.43)],
    "addizionale_regionale": 0.0173,
    "addizionale_comunale": 0.008,
    # IRES
    "ires_rate": 0.24,
    # IRAP
    "irap_rate_base": 0.039,
    "irap_rates_by_region": {
        "Trento": 0.0268, "Sardegna": 0.0293, "Lombardia": 0.039,
        "Veneto": 0.0408, "Marche": 0.0473, "Lazio": 0.0482, "Campania": 0.0497,
    },
    # INPS Gestione Separata (amministratori SRL)
    "inps_gs_rate_no_copertura": 0.3372,
    "inps_gs_rate_con_copertura": 0.24,
    "inps_gs_massimale": 120_607,
    "inps_gs_split_admin": 1 / 3,
    "inps_gs_split_company": 2 / 3,
    # INPS Artigiani/Commercianti
    "inps_artigiani_rate": 0.24,
    "inps_commercianti_rate": 0.2448,
    "inps_minimale": 18_555,
    "inps_contributo_fisso_artigiani": 4_460.64,
    "inps_contributo_fisso_commercianti": 4_549.70,
    "inps_soglia_addizionale": 55_448,
    "inps_massimale": 120_607,
    # Dividendi
    "dividendi_flat_tax_pf": 0.26,
    "dividendi_holding_exemption": 0.95,
    "dividendi_holding_effective_rate": 0.012,
    # TFM
    "tfm_tassazione_separata_limit": 1_000_000,
    # Break-even thresholds
    "compenso_efficient_zone": 28_000,
    "compenso_breakeven_zone": 50_000,
    "combined_corporate_tax": 0.279,
    "combined_dividendi_tax": 0.466,
}

# Mapping settore CNDCEC per tipo entita
SETTORE_CNDCEC_MAP = {
    "farmacia": "G",
    "commercio": "G",
    "rappresentanze": "G",
    "holding": "K",
    "costruzioni": "F",
    "building": "F",
    "default": "G",
}
