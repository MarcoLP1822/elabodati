"""Pagina analisi di bilancio."""

import streamlit as st
import pandas as pd

from analyzers.bilancio import AnalizzatoreBilancio, calcola_indici
from reports.charts import (
    grafico_dashboard_indici,
    grafico_indice_trend,
    grafico_composizione_patrimoniale,
    grafico_conto_economico,
)
from reports.export import analisi_bilancio_to_excel, indici_to_dataframe
from reports.template_filler import compila_template_bilancio, TEMPLATE_PATH
from core.utils import format_percentuale, format_euro

st.set_page_config(page_title="Analisi di Bilancio", page_icon="📈", layout="wide")
st.title("Analisi di Bilancio")

# Verifica dati disponibili
if not st.session_state.get("dati_bilancio"):
    st.warning("Nessun dato di bilancio disponibile. Vai alla pagina di caricamento per caricare i documenti.")
    st.stop()

dati_bilancio = st.session_state.dati_bilancio

# Esegui analisi (cachata)
if "analisi_bilancio" not in st.session_state or st.session_state.analisi_bilancio is None:
    analyzer = AnalizzatoreBilancio()
    st.session_state.analisi_bilancio = analyzer.analizza(dati_bilancio)

analisi = st.session_state.analisi_bilancio
st.success(f"Analisi completata su {len(analisi.anni)} esercizi: {', '.join(map(str, analisi.anni))}")

# --- Tab layout ---
tab1, tab2, tab3, tab4 = st.tabs(["Dashboard", "Dettaglio Indici", "Stato Patrimoniale", "Conto Economico"])

with tab1:
    st.plotly_chart(grafico_dashboard_indici(analisi), width="stretch")

with tab2:
    @st.fragment
    def sezione_dettaglio_indici():
        categoria = st.selectbox("Categoria", ["redditivita", "liquidita", "indebitamento", "crisi"])
        indici_cat = [i for i in analisi.indici if i.categoria == categoria]
        nomi_unici = list(dict.fromkeys(i.nome for i in indici_cat))

        for nome in nomi_unici:
            serie = [i for i in indici_cat if i.nome == nome]
            col1, col2 = st.columns([2, 1])

            with col1:
                st.plotly_chart(grafico_indice_trend(serie, nome), width="stretch")

            with col2:
                st.markdown(f"**{nome}**")
                st.markdown(f"*{serie[0].nota}*")
                for s in serie:
                    val_str = format_percentuale(s.valore) if s.valore and abs(s.valore) < 100 else (format_euro(s.valore) if s.valore else "N/D")
                    emoji = {"positivo": "🟢", "neutro": "🟡", "negativo": "🟠", "critico": "🔴"}.get(s.giudizio, "⚪")
                    st.markdown(f"{s.anno}: {val_str} {emoji} {s.giudizio}")

    sezione_dettaglio_indici()

with tab3:
    st.plotly_chart(grafico_composizione_patrimoniale(analisi), width="stretch")

    st.subheader("Dati Stato Patrimoniale")
    rows = []
    for d in analisi.dati_bilancio:
        rows.append({
            "Anno": d.anno,
            "Immobilizzazioni": format_euro(d.immobilizzazioni),
            "Attivo Circolante": format_euro(d.attivo_circolante),
            "Totale Attivo": format_euro(d.totale_attivo),
            "Patrimonio Netto": format_euro(d.patrimonio_netto),
            "Debiti": format_euro(d.debiti),
            "Totale Passivo": format_euro(d.totale_passivo),
        })
    st.dataframe(pd.DataFrame(rows), width="stretch")

with tab4:
    st.plotly_chart(grafico_conto_economico(analisi), width="stretch")

    st.subheader("Dati Conto Economico")
    rows = []
    for d in analisi.dati_bilancio:
        rows.append({
            "Anno": d.anno,
            "Ricavi": format_euro(d.ricavi),
            "Valore Produzione": format_euro(d.valore_produzione),
            "Costi Produzione": format_euro(d.costo_produzione),
            "EBITDA": format_euro(d.ebitda),
            "Risultato ante imposte": format_euro(d.risultato_ante_imposte),
            "Utile/Perdita": format_euro(d.utile_perdita),
        })
    st.dataframe(pd.DataFrame(rows), width="stretch")

# --- Export ---
st.divider()
st.subheader("Esporta Report")

