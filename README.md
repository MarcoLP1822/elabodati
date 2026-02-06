# 📊 ElaboDati — Tool di Analisi Finanziaria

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
app.py                  # Entry point Streamlit
agent.py                # Agente AI (Anthropic Claude)
mcp_server.py           # Server MCP
config.py               # Configurazione globale
pages/
  1_upload.py           # Upload e classificazione documenti
  2_analisi_bilancio.py # Analisi di bilancio
  3_analisi_previdenziale.py # Analisi previdenziale
parsers/
  classifier.py         # Classificatore documenti
  bilancio_parser.py    # Parser bilanci PDF
  dichiarazioni_parser.py # Parser dichiarazioni redditi
  contributivo_parser.py  # Parser estratti contributivi
  excel_parser.py       # Parser file Excel
analyzers/
  bilancio.py           # Calcolo indici di bilancio
  previdenziale.py      # Analisi previdenziale
core/
  models.py             # Dataclass condivise
  utils.py              # Utility (format_euro, safe_divide, ecc.)
reports/
  export.py             # Export Excel
  charts.py             # Grafici Plotly
  template_filler.py    # Compilazione template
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
```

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
- **AI:** Anthropic Claude (Haiku 4.5)
- **Protocollo agenti:** MCP (Model Context Protocol)