"""Entry point dell'applicazione Streamlit."""

import logging
import streamlit as st

from core.security import cleanup_expired_files, PIIMaskingFilter
from config import UPLOAD_DIR, OUTPUT_DIR, UPLOAD_RETENTION_HOURS, OUTPUT_RETENTION_HOURS

logger = logging.getLogger(__name__)

# Installa il filtro PII sul root logger — maschera automaticamente
# codici fiscali, IBAN e altri dati sensibili in TUTTI i log dell'app.
_root_logger = logging.getLogger()
if not any(isinstance(f, PIIMaskingFilter) for f in _root_logger.filters):
    _root_logger.addFilter(PIIMaskingFilter())

st.set_page_config(
    page_title="Analisi Finanziaria",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("Tool di Analisi Finanziaria")
st.markdown("""
Benvenuto nel tool di analisi finanziaria. Seleziona una sezione dal menu laterale:

1. **Caricamento Documenti** — Carica e classifica automaticamente i documenti
2. **Analisi di Bilancio** — Calcolo indici, trend e indicatori di crisi
3. **Analisi Previdenziale** — Gap previdenziale e proiezioni pensionistiche
""")

# Inizializza session state
if "documenti_caricati" not in st.session_state:
    st.session_state.documenti_caricati = []
if "classificazione" not in st.session_state:
    st.session_state.classificazione = []
if "dati_bilancio" not in st.session_state:
    st.session_state.dati_bilancio = []
if "analisi_bilancio" not in st.session_state:
    st.session_state.analisi_bilancio = None
if "dati_contributivi" not in st.session_state:
    st.session_state.dati_contributivi = []
if "analisi_previdenziale" not in st.session_state:
    st.session_state.analisi_previdenziale = None

# --- Pulizia automatica file scaduti (una volta per sessione) ---
if "cleanup_done" not in st.session_state:
    cleaned = cleanup_expired_files(UPLOAD_DIR, UPLOAD_RETENTION_HOURS)
    cleaned += cleanup_expired_files(OUTPUT_DIR, OUTPUT_RETENTION_HOURS)
    if cleaned > 0:
        logger.info("Pulizia automatica: %d file scaduti rimossi", cleaned)
    st.session_state.cleanup_done = True

st.sidebar.success("Seleziona una pagina dal menu sopra.")

# --- Informativa privacy ---
st.sidebar.divider()
st.sidebar.caption(
    "🔒 I documenti caricati vengono elaborati localmente e "
    "cancellati automaticamente dopo 24 ore. "
    "L'analisi AI invia i dati ai server Anthropic per l'elaborazione."
)