# --- Parametri INPS opzionali ---
with st.expander("⚙️ Parametri INPS (opzionale)", expanded=False):
    st.caption("Compila per includere il calcolo contributi INPS nel template")
    
    col_inps1, col_inps2 = st.columns(2)
    
    with col_inps1:
        tipo_contribuente = st.selectbox(
            "Tipo Contribuente",
            options=["Artigiano", "Commerciante"],
            index=0,
            key="inps_tipo"
        )
        
        qualifica = st.selectbox(
            "Qualifica",
            options=["Titolare", "Collaboratore d'età > 21 anni", "Collaboratore d'età < 21 anni"],
            index=0,
            key="inps_qualifica"
        )
        
        reddito_inps = st.number_input(
            "Reddito Imponibile INPS (€)",
            min_value=0.0,
            value=0.0,
            step=1000.0,
            key="inps_reddito",
            help="Reddito per il calcolo dei contributi. Se 0, non compila il foglio INPS."
        )
    
    with col_inps2:
        anzianita_1995 = st.selectbox(
            "Anzianità contributiva al 31/12/1995",
            options=["No", "Sì"],
            index=0,
            key="inps_anzianita"
        )
        
        over_65 = st.selectbox(
            "Over 65 già pensionato INPS",
            options=["No", "Sì"],
            index=0,
            key="inps_over65"
        )
        
        mesi_attivita = st.number_input(
            "Mesi di attività",
            min_value=1,
            max_value=12,
            value=12,
            key="inps_mesi"
        )
        
        acconti_versati = st.number_input(
            "Acconti già versati (€)",
            min_value=0.0,
            value=0.0,
            step=100.0,
            key="inps_acconti"
        )

# Prepara DatiINPS se reddito > 0
from core.models import DatiINPS, DatiIRPEF
dati_inps = None
if st.session_state.get("inps_reddito", 0) > 0:
    dati_inps = DatiINPS(
        tipo_contribuente=st.session_state.get("inps_tipo", "Artigiano"),
        reddito_imponibile=st.session_state.get("inps_reddito", 0),
        qualifica=st.session_state.get("inps_qualifica", "Titolare"),
        anzianita_1995=st.session_state.get("inps_anzianita", "No"),
        over_65_pensionato=st.session_state.get("inps_over65", "No"),
        mesi_attivita=st.session_state.get("inps_mesi", 12),
        acconti_versati=st.session_state.get("inps_acconti", 0)
    )

# --- Parametri IRPEF opzionali ---
with st.expander("💰 Simulatore IRPEF (opzionale)", expanded=False):
    st.caption("Compila per calcolare IRPEF, detrazioni e aliquota reale")
    
    col_irpef1, col_irpef2 = st.columns(2)
    
    with col_irpef1:
        reddito_irpef = st.number_input(
            "Reddito Imponibile (€)",
            min_value=0.0,
            value=0.0,
            step=1000.0,
            key="irpef_reddito",
            help="Reddito complessivo imponibile IRPEF. Se 0, non compila il simulatore."
        )
        
        royalties_irpef = st.number_input(
            "Royalties / Diritti d'autore (€)",
            min_value=0.0,
            value=0.0,
            step=500.0,
            key="irpef_royalties",
            help="Redditi da royalties soggetti a tassazione separata (opzionale)"
        )
    
    with col_irpef2:
        num_figli = st.number_input(
            "Numero figli a carico",
            min_value=0,
            max_value=10,
            value=0,
            key="irpef_figli",
            help="Per detrazione figli a carico"
        )

# Prepara DatiIRPEF se reddito > 0
dati_irpef = None
if st.session_state.get("irpef_reddito", 0) > 0:
    dati_irpef = DatiIRPEF(
        reddito_imponibile=st.session_state.get("irpef_reddito", 0),
        royalties=st.session_state.get("irpef_royalties", 0),
        num_figli=st.session_state.get("irpef_figli", 0)
    )

col_exp1, col_exp2 = st.columns(2)

with col_exp1:
    excel_data = analisi_bilancio_to_excel(analisi)
    st.download_button(
        label="📊 Report Standard",
        data=excel_data,
        file_name=f"analisi_bilancio_{analisi.denominazione or 'report'}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="secondary",
        help="Report con fogli separati per categoria indici"
    )

with col_exp2:
    if TEMPLATE_PATH.exists():
        template_data = compila_template_bilancio(analisi, dati_inps=dati_inps, dati_irpef=dati_irpef)
        extras = []
        if dati_inps:
            extras.append("INPS")
        if dati_irpef:
            extras.append("IRPEF")
        label_extra = " + " + " + ".join(extras) if extras else ""
        st.download_button(
            label=f"📋 Formato Pianificazione Fiscale{label_extra}",
            data=template_data,
            file_name=f"pianificazione_fiscale_{analisi.denominazione or 'report'}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
            help="Template cliente con formule e indici automatici" + (f" - Include: {', '.join(extras)}" if extras else "")
        )
    else:
        st.warning("Template non disponibile")
