# Architettura di ElaboDati

## Panoramica

**ElaboDati** è un'applicazione web per l'analisi automatizzata di bilanci aziendali e posizioni previdenziali. Estrae dati da documenti PDF/Excel, calcola indici finanziari, genera report e offre un'interfaccia conversazionale AI.

| Aspetto | Dettaglio |
|---------|-----------|
| **Linguaggio** | Python 3.11+ |
| **Frontend** | Streamlit (multi-page app) |
| **AI** | Anthropic Claude |
| **Protocollo agenti** | Model Context Protocol (MCP) |
| **Estrazione PDF** | pdfplumber |
| **Grafici** | Plotly |
| **Export** | openpyxl / pandas |

---

## Diagramma dei Layer

```
┌─────────────────────────────────────────────────────────────────┐
│                     INTERFACCE DI ACCESSO                       │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────┐    │
│  │  Streamlit    │  │  Agent CLI   │  │  MCP Server        │    │
│  │  (app.py +    │  │  (agent.py)  │  │  (mcp_server.py)   │    │
│  │   pages/)     │  │              │  │                    │    │
│  └──────┬───────┘  └──────┬───────┘  └────────┬───────────┘    │
└─────────┼─────────────────┼───────────────────┼────────────────┘
          │                 │                   │
          ▼                 ▼                   ▼
┌─────────────────────────────────────────────────────────────────┐
│                     LOGICA DI BUSINESS                          │
│  ┌──────────────────────┐  ┌──────────────────────────────┐    │
│  │  analyzers/           │  │  reports/                     │    │
│  │  • bilancio.py        │  │  • charts.py                  │    │
│  │  • previdenziale.py   │  │  • export.py                  │    │
│  │  • base.py            │  │  • template_filler.py         │    │
│  └──────────┬───────────┘  └──────────────┬─────────────────┘   │
└─────────────┼─────────────────────────────┼────────────────────┘
              │                             │
              ▼                             │
┌─────────────────────────────────────────────────────────────────┐
│                     ESTRAZIONE DATI                             │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  parsers/                                                 │   │
│  │  • classifier.py       → Classificazione automatica doc   │   │
│  │  • bilancio_parser.py  → SP + CE da bilanci PDF           │   │
│  │  • dichiarazioni_parser.py → RPF, RSC, IRAP da PDF       │   │
│  │  • contributivo_parser.py  → Estratti contributivi PDF    │   │
│  │  • excel_parser.py     → File Excel generici              │   │
│  │  • base.py             → BaseParser (pdfplumber)          │   │
│  └──────────────────────────┬───────────────────────────────┘   │
└─────────────────────────────┼──────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FONDAMENTA (core/)                          │
│  ┌───────────────────┐  ┌────────────────┐  ┌───────────────┐  │
│  │  models.py         │  │  utils.py       │  │  security.py  │  │
│  │  Dataclass         │  │  parse_importo  │  │  validate_path│  │
│  │  condivise         │  │  safe_divide    │  │  sanitize_fn  │  │
│  │                    │  │  format_euro    │  │  cleanup, PII │  │
│  └───────────────────┘  └────────────────┘  └───────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Struttura del Progetto

```
elabodati/
├── app.py                          # Entry point Streamlit
├── agent.py                        # Agente AI conversazionale (752 loc)
├── mcp_server.py                   # Server MCP per agenti esterni (428 loc)
├── config.py                       # Configurazione globale
├── requirements.txt                # Dipendenze Python
│
├── pages/                          # Pagine Streamlit (multi-page)
│   ├── 1_upload.py                 #   Upload & classificazione documenti
│   ├── 2_analisi_bilancio.py       #   Dashboard analisi di bilancio
│   └── 3_analisi_previdenziale.py  #   Analisi previdenziale
│
├── parsers/                        # Estrazione dati da documenti
│   ├── base.py                     #   BaseParser (ABC) — pdfplumber
│   ├── classifier.py               #   Classificatore automatico documenti
│   ├── bilancio_parser.py          #   Parser bilanci depositati (340 loc)
│   ├── dichiarazioni_parser.py     #   Parser dichiarazioni redditi
│   ├── contributivo_parser.py      #   Parser estratti contributivi
│   └── excel_parser.py             #   Parser file Excel generici
│
├── analyzers/                      # Logica di calcolo
│   ├── base.py                     #   BaseAnalyzer (ABC)
│   ├── bilancio.py                 #   Calcolo indici di bilancio
│   └── previdenziale.py            #   Proiezioni previdenziali
│
├── core/                           # Modelli dati, utility e sicurezza
│   ├── models.py                   #   Dataclass condivise (9 modelli)
│   ├── utils.py                    #   Funzioni helper (parse, format)
│   └── security.py                 #   Validazione path, sanitizzazione, GDPR
│
├── reports/                        # Generazione output
│   ├── charts.py                   #   Grafici Plotly
│   ├── export.py                   #   Export Excel (BytesIO)
│   └── template_filler.py          #   Compilazione template cliente
│
├── templates/                      # Template Excel da compilare
├── uploads/                        # File caricati dall'utente
├── output/                         # Report generati
└── docs/                           # Documentazione
```

---

## Moduli in Dettaglio

### 1. Entry Points

#### `app.py` — Streamlit Home

Entry point dell'app. Configura la pagina, inizializza il `session_state` con le chiavi condivise tra le pagine:

| Chiave session_state | Tipo | Descrizione |
|----------------------|------|-------------|
| `documenti_caricati` | `list` | File caricati dall'utente |
| `classificazione` | `list[dict]` | Risultati classificazione |
| `dati_bilancio` | `list[DatiBilancio]` | Dati estratti dai bilanci |
| `analisi_bilancio` | `AnalisiCompleta \| None` | Risultato analisi di bilancio |
| `dati_contributivi` | `list[DatiContributivi]` | Dati estratti dagli estratti contributivi |
| `analisi_previdenziale` | `AnalisiPrevidenziale \| None` | Risultato analisi previdenziale |

#### `agent.py` — Agente AI (CLI)

Agente conversazionale basato su **Anthropic Claude** (modello `claude-haiku-4-5-20251001`). Implementa il pattern **tool-use** con i seguenti strumenti:

| Tool | Descrizione |
|------|-------------|
| `lista_analisi_disponibili` | Elenca le analisi supportate |
| `classifica_documento` | Classifica un singolo file |
| `classifica_cartella` | Classifica tutti i file in una cartella |
| `estrai_dati_bilancio` | Estrae SP + CE da un PDF di bilancio |
| `estrai_dati_dichiarazione` | Estrae dati da dichiarazioni redditi |
| `estrai_dati_contributivi` | Estrae dati da estratti contributivi |
| `calcola_indici_bilancio` | Calcola tutti gli indici finanziari |
| `analisi_bilancio_completa` | Pipeline end-to-end bilancio → indici → report |
| `analisi_previdenziale` | Gap previdenziale e proiezione pensionistica |

**Classe principale:** `FinancialAgent` — gestisce il loop conversazionale: messaggio utente → Claude → tool call → risposta.

#### `mcp_server.py` — Server MCP

Espone le stesse funzionalità dell'agente tramite il **Model Context Protocol** (via `FastMCP`), consentendo a qualsiasi client MCP-compatibile di utilizzare gli strumenti di analisi. I tool sono decorati con `@mcp.tool()`.

---

### 2. Parsers (`parsers/`)

Tutti i parser ereditano da `BaseParser`, che fornisce:
- `extract_text(file_path) → str` — estrazione testo completo via **pdfplumber**
- `extract_tables(file_path) → list[list[list[str]]]` — estrazione tabelle strutturate
- `parse(file_path) → dataclass` — metodo astratto, restituisce il modello dati tipizzato
- `can_parse(file_path) → bool` — verifica se il parser gestisce il file

```
BaseParser (ABC)
  ├── BilancioParser       → DatiBilancio
  ├── DichiarazioniParser  → DatiDichiarazione
  ├── ContributivoParser   → DatiContributivi
  └── ExcelParser          → dict[str, DataFrame]
