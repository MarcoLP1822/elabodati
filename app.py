"""Entry point dell'applicazione Streamlit."""

import streamlit as st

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

st.sidebar.success("Seleziona una pagina dal menu sopra.")
