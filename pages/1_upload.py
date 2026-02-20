"""Pagina di caricamento e classificazione documenti."""

import json
import time
from pathlib import Path

import streamlit as st
import pandas as pd

from parsers.classifier import classifica_documento
from parsers.bilancio_parser import BilancioParser
from core.security import sanitize_filename, validate_file_size, SecurityError, sanitize_error
from config import (
    TIPO_DOCUMENTO, UPLOAD_DIR, MAX_FILE_SIZE_MB, MAX_FILES_PER_SESSION,
    ENVIRONMENT, UPLOAD_RETENTION_HOURS,
)

st.set_page_config(page_title="Caricamento Documenti", page_icon="📁", layout="wide")
st.title("Caricamento Documenti")

CACHE_FILE = UPLOAD_DIR / "_classificazione_cache.json"


def _salva_cache(classificazione: list[dict]):
    """Salva classificazione su disco per evitare rielaborazione."""
    CACHE_FILE.write_text(json.dumps(classificazione, ensure_ascii=False), encoding="utf-8")


def _carica_cache() -> list[dict] | None:
    """Carica classificazione da cache su disco, con controllo scadenza."""
    if CACHE_FILE.exists():
        # Verifica scadenza cache
        try:
            age_hours = (time.time() - CACHE_FILE.stat().st_mtime) / 3600
            if age_hours > UPLOAD_RETENTION_HOURS:
                CACHE_FILE.unlink()
                return None
        except OSError:
            return None
        try:
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


@st.cache_data(show_spinner="Classificazione documenti in corso...")
def _classifica_file(nomi: tuple[str, ...]) -> list[dict]:
    """Classifica tutti i file (cachata da Streamlit finche' la lista non cambia)."""
    risultati = []
    for nome in nomi:
        tmp_path = UPLOAD_DIR / nome
        if tmp_path.exists():
            risultati.append(classifica_documento(tmp_path))
    return risultati


# --- Sezione 1: Upload nuovi file ---
st.header("1. Carica i documenti")
uploaded_files = st.file_uploader(
    "Trascina qui i tuoi file PDF o Excel",
    type=["pdf", "xlsx", "xls"],
    accept_multiple_files=True,
)

# Quando ci sono nuovi file nell'uploader, salvali su disco
if uploaded_files:
    nomi_salvati = st.session_state.get("_nomi_file_salvati", set())

    if len(nomi_salvati) >= MAX_FILES_PER_SESSION:
        st.error(f"Limite di {MAX_FILES_PER_SESSION} file per sessione raggiunto.")
    else:
        nuovi = False
        for f in uploaded_files:
            if len(nomi_salvati) >= MAX_FILES_PER_SESSION:
                st.warning(f"Limite di {MAX_FILES_PER_SESSION} file raggiunto, restanti ignorati.")
                break
            safe_name = sanitize_filename(f.name)
            if safe_name not in nomi_salvati:
                file_bytes = f.getvalue()
                if not file_bytes:
                    st.warning(f"Il file '{safe_name}' e' vuoto, saltato.")
                    continue
                try:
                    validate_file_size(file_bytes, MAX_FILE_SIZE_MB)
                except SecurityError as exc:
                    st.error(f"File '{safe_name}': {exc}")
                    continue
                tmp_path = UPLOAD_DIR / safe_name
                tmp_path.write_bytes(file_bytes)
                nomi_salvati.add(safe_name)
                nuovi = True
        st.session_state._nomi_file_salvati = nomi_salvati

        if nuovi:
            # Invalida cache session_state per forzare riclassificazione
            st.session_state.pop("classificazione", None)

# --- Da qui in poi: mostra sempre lo stato corrente ---
nomi_salvati = st.session_state.get("_nomi_file_salvati", set())

# Se non ci sono nomi in session_state, prova a recuperare dalla cache disco
if not nomi_salvati:
    cached = _carica_cache()
    if cached:
        # Verifica che i file esistano ancora
        nomi_validi = set()
        for c in cached:
            if (UPLOAD_DIR / c["file"]).exists():
                nomi_validi.add(c["file"])
        if nomi_validi:
            nomi_salvati = nomi_validi
            st.session_state._nomi_file_salvati = nomi_salvati
            st.session_state.classificazione = [c for c in cached if c["file"] in nomi_validi]