```

#### `classifier.py` — Classificatore Documenti

Classifica i documenti con un approccio a **due fasi**:

1. **Classificazione per nome file** — regex su pattern noti (confidenza 0.8)
2. **Classificazione per contenuto PDF** — regex sul testo estratto (confidenza 0.9)

Restituisce `{tipo, confidenza, anno, dettagli, file}`.

Tipi riconosciuti: `bilancio`, `situazione_contabile`, `rpf`, `rsc`, `irap`, `visura`, `contributivo`, `cedolini`, `costituzione`, `centrale_rischi`, `altro`.

#### `bilancio_parser.py` — Parser Bilanci

Il parser più complesso (340 righe). Estrae dati da bilanci depositati alla Camera di Commercio riconoscendo:

- **Stato Patrimoniale**: immobilizzazioni, attivo circolante, crediti (entro/oltre), liquidità, patrimonio netto, debiti (breve/lungo), TFR, TFM, fondi rischi
- **Conto Economico**: ricavi, valore produzione, costi per categoria (materie prime, servizi, personale, ammortamenti), EBITDA, risultato ante imposte, utile/perdita
- **Posizione Finanziaria Netta** (calcolata)

Utilizza dizionari di pattern regex per mappare le voci XBRL/formato CCIAA ai campi del modello `DatiBilancio`.

---

### 3. Analyzers (`analyzers/`)

Ereditano da `BaseAnalyzer` (ABC) con interfaccia:

```python
class BaseAnalyzer(ABC):
    def analizza(self, dati) -> Any: ...
    def get_nome_analisi(self) -> str: ...
    def get_descrizione(self) -> str: ...
