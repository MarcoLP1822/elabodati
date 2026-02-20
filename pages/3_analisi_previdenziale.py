"""Pagina analisi previdenziale."""

import streamlit as st
import pandas as pd

from parsers.contributivo_parser import ContributivoParser
from parsers.dichiarazioni_parser import DichiarazioniParser
from analyzers.previdenziale import AnalizzatorePrevidenziale
from reports.charts import grafico_gap_previdenziale
from reports.export import analisi_previdenziale_to_excel
from core.utils import format_euro, format_percentuale
from core.security import sanitize_filename, validate_file_size, SecurityError, sanitize_error
from config import UPLOAD_DIR, MAX_FILE_SIZE_MB, ENVIRONMENT

st.set_page_config(page_title="Analisi Previdenziale", page_icon="🏦", layout="wide")
st.title("Analisi Previdenziale")

# --- Parametri nella sidebar (non causa rerun della parte principale) ---
st.sidebar.header("Parametri")
eta_attuale = st.sidebar.number_input("Eta attuale", min_value=20, max_value=75, value=50)
eta_pensione = st.sidebar.number_input("Eta pensionamento", min_value=60, max_value=75, value=67)


@st.fragment
def sezione_analisi_previdenziale():
    classificazione = st.session_state.get("classificazione", [])

    docs_contributivi = [c for c in classificazione if c["tipo"] == "contributivo"]
    docs_cedolini = [c for c in classificazione if c["tipo"] == "cedolini"]
    docs_rpf = [c for c in classificazione if c["tipo"] == "rpf"]

    if not docs_contributivi and not docs_cedolini:
        st.info("Nessun estratto contributivo trovato tra i documenti caricati. Puoi caricarne uno qui sotto.")
        uploaded = st.file_uploader("Carica estratto contributivo", type=["pdf"], key="contrib_upload")
        if uploaded:
            safe_name = sanitize_filename(uploaded.name)
            file_bytes = uploaded.getvalue()
            if file_bytes:
                try:
                    validate_file_size(file_bytes, MAX_FILE_SIZE_MB)
                except SecurityError as exc:
                    st.error(str(exc))
                    return
                tmp_path = UPLOAD_DIR / safe_name
                tmp_path.write_bytes(file_bytes)
                docs_contributivi = [{"file": safe_name, "tipo": "contributivo", "anno": None}]
            else:
                st.error("Il file caricato e' vuoto.")
                return

    if not docs_contributivi and not docs_cedolini:
        return

    # Mostra risultati precedenti
    if st.session_state.get("analisi_previdenziale"):
        analisi = st.session_state.analisi_previdenziale
        _mostra_risultati(analisi)
        st.divider()
        st.info("Clicca per ricalcolare con nuovi parametri.")

    if st.button("Esegui Analisi Previdenziale", type="primary"):
        contrib_parser = ContributivoParser()
        dati_contributivi = []
        for doc in docs_contributivi + docs_cedolini:
            file_path = UPLOAD_DIR / doc["file"]
            with st.spinner(f"Elaborazione {doc['file']}..."):
                try:
                    dati = contrib_parser.parse(file_path)
                    dati_contributivi.append(dati)
                except Exception as e:
                    st.error(f"Errore elaborazione {doc['file']}: {sanitize_error(e, environment=ENVIRONMENT)}")

        dich_parser = DichiarazioniParser()
        dichiarazioni = []
        for doc in docs_rpf:
            file_path = UPLOAD_DIR / doc["file"]
            with st.spinner(f"Elaborazione {doc['file']}..."):
                try:
                    dich = dich_parser.parse(file_path)
                    dichiarazioni.append(dich)
                except Exception as e:
                    st.error(f"Errore elaborazione {doc['file']}: {sanitize_error(e, environment=ENVIRONMENT)}")

        if not dati_contributivi:
            st.error("Nessun dato contributivo estratto. Verifica i file caricati.")
            return

        analyzer = AnalizzatorePrevidenziale()
        analisi = analyzer.analizza(
            dati_contributivi=dati_contributivi,
            dichiarazioni=dichiarazioni if dichiarazioni else None,
            eta_attuale=eta_attuale,
            eta_pensione=eta_pensione,
        )
        st.session_state.analisi_previdenziale = analisi

        _mostra_risultati(analisi)


def _mostra_risultati(analisi):
    st.success("Analisi completata!")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Montante attuale", format_euro(analisi.montante_attuale))
    col2.metric("Montante stimato", format_euro(analisi.montante_stimato_pensione))
    col3.metric("Pensione mensile", format_euro(analisi.pensione_mensile_stimata))
    col4.metric("Tasso sostituzione", format_percentuale(analisi.tasso_sostituzione))

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Gap Previdenziale")
        st.metric("Gap mensile", format_euro(analisi.gap_previdenziale_mensile))
        st.metric("Anni mancanti", analisi.anni_mancanti)

    with col2:
        st.plotly_chart(grafico_gap_previdenziale(analisi), width="stretch")

    st.subheader("Dettaglio per Cassa")
    for cassa in analisi.dettaglio_casse:
        with st.expander(f"Cassa: {cassa.cassa or 'Non identificata'} - Anni: {cassa.anni_contribuzione}"):
            if cassa.contributi_annuali:
                df_cassa = pd.DataFrame([
                    {"Anno": anno, "Contributi": format_euro(importo)}
                    for anno, importo in sorted(cassa.contributi_annuali.items())
                ])
                st.dataframe(df_cassa, width="stretch")
            st.metric("Montante", format_euro(cassa.montante_maturato))

    st.divider()
    excel_data = analisi_previdenziale_to_excel(analisi)
    st.download_button(
        label="Scarica Report Excel",
        data=excel_data,
        file_name=f"analisi_previdenziale_{analisi.nome or 'report'}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )


sezione_analisi_previdenziale()