if not nomi_salvati:
    st.info("Carica dei file per iniziare.")
    st.stop()

st.success(f"{len(nomi_salvati)} file caricati")

# Pulsante per resettare tutto
if st.button("Rimuovi tutti i file e ricomincia"):
    for nome in nomi_salvati:
        p = UPLOAD_DIR / nome
        if p.exists():
            p.unlink()
    if CACHE_FILE.exists():
        CACHE_FILE.unlink()
    _classifica_file.clear()
    for key in ("_nomi_file_salvati", "classificazione", "dati_bilancio",
                "analisi_bilancio", "dati_contributivi", "analisi_previdenziale",
                "pianificazione_result"):
        st.session_state.pop(key, None)
    st.rerun()

# --- Classificazione (con doppia cache: st.cache_data + session_state) ---
if "classificazione" not in st.session_state or not st.session_state.classificazione:
    # Usa st.cache_data: riesegue solo se la lista di nomi cambia
    classificazione = _classifica_file(tuple(sorted(nomi_salvati)))
    st.session_state.classificazione = classificazione
    _salva_cache(classificazione)

classificazione = st.session_state.classificazione

# --- Sezione 2: Classificazione ---
st.header("2. Classificazione automatica")
if not classificazione:
    st.warning("Nessun documento classificato. Prova a ricaricare i file.")
    st.stop()

df = pd.DataFrame(classificazione)
df["tipo_label"] = df["tipo"].map(lambda t: TIPO_DOCUMENTO.get(t, t))

st.dataframe(
    df[["file", "tipo_label", "confidenza", "anno"]].rename(columns={
        "file": "File",
        "tipo_label": "Tipo Documento",
        "confidenza": "Confidenza",
        "anno": "Anno",
    }),
    width="stretch",
)


# --- Sezione 3: Correzione manuale ---
@st.fragment
def sezione_correzione():
    st.header("3. Correzione manuale (opzionale)")
    st.markdown("Se la classificazione non e' corretta, puoi modificarla qui sotto.")

    cls_list = st.session_state.classificazione
    modificato = False

    for idx, cls in enumerate(cls_list):
        col1, col2 = st.columns([3, 1])
        with col1:
            nuovo_tipo = st.selectbox(
                f"{cls['file']}",
                options=list(TIPO_DOCUMENTO.keys()),
                format_func=lambda t: TIPO_DOCUMENTO[t],
                index=list(TIPO_DOCUMENTO.keys()).index(cls["tipo"])
                if cls["tipo"] in TIPO_DOCUMENTO else 0,
                key=f"tipo_{idx}",
            )
            if cls_list[idx]["tipo"] != nuovo_tipo:
                cls_list[idx]["tipo"] = nuovo_tipo
                modificato = True
        with col2:
            nuovo_anno = st.number_input(
                "Anno", value=cls["anno"] or 2024, key=f"anno_{idx}",
                min_value=2000, max_value=2030,
            )
            if cls_list[idx]["anno"] != nuovo_anno:
                cls_list[idx]["anno"] = nuovo_anno
                modificato = True

    if modificato:
        st.session_state.classificazione = cls_list
        _salva_cache(cls_list)

sezione_correzione()


# --- Sezione 4: Estrazione dati bilancio ---
@st.fragment
def sezione_estrazione():
    cls = st.session_state.classificazione
    bilanci = [c for c in cls if c["tipo"] in ("bilancio", "situazione_contabile")]

    if not bilanci:
        return

    st.header("4. Estrazione dati di bilancio")

    # Mostra risultati precedenti se esistono
    if st.session_state.get("dati_bilancio"):
        st.info(f"Dati gia' estratti per {len(st.session_state.dati_bilancio)} bilanci. Clicca per riestrarre.")
        for d in st.session_state.dati_bilancio:
            with st.expander(f"Bilancio {d.anno}"):
                col1, col2, col3 = st.columns(3)
                col1.metric("Ricavi", f"{d.ricavi:,.0f}")
                col2.metric("Utile/Perdita", f"{d.utile_perdita:,.0f}")
                col3.metric("Patrimonio Netto", f"{d.patrimonio_netto:,.0f}")

    if st.button("Estrai dati dai bilanci", type="primary"):
        parser = BilancioParser()
        dati_list = []
        errori = []
        progress = st.progress(0)

        for i, bil in enumerate(bilanci):
            file_path = UPLOAD_DIR / bil["file"]
            with st.spinner(f"Elaborazione {bil['file']}..."):
                try:
                    dati = parser.parse(file_path)
                    if bil["anno"]:
                        dati.anno = bil["anno"]
                    dati_list.append(dati)
                except Exception as e:
                    errori.append(f"{bil['file']}: {sanitize_error(e, environment=ENVIRONMENT)}")
            progress.progress((i + 1) / len(bilanci))

        if errori:
            for err in errori:
                st.error(err)

        if dati_list:
            st.session_state.dati_bilancio = dati_list
            st.session_state.pop("analisi_bilancio", None)
            st.success(f"Estratti dati da {len(dati_list)} bilanci")

            for d in dati_list:
                with st.expander(f"Bilancio {d.anno}"):
                    col1, col2, col3 = st.columns(3)
                    col1.metric("Ricavi", f"{d.ricavi:,.0f}")
                    col2.metric("Utile/Perdita", f"{d.utile_perdita:,.0f}")
                    col3.metric("Patrimonio Netto", f"{d.patrimonio_netto:,.0f}")

sezione_estrazione()


# --- Sezione 5: Pianificazione Fiscale Completa ---
@st.fragment
def sezione_pianificazione_fiscale():
    """Genera la pianificazione fiscale completa per tutte le entita."""
    # Only show if documents have been uploaded and classified
    cls = st.session_state.get("classificazione")
    if not cls:
        return

    st.header("5. Pianificazione Fiscale Completa")
    st.write("Genera automaticamente la pianificazione fiscale per tutte le aziende trovate nei documenti caricati.")

    # Show previous results if they exist
    if st.session_state.get("pianificazione_result"):
        result = st.session_state.pianificazione_result
        st.info(f"Pianificazione gia' generata: {len(result.get('file_generati', []))} file.")

        # Download buttons for each file
        for file_path in result.get("file_generati", []):
            p = Path(file_path)
            if p.exists():
                with open(p, "rb") as f:
                    st.download_button(
                        label=f"Scarica {p.name}",
                        data=f.read(),
                        file_name=p.name,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )

    if st.button("Genera Pianificazione Fiscale", type="primary"):
        from agent import tool_pianificazione_fiscale_completa

        with st.spinner("Elaborazione in corso... Classificazione, estrazione dati, generazione scenari..."):
            result_json = tool_pianificazione_fiscale_completa(str(UPLOAD_DIR))
            result = json.loads(result_json)

        if result.get("successo"):
            st.success(f"Pianificazione completata! {result.get('entita_analizzate', 0)} entita analizzate.")

            # Show warnings
            for warn in result.get("warnings", []):
                st.warning(warn)

            # Show errors
            for err in result.get("errori", []):
                st.error(err)

            # Download buttons
            for file_path in result.get("file_generati", []):
                p = Path(file_path)
                if p.exists():
                    with open(p, "rb") as f:
                        st.download_button(
                            label=f"Scarica {p.name}",
                            data=f.read(),
                            file_name=p.name,
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        )

            # Show scenario highlights
            scenari = result.get("scenari_per_entita", {})
            if scenari:
                st.subheader("Scenari generati")
                for entita, nomi in scenari.items():
                    st.write(f"**{entita}**: {', '.join(nomi)}")

            # Cache result
            st.session_state.pianificazione_result = result
        else:
            st.error(f"Errore: {result.get('errore', 'Errore sconosciuto')}")

sezione_pianificazione_fiscale()

# Riepilogo
st.divider()
st.markdown("**Prossimo passo:** vai alla pagina di analisi dal menu laterale.")