```

#### `bilancio.py` — Analizzatore di Bilancio

Calcola 4 categorie di indici:

| Categoria | Indici | Formula |
|-----------|--------|---------|
| **Redditività** | ROE, ROI, ROS, EBITDA margin | Utili ÷ Capitali impiegati |
| **Liquidità** | Current Ratio, Quick Ratio, CCN | Attività ÷ Passività correnti |
| **Indebitamento** | Debt/Equity, PFN/EBITDA, Interest Coverage | Debiti vs risorse proprie |
| **Crisi** | DSCR, Patrimonio Netto positivo, Indice allerta | Indicatori Codice Crisi d'Impresa |

Ogni indice ha un **giudizio qualitativo** basato su soglie predefinite:
- `positivo` → sopra benchmark di settore
- `neutro` → nella norma
- `negativo` → sotto la soglia minima
- `critico` → situazione allarmante

**Classe `AnalizzatoreBilancio`**: prende una lista di `DatiBilancio` (multi-anno), calcola gli indici per ogni esercizio e restituisce un `AnalisiCompleta`.

#### `previdenziale.py` — Analizzatore Previdenziale

| Calcolo | Descrizione |
|---------|-------------|
| `stima_montante_futuro` | Proiezione del montante al pensionamento con interesse composto |
| `stima_pensione` | Pensione annua = montante × coefficiente di trasformazione |
| Gap previdenziale | Differenza tra ultimo reddito e pensione stimata |
| Tasso di sostituzione | pensione ÷ ultimo reddito |

Parametri default da `config.py`: età pensione 67, tasso rivalutazione 1.5%, rendimento montante 2%, coefficiente trasformazione 5.575%.

Supporta casse: INPS, ENPAF, ENPAM, INPGI.

---

### 4. Core (`core/`)

#### `models.py` — Modelli Dati (Dataclass)

| Modello | Descrizione | Campi principali |
|---------|-------------|------------------|
| `VoceBilancio` | Singola voce SP/CE | codice, descrizione, valore, anno, sezione |
| `DatiBilancio` | Bilancio completo | ~40 campi (attivo, passivo, CE, derivati) |
| `IndiciResult` | Singolo indice calcolato | nome, valore, categoria, anno, giudizio |
| `AnalisiCompleta` | Analisi multi-anno | denominazione, anni, dati_bilancio, indici |
| `DatiContributivi` | Estratto contributivo | contributi_annuali, montante, cassa |
| `AnalisiPrevidenziale` | Risultato previdenziale | montante, pensione stimata, gap, tasso |
| `DatiDichiarazione` | Dichiarazione redditi | tipo, redditi, imposte, ISA |
| `DatiINPS` | Parametri contributi INPS | tipo_contribuente, reddito, qualifica |
| `DatiIRPEF` | Parametri simulatore IRPEF | reddito_imponibile, royalties, figli |

#### `utils.py` — Utility

| Funzione | Descrizione |
|----------|-------------|
| `parse_importo(text)` | Converte importi italiani ("1.234,56") in float |
| `safe_divide(num, den)` | Divisione sicura (None se denominatore = 0) |
| `format_euro(value)` | Formatta in euro italiano ("1.234,56") |
| `format_percentuale(value)` | Formatta come percentuale ("12,34%") |
| `extract_year_from_filename(name)` | Estrae anno 4 cifre da nome file |
| `get_file_extension(path)` | Estensione file in minuscolo |

#### `security.py` — Sicurezza e GDPR

| Funzione / Classe | Descrizione |
|----------|-------------|
| `validate_path(file_path, allowed_roots)` | Anti path-traversal: verifica che il percorso sia sotto directory consentite |
| `validate_folder_path(folder_path, allowed_roots)` | Come sopra, per directory |
| `sanitize_filename(filename)` | Rimuove componenti di path pericolosi, caratteri non sicuri, nomi riservati Windows |
| `validate_file_size(file_bytes, max_size_mb)` | Verifica che il file non superi il limite dimensione |
| `validate_json_payload(raw, allowed_keys)` | Whitelist di chiavi JSON accettate |
| `sanitize_error(exception)` | In produzione restituisce messaggi generici; in development il dettaglio completo |
| `cleanup_expired_files(directory, max_age_hours)` | Rimuove file più vecchi della retention (GDPR) |
| `mask_pii(text)` | Maschera codici fiscali e altri dati sensibili |
| `PIIMaskingFilter` | Filtro logging che applica `mask_pii` automaticamente a tutti i log |

---

### 5. Reports (`reports/`)

#### `charts.py` — Grafici Plotly

| Funzione | Output |
|----------|--------|
| `grafico_indice_trend` | Andamento temporale di un indice (linea + marker colorati per giudizio) |
| `grafico_dashboard_indici` | Dashboard 2×2 con tutte le categorie |
| `grafico_composizione_patrimoniale` | Composizione attivo/passivo (stacked bar) |
| `grafico_conto_economico` | Struttura costi/ricavi |
| `grafico_gap_previdenziale` | Visualizzazione gap pensionistico |

Palette colori consistenti per giudizio (`positivo` → verde, `critico` → rosso scuro) e per categoria.

#### `export.py` — Export Excel

- `analisi_bilancio_to_excel(AnalisiCompleta) → BytesIO` — Excel multi-foglio: dati bilancio, indici per categoria (pivot anno×indice), tutti gli indici
- `analisi_previdenziale_to_excel(AnalisiPrevidenziale) → BytesIO` — riepilogo + dettaglio contributi
- `save_excel(BytesIO, filename)` — salva su disco nella cartella `output/`

#### `template_filler.py` — Compilazione Template Cliente

Compila un template Excel preesistente (nella cartella `templates/`) con i dati estratti. I mapping righe ↔ campi sono definiti come dizionari costanti:

- **Foglio "Analisi di Bilancio"**: stato patrimoniale (righe 3-17), conto economico (righe 22-66), fino a 4 anni per colonna (C-F)
- **Foglio "Dichiarazioni"**: dati RPF/RSC/IRAP
- **Foglio "Contributi INPS"**: calcolo contributi artigiani/commercianti

---

### 6. Pages Streamlit (`pages/`)

#### `1_upload.py` — Caricamento Documenti

Flusso:
1. L'utente trascina file PDF/Excel nell'uploader
2. I file vengono salvati nella cartella `uploads/`
3. Viene eseguita la classificazione automatica (`classifier.py`)
4. Risultati mostrati in una tabella editabile
5. L'utente può correggere manualmente tipo/anno
6. Viene avviata l'estrazione dei dati di bilancio → `session_state.dati_bilancio`

**Caching**: doppio livello — `st.cache_data` (per evitare rielaborazione) + cache JSON su disco (per persistere tra sessioni).

#### `2_analisi_bilancio.py` — Analisi di Bilancio

Layout a tab:
- **Dashboard**: grafici 2×2 con tutti gli indici
- **Dettaglio Indici**: selezione categoria, grafici trend + giudizi per indice
- **Stato Patrimoniale**: grafico composizione + tabella dati
- **Conto Economico**: grafico struttura + tabella dati

Export: download Excel diretto e compilazione template cliente.

#### `3_analisi_previdenziale.py` — Analisi Previdenziale

- Parametri in sidebar (età attuale, età pensionamento)
- Estrazione automatica documenti contributivi classificati
- Upload diretto se nessun estratto trovato
- Metriche: montante attuale, montante stimato, pensione mensile, tasso sostituzione
- Grafico gap previdenziale
- Export Excel

---

## Flusso Dati

```
                          Upload PDF/Excel
                                │
                                ▼
                    ┌───────────────────────┐
                    │    classifier.py       │
                    │  (nome file + contenuto│
                    │   → tipo documento)    │
                    └───────────┬───────────┘
                                │
                    ┌───────────┴───────────┐
                    ▼                       ▼
          ┌─────────────────┐    ┌──────────────────────┐
          │ BilancioParser  │    │ ContributivoParser    │
          │ → DatiBilancio  │    │ → DatiContributivi    │
          └────────┬────────┘    └──────────┬───────────┘
                   │                        │
                   ▼                        ▼
          ┌─────────────────┐    ┌──────────────────────┐
          │ AnalizzatoreBil.│    │ AnalizzatorePrevidenz.│
          │ → IndiciResult  │    │ → AnalisiPrevidenz.   │
          │ → AnalisiCompl. │    │                       │
          └────────┬────────┘    └──────────┬───────────┘
                   │                        │
                   ▼                        ▼
          ┌─────────────────────────────────────────┐
          │          reports/                         │
          │  • charts.py    → Plotly figures          │
          │  • export.py    → Excel BytesIO           │
          │  • template_filler.py → Template compilato│
          └─────────────────────────────────────────┘
