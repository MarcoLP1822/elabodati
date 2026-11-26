# ElaboDati — Tool di Analisi Finanziaria

> **In breve.** Uno strumento per commercialisti e consulenti. Gli dai i PDF di un bilancio aziendale, delle dichiarazioni dei redditi o di un estratto contributivo (INPS, ENPAF, ENPAM, INPGI) e lui estrae i numeri, calcola gli indici di salute dell'azienda, stima la pensione futura e compila da solo il foglio Excel di pianificazione fiscale. Si usa dal browser; può usarlo anche Claude come assistente.
>
> **A che punto è:** funzionante, con 83 test automatici sulla parte fiscale. Ultimo lavoro: febbraio 2026.

Applicazione web per l'analisi automatizzata di bilanci aziendali e posizioni previdenziali, con estrazione dati da PDF, calcolo indici e generazione report.

## Funzionalità

### Analisi di Bilancio
- Estrazione automatica dati da bilanci depositati (PDF)
- Calcolo indici di **redditività** (ROE, ROI, ROS, EBITDA margin)
- Calcolo indici di **liquidità** (Current Ratio, Quick Ratio, CCN)
- Calcolo indici di **indebitamento** (Debt/Equity, PFN/EBITDA, Interest Coverage)
- **Indicatori di crisi** d'impresa (DSCR, patrimonio netto, indici allerta)
- Analisi trend multi-anno con grafici interattivi
- Export report Excel

### Analisi Previdenziale
- Estrazione dati da estratti contributivi (INPS, ENPAF, ENPAM, INPGI)
- Proiezione montante contributivo al pensionamento
- Calcolo gap previdenziale e tasso di sostituzione
- Confronto tra casse previdenziali
- Export report Excel

### Classificazione Documenti
- Riconoscimento automatico del tipo di documento (bilancio, dichiarazioni redditi, visure, estratti contributivi, ecc.)
- Supporto PDF e Excel
- Classificazione con livello di confidenza

### Agente AI
- Agente conversazionale basato su Claude (Anthropic) per interrogare i dati
- Server MCP (Model Context Protocol) per esporre le funzionalità ad agenti esterni

## Architettura

```
app.py                    # Entry point Streamlit
agent.py                  # Agente AI (Anthropic Claude)
mcp_server.py             # Server MCP
config.py                 # Configurazione globale
pages/
  1_upload.py             # Upload e classificazione documenti
  2_analisi_bilancio.py   # Analisi di bilancio
  3_analisi_previdenziale.py # Analisi previdenziale
parsers/
  base.py                 # BaseParser (ABC, pdfplumber)
  classifier.py           # Classificatore documenti
  bilancio_parser.py      # Parser bilanci PDF
  dichiarazioni_parser.py # Parser dichiarazioni redditi
  contributivo_parser.py  # Parser estratti contributivi
  excel_parser.py         # Parser file Excel
analyzers/
  base.py                 # BaseAnalyzer (ABC)
  bilancio.py             # Calcolo indici di bilancio
  previdenziale.py        # Analisi previdenziale
core/
  models.py               # Dataclass condivise
  utils.py                # Utility (format_euro, safe_divide, ecc.)
  security.py             # Validazione path, sanitizzazione file, GDPR
reports/
  export.py               # Export Excel
  charts.py               # Grafici Plotly
  template_filler.py      # Compilazione template
templates/                # Template Excel da compilare
uploads/                  # File caricati dall'utente
output/                   # Report generati
docs/                     # Documentazione tecnica
```

## Requisiti

- Python 3.11+
- Chiave API Anthropic (per l'agente AI)

## Installazione

```bash
# Clona il repository
git clone https://github.com/MarcoLP1822/elabodati.git
cd elabodati

# Crea ambiente virtuale
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

# Installa dipendenze
pip install -r requirements.txt
```

## Configurazione

Crea un file `.env` nella root del progetto:

```env
ANTHROPIC_API_KEY=sk-ant-...

# Opzionali
ENVIRONMENT=production          # production | development
MAX_FILE_SIZE_MB=50             # Limite dimensione upload (MB)
MAX_FILES_PER_SESSION=30        # Limite file per sessione
AGENT_MAX_ITERATIONS=15         # Limite iterazioni loop agente
UPLOAD_RETENTION_HOURS=24       # Ore prima della cancellazione automatica upload
OUTPUT_RETENTION_HOURS=48       # Ore prima della cancellazione automatica output
```

## Sicurezza

- **Path validation**: ogni percorso proveniente dall'esterno è validato contro directory consentite (anti path-traversal)
- **Sanitizzazione filename**: nomi file utente ripuliti da componenti pericolosi
- **JSON payload validation**: whitelist di chiavi accettate nei dati in ingresso
- **Rate limiting**: loop agente limitato a N iterazioni
- **Error sanitization**: in produzione nessun dettaglio interno esposto all'utente
- **PII masking**: codici fiscali e dati sensibili mascherati nei log
- **Pulizia automatica**: file scaduti rimossi all'avvio dell'app (GDPR)

Per verificare vulnerabilità note nelle dipendenze:

```bash
pip install pip-audit
pip-audit -r requirements.txt
```

Il file `requirements.lock` contiene il pin esatto di tutte le dipendenze (incluse transitive) per build riproducibili.

## Utilizzo

### Interfaccia Web (Streamlit)

```bash
streamlit run app.py
```

L'app sarà disponibile su `http://localhost:8501`.

### Agente AI (CLI)

```bash
python agent.py
```

### Server MCP

```bash
python mcp_server.py
```

## Documenti Supportati

| Tipo | Formato |
|------|---------|
| Bilancio depositato | PDF |
| Situazione contabile | PDF |
| Redditi Persone Fisiche | PDF |
| Redditi Società di Capitali | PDF |
| IRAP | PDF |
| Visura camerale | PDF |
| Estratto contributivo | PDF |
| Cedolini paga | PDF |
| Atto costitutivo | PDF |
| Centrale Rischi | PDF |
| Dati tabellari | Excel (.xlsx, .xls) |

## Stack Tecnologico

- **Frontend:** Streamlit
- **Parsing PDF:** pdfplumber
- **Data processing:** pandas
- **Grafici:** Plotly
- **Export:** openpyxl
- **AI:** Anthropic Claude
- **Protocollo agenti:** MCP (Model Context Protocol)

## Documentazione

- [Architettura](docs/ARCHITETTURA.md) — Diagrammi dei layer, moduli, flusso dati
- [Workflow Web](docs/WORKFLOW_WEB.md) — Flusso utente nell'interfaccia Streamlit
- [Workflow Agentico](docs/WORKFLOW_AGENTICO.md) — Agent CLI e MCP Server