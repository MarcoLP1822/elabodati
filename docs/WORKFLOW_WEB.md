# Workflow — Versione Web (Streamlit)

## Panoramica

La versione web di ElaboDati è un'applicazione **Streamlit multi-page** accessibile da browser. L'utente interagisce tramite un'interfaccia grafica per caricare documenti, eseguire analisi e scaricare report.

**Avvio:**
```bash
streamlit run app.py
# → http://localhost:8501
```

---

## Diagramma di Flusso

```
┌────────────────────────────────────────────────────────────────────┐
│                        UTENTE (Browser)                            │
└──────────────────────────┬─────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────────────────┐
│  app.py — Home Page                                                │
│  • Configura layout e page_title                                   │
│  • Inizializza session_state (6 chiavi condivise tra le pagine)    │
│  • Mostra menu laterale con le 3 pagine                            │
└──────────┬──────────────────┬──────────────────┬───────────────────┘
           │                  │                  │
           ▼                  ▼                  ▼
    ┌─────────────┐   ┌──────────────┐   ┌──────────────────┐
    │ 1_upload.py  │   │ 2_analisi_   │   │ 3_analisi_       │
    │ Caricamento  │   │ bilancio.py  │   │ previdenziale.py │
    └─────────────┘   └──────────────┘   └──────────────────┘
```

---

## Step 1 — Caricamento e Classificazione (`pages/1_upload.py`)

### 1.1 Upload Documenti
1. L'utente trascina uno o più file (PDF / Excel) nel widget `st.file_uploader`
2. I file vengono salvati fisicamente nella cartella `uploads/`
3. I nomi dei file salvati sono tracciati in `st.session_state._nomi_file_salvati`

### 1.2 Classificazione Automatica
1. Il sistema invoca `parsers/classifier.py` su ogni file
2. La classificazione avviene in **due fasi**:
   - **Fase 1** — Pattern matching sul nome file (confidenza 0.8)
   - **Fase 2** — Analisi del contenuto PDF con regex (confidenza 0.9)
3. Risultato per ogni file: `{tipo, confidenza, anno, file}`
4. I tipi riconosciuti: `bilancio`, `situazione_contabile`, `rpf`, `rsc`, `irap`, `visura`, `contributivo`, `cedolini`, `costituzione`, `centrale_rischi`, `altro`

### 1.3 Doppia Cache
- **`st.cache_data`** — evita rielaborazione finché la lista di file non cambia
- **Cache JSON su disco** (`uploads/_classificazione_cache.json`) — persiste tra sessioni

### 1.4 Correzione Manuale
- L'utente può sovrascrivere tipo e anno tramite selectbox e number_input
- Le modifiche aggiornano il `session_state` e la cache disco

### 1.5 Estrazione Dati di Bilancio
1. Il sistema filtra i documenti classificati come `bilancio` o `situazione_contabile`
2. Per ogni file, invoca `BilancioParser.parse(file_path)` → `DatiBilancio`
3. I dati estratti vengono salvati in `st.session_state.dati_bilancio`

```
File PDF/Excel ──► classifier.py ──► Tipo + Anno
                                         │
                                         ▼
                         BilancioParser / ContributivoParser
                                         │
                                         ▼
                            session_state.dati_bilancio
                            session_state.dati_contributivi
```

---

## Step 2 — Analisi di Bilancio (`pages/2_analisi_bilancio.py`)

### Prerequisito
`st.session_state.dati_bilancio` deve contenere almeno un `DatiBilancio`. Se vuoto, la pagina mostra un avviso e blocca l'esecuzione.

### 2.1 Calcolo Indici
1. `AnalizzatoreBilancio().analizza(dati_bilancio)` → `AnalisiCompleta`
2. Vengono calcolate 4 categorie di indici su tutti gli esercizi:

| Categoria | Indici calcolati |
|-----------|------------------|
| **Redditività** | ROE, ROI, ROS, EBITDA margin |
| **Liquidità** | Current Ratio, Quick Ratio, CCN |
| **Indebitamento** | Debt/Equity, PFN/EBITDA, Interest Coverage |
| **Crisi d'impresa** | DSCR, Patrimonio Netto positivo, Indice allerta |

3. Ogni indice riceve un **giudizio qualitativo**: `positivo`, `neutro`, `negativo`, `critico`
4. Il risultato viene cachato in `st.session_state.analisi_bilancio`

### 2.2 Visualizzazione (4 Tab)

| Tab | Contenuto |
|-----|-----------|
| **Dashboard** | Grafici 2×2 con tutte le categorie (`grafico_dashboard_indici`) |
| **Dettaglio Indici** | Selezione categoria → grafici trend + giudizi per singolo indice |
| **Stato Patrimoniale** | Grafico composizione attivo/passivo + tabella dati per anno |
| **Conto Economico** | Grafico struttura costi/ricavi + tabella dati per anno |

### 2.3 Parametri Opzionali
- **INPS**: tipo contribuente, qualifica, reddito, anzianità, mesi attività, acconti
- **IRPEF**: reddito imponibile, royalties, figli a carico

### 2.4 Export
- **Download Excel**: `analisi_bilancio_to_excel(analisi)` → file multi-foglio (`BytesIO`)
- **Compilazione Template**: `compila_template_bilancio()` → popola un template Excel preesistente nella cartella `templates/`

---

## Step 3 — Analisi Previdenziale (`pages/3_analisi_previdenziale.py`)

### 3.1 Parametri (Sidebar)
- Età attuale (default: 50)
- Età pensionamento (default: 67)

### 3.2 Reperimento Documenti
1. Cerca nel `session_state.classificazione` documenti di tipo `contributivo` e `cedolini`
2. Se non trovati, offre un uploader dedicato per caricare un estratto contributivo

### 3.3 Estrazione Dati
1. `ContributivoParser.parse(file_path)` → `DatiContributivi` (per ogni estratto contributivo)
2. `DichiarazioniParser.parse(file_path)` → `DatiDichiarazione` (opzionale, per le dichiarazioni RPF)

### 3.4 Analisi
`AnalizzatorePrevidenziale().analizza(dati_contributivi, dichiarazioni, eta_attuale, eta_pensione)` → `AnalisiPrevidenziale`

Calcoli eseguiti:
- **Montante stimato al pensionamento** (interesse composto)
- **Pensione annua e mensile** (montante × coefficiente di trasformazione)
- **Gap previdenziale** (ultimo reddito − pensione stimata)
- **Tasso di sostituzione** (pensione ÷ ultimo reddito)

### 3.5 Visualizzazione
- 4 metriche principali: montante attuale, montante stimato, pensione mensile, tasso sostituzione
- Gap previdenziale mensile + anni mancanti
- Grafico gap previdenziale (`grafico_gap_previdenziale`)
- Dettaglio per cassa (expandable: contributi annuali + montante)

### 3.6 Export
- Download Excel: `analisi_previdenziale_to_excel(analisi)` → file Excel

---

## Gestione dello Stato

Tutto lo stato applicativo transita tramite `st.session_state`:

| Chiave | Tipo | Prodotto da | Consumato da |
|--------|------|-------------|--------------|
| `documenti_caricati` | `list` | `1_upload.py` | — |
| `classificazione` | `list[dict]` | `1_upload.py` | `2_analisi_bilancio.py`, `3_analisi_previdenziale.py` |
| `dati_bilancio` | `list[DatiBilancio]` | `1_upload.py` | `2_analisi_bilancio.py` |
| `analisi_bilancio` | `AnalisiCompleta` | `2_analisi_bilancio.py` | `2_analisi_bilancio.py` |
| `dati_contributivi` | `list[DatiContributivi]` | `1_upload.py` | `3_analisi_previdenziale.py` |
| `analisi_previdenziale` | `AnalisiPrevidenziale` | `3_analisi_previdenziale.py` | `3_analisi_previdenziale.py` |

---

## Flusso Completo End-to-End

```
         ┌──────────────────────────────────────────────────────────┐
         │                    UTENTE                                 │
         └──────────────────────────┬───────────────────────────────┘
                                    │
                    1. Carica PDF / Excel
                                    │
                                    ▼
                   ┌────────────────────────────────┐
                   │  1_upload.py                    │
                   │  Salva in uploads/ →            │
                   │  Classifica (classifier.py) →   │
                   │  Estrai (BilancioParser)        │
                   └────────┬──────────┬────────────┘
                            │          │
              dati_bilancio │          │ classificazione
                            │          │
              ┌─────────────┘          └────────────────┐
              ▼                                         ▼
┌──────────────────────────┐          ┌──────────────────────────────┐
│  2_analisi_bilancio.py   │          │  3_analisi_previdenziale.py  │
│                          │          │                              │
│  AnalizzatoreBilancio →  │          │  ContributivoParser →        │
│  AnalisiCompleta         │          │  AnalizzatorePrevidenziale → │
│                          │          │  AnalisiPrevidenziale        │
│  Dashboard + Grafici +   │          │                              │
│  Tabelle + Export Excel  │          │  Metriche + Grafici +        │
│                          │          │  Export Excel                │
└──────────────────────────┘          └──────────────────────────────┘
```

---

## Pattern Tecnici Utilizzati

| Pattern | Implementazione |
|---------|-----------------|
| **Multi-page App** | `pages/` — navigazione nativa Streamlit |
| **Session State** | Stato condiviso tra pagine via `st.session_state` |
| **Double Cache** | `st.cache_data` + cache JSON su disco |
| **Fragment** | `@st.fragment` per aggiornamenti parziali senza rerun completo |
| **Strategy (Parsers)** | Ogni tipo di documento ha il proprio parser intercambiabile |
| **Dataclass DTO** | Tutti i dati transitano come dataclass tipizzate (`core/models.py`) |