```

---

## Dipendenze Esterne

| Pacchetto | Versione | Utilizzo |
|-----------|----------|----------|
| `streamlit` | 1.53.0 | Framework web UI |
| `pdfplumber` | 0.11.9 | Estrazione testo e tabelle da PDF |
| `pandas` | 2.2.3 | Manipolazione dati tabulari |
| `plotly` | 6.5.2 | Grafici interattivi |
| `openpyxl` | 3.1.5 | Lettura/scrittura Excel |
| `mcp[cli]` | 1.25.0 | Model Context Protocol SDK |
| `anthropic` | 0.77.1 | Client API Anthropic Claude |
| `python-dotenv` | 1.1.0 | Caricamento variabili `.env` |

---

## Configurazione

La configurazione è centralizzata in `config.py`:

| Parametro | Valore | Descrizione |
|-----------|--------|-------------|
| `UPLOAD_DIR` | `./uploads/` | Directory file caricati |
| `OUTPUT_DIR` | `./output/` | Directory report generati |
| `TIPO_DOCUMENTO` | dict (11 tipi) | Mapping codice → etichetta documento |
| `CATEGORIE_INDICI` | dict (4 categorie) | Raggruppamento indici di bilancio |
| `CASSE_PREVIDENZIALI` | list | INPS, ENPAF, ENPAM, INPGI |
| `PREVIDENZIALE_DEFAULTS` | dict | Parametri default analisi previdenziale |
| `MAX_FILE_SIZE_MB` | 50 | Limite dimensione upload (MB) |
| `MAX_FILES_PER_SESSION` | 30 | Limite file per sessione |
| `AGENT_MAX_ITERATIONS` | 15 | Limite iterazioni loop agente |
| `ENVIRONMENT` | `production` | `production` o `development` |
| `UPLOAD_RETENTION_HOURS` | 24 | Ore prima della cancellazione automatica upload |
| `OUTPUT_RETENTION_HOURS` | 48 | Ore prima della cancellazione automatica output |

**Variabili d'ambiente** (file `.env`):

| Variabile | Descrizione |
|-----------|-------------|
| `ANTHROPIC_API_KEY` | Chiave API per l'agente AI |
| `ENVIRONMENT` | `production` (default) o `development` |
| `MAX_FILE_SIZE_MB` | Limite dimensione file upload |
| `MAX_FILES_PER_SESSION` | Limite numero file per sessione |
| `AGENT_MAX_ITERATIONS` | Limite iterazioni agente AI |
| `UPLOAD_RETENTION_HOURS` | Retention file caricati (ore) |
| `OUTPUT_RETENTION_HOURS` | Retention report generati (ore) |

---

## Pattern Architetturali

| Pattern | Dove | Descrizione |
|---------|------|-------------|
| **Abstract Base Classes** | `BaseParser`, `BaseAnalyzer` | Interfaccia comune per parser e analyzer |
| **Strategy** | Parsers | Ogni tipo di documento ha il proprio parser intercambiabile |
| **Dataclass as DTO** | `core/models.py` | Tutti i dati transitano come dataclass tipizzate |
| **Tool Use (AI)** | `agent.py` | Claude chiama strumenti definiti come JSON schema |
| **Multi-page App** | `pages/` | Pattern nativo Streamlit per navigazione |
| **Double Cache** | `1_upload.py` | `st.cache_data` + cache JSON su file system |
| **Session State** | `pages/` | Stato condiviso tra pagine tramite `st.session_state` |
| **Fragment** | `pages/` | `@st.fragment` per aggiornamento parziale senza rerun totale |

---

## Modalità di Esecuzione

### 1. Interfaccia Web (Streamlit)
```bash
streamlit run app.py
# → http://localhost:8501
```

### 2. Agente AI (CLI interattivo)
```bash
python agent.py
# → Loop conversazionale in terminale
```

### 3. Server MCP (per agenti esterni)
```bash
python mcp_server.py
# → Server MCP su stdio
```
