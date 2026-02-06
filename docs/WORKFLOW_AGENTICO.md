# Workflow — Versione Agentica

## Panoramica

La versione agentica di ElaboDati espone le funzionalità di analisi finanziaria attraverso due interfacce programmatiche:

1. **Agent CLI** (`agent.py`) — Agente conversazionale basato su Anthropic Claude con pattern tool-use
2. **MCP Server** (`mcp_server.py`) — Server Model Context Protocol per agenti AI esterni

Entrambe le interfacce riutilizzano la stessa logica di business (parsers, analyzers, reports) della versione web.

---

## 1. Agent CLI (`agent.py`)

### Avvio

```bash
python agent.py
# → Loop conversazionale interattivo in terminale
```

### Architettura

```
┌───────────────────────────────────────────────────────────┐
│                    UTENTE (Terminale)                      │
│                                                           │
│  👤 "Analizza i bilanci nella cartella C:\docs\bilanci"   │
└──────────────────────────┬────────────────────────────────┘
                           │
                           ▼
┌───────────────────────────────────────────────────────────┐
│  FinancialAgent                                           │
│                                                           │
│  ┌─────────────────────────────────────────────────────┐  │
│  │  Anthropic Claude (claude-haiku-4-5-20251001)       │  │
│  │  • System Prompt: analista finanziario esperto      │  │
│  │  • 10 tool disponibili                              │  │
│  └──────────────────────┬──────────────────────────────┘  │
│                         │                                  │
│  ┌──────────────────────▼──────────────────────────────┐  │
│  │  Tool Dispatcher (TOOL_FUNCTIONS)                    │  │
│  │  Mappa nome_tool → funzione Python                   │  │
│  └──────────────────────┬──────────────────────────────┘  │
│                         │                                  │
│  ┌──────────────────────▼──────────────────────────────┐  │
│  │  Logica di Business                                  │  │
│  │  parsers/ → analyzers/ → reports/                    │  │
│  └─────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────┘
```

### Loop Conversazionale

Il cuore dell'agente è un **loop di tool-use** gestito dalla classe `FinancialAgent`:

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│ Messaggio    │────►│ Claude API   │────►│ Risposta         │
│ utente       │     │ messages.    │     │ (text + tools)   │
│              │     │ create()     │     │                  │
└─────────────┘     └──────────────┘     └────────┬────────┘
                                                   │
                                    ┌──────────────┴───────────┐
                                    │                          │
                              Ha tool_use?               Solo testo?
                                    │                          │
                                    ▼                          ▼
                          ┌─────────────────┐        ┌────────────────┐
                          │ Esegui tool(s)  │        │ Mostra risposta│
                          │ call_tool()     │        │ all'utente     │
                          └────────┬────────┘        └────────────────┘
                                   │
                                   ▼
                          ┌─────────────────┐
                          │ Invia risultati │
                          │ a Claude come   │──── (ri-entra nel loop)
                          │ tool_result     │
                          └─────────────────┘
```

**Passaggi dettagliati:**

1. L'utente scrive un messaggio nel terminale
2. Il messaggio viene aggiunto a `self.messages` e inviato a Claude
3. Claude risponde con blocchi `text` e/o `tool_use`
4. Se ci sono `tool_use`:
   - Per ogni tool call, si esegue `call_tool(name, input)` → risultato JSON
   - I risultati vengono inviati come `tool_result` a Claude
   - Il loop ricomincia (Claude può richiedere altri tool)
5. Quando Claude risponde solo con testo, il loop termina e il testo viene mostrato all'utente

### Tool Disponibili

| # | Tool | Input | Descrizione |
|---|------|-------|-------------|
| 1 | `lista_analisi_disponibili` | — | Elenca analisi e documenti supportati |
| 2 | `classifica_documento` | `file_path` | Classifica un singolo file |
| 3 | `classifica_cartella` | `folder_path` | Classifica tutti i file di una cartella |
| 4 | `estrai_dati_bilancio` | `file_path`, `anno?` | Estrae SP + CE da un PDF |
| 5 | `estrai_dati_dichiarazione` | `file_path` | Estrae dati da dichiarazioni redditi |
| 6 | `estrai_dati_contributivi` | `file_path` | Estrae dati da estratto contributivo |
| 7 | `calcola_indici_bilancio` | `dati_bilancio_json` | Calcola tutti gli indici finanziari |
| 8 | `analisi_bilancio_completa` | `folder_path` | Pipeline end-to-end: trova bilanci → estrai → calcola → report |
| 9 | `analisi_previdenziale` | `dati_contributivi_json`, `eta_attuale?`, `eta_pensione?`, `dichiarazioni_json?` | Gap previdenziale e proiezione |
| 10 | `genera_report` | `analisi_json`, `tipo_analisi` | Genera report Excel |

### Comandi Speciali

| Comando | Azione |
|---------|--------|
| `/quit` | Termina la sessione |
| `/reset` | Azzera la cronologia conversazione |
| `/tools` | Mostra l'elenco dei tool disponibili |

### Esempio di Workflow: Analisi Bilancio

```
👤 Tu: Analizza i bilanci nella cartella C:\clienti\rossi

🤖 Agente:
  → Eseguo analisi_bilancio_completa...
    (internamente: cerca PDF → BilancioParser → AnalizzatoreBilancio → Excel)

  Ho analizzato 3 bilanci (2021, 2022, 2023). Ecco i risultati:

  📊 Ricavi: €1.2M → €1.5M → €1.8M (+50% nel triennio)
  📈 ROE: 8.2% → 10.1% → 12.3% (positivo)
  ⚠️ Debt/Equity: 2.1 → 2.3 → 2.8 (critico, in peggioramento)

  Il report Excel è stato salvato in output/report_bilancio.xlsx
```

### Esempio di Workflow: Analisi Previdenziale

```
👤 Tu: Estrai i dati contributivi da C:\clienti\rossi\estratto_inps.pdf

🤖 Agente:
  → Eseguo estrai_dati_contributivi...
  Dati estratti: 25 anni di contribuzione, montante €180.000

👤 Tu: Fai l'analisi previdenziale per una persona di 55 anni

🤖 Agente:
  → Eseguo analisi_previdenziale...
  Risultati:
  - Pensione mensile stimata: €1.050
  - Tasso di sostituzione: 58%
  - Gap mensile: -€750
```

---

## 2. MCP Server (`mcp_server.py`)

### Avvio

```bash
python mcp_server.py
# → Server MCP su canale stdio
```

### Cos'è MCP

Il **Model Context Protocol** è uno standard aperto che consente a qualsiasi client AI compatibile (Claude Desktop, altri agenti, IDE con supporto MCP) di scoprire e invocare i tool esposti dal server.

### Architettura

```
┌─────────────────────────────────────┐
│  Client MCP                         │
│  (Claude Desktop, IDE, altro agente)│
└──────────────────┬──────────────────┘
                   │ stdio (JSON-RPC)
                   ▼
┌─────────────────────────────────────┐
│  mcp_server.py (FastMCP)            │
│                                     │
│  @mcp.tool() lista_analisi...       │
│  @mcp.tool() classifica_documento.. │
│  @mcp.tool() estrai_dati_bilancio.. │
│  @mcp.tool() calcola_indici...      │
│  @mcp.tool() analisi_previdenziale..│
│  @mcp.tool() genera_report...       │
│  @mcp.tool() confronto_multi_anno.. │
└──────────────────┬──────────────────┘
                   │
                   ▼
┌─────────────────────────────────────┐
│  Logica di Business condivisa       │
│  parsers/ → analyzers/ → reports/   │
└─────────────────────────────────────┘
```

### Tool Esposti via MCP

| Tool MCP | Funzione interna | Descrizione |
|----------|------------------|-------------|
| `lista_analisi_disponibili` | Diretto | Elenca analisi supportate |
| `classifica_documento_tool` | `classifica_documento()` | Classifica singolo file |
| `classifica_cartella_tool` | `classifica_cartella()` | Classifica tutti i file di una cartella |
| `estrai_dati_bilancio` | `BilancioParser.parse()` | Estrae SP + CE da PDF |
| `estrai_dati_dichiarazione` | `DichiarazioniParser.parse()` | Estrae da dichiarazioni redditi |
| `estrai_dati_contributivi` | `ContributivoParser.parse()` | Estrae da estratti contributivi |
| `calcola_indici_bilancio` | `AnalizzatoreBilancio.analizza()` | Calcola tutti gli indici finanziari |
| `analisi_previdenziale_tool` | `AnalizzatorePrevidenziale.analizza()` | Analisi previdenziale completa |
| `confronto_multi_anno` | Ricalcolo + filtro | Trend di un singolo indice nel tempo |
| `genera_report` | `export.py` | Genera report Excel |

### Protocollo di Comunicazione

Il server MCP comunica via **stdio** (standard input/output) con messaggi JSON-RPC:

```
Client → Server:  {"method": "tools/list"}
Server → Client:  {"result": [{"name": "estrai_dati_bilancio", ...}, ...]}

Client → Server:  {"method": "tools/call", "params": {"name": "estrai_dati_bilancio", "arguments": {"file_path": "/path/to/bilancio.pdf"}}}
Server → Client:  {"result": {"anno": 2023, "ricavi": 1500000, ...}}
```

### Configurazione per Claude Desktop

Per utilizzare il server MCP con Claude Desktop, aggiungere al file di configurazione `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "analisi-finanziaria": {
      "command": "python",
      "args": ["C:\\path\\to\\elabodati\\mcp_server.py"]
    }
  }
}
```

---

## Confronto: Agent CLI vs MCP Server

| Aspetto | Agent CLI (`agent.py`) | MCP Server (`mcp_server.py`) |
|---------|------------------------|------------------------------|
| **Utente target** | Utente finale (terminale) | Agente AI / Client MCP |
| **Modello AI** | Claude Haiku 4.5 (integrato) | Nessuno (fornito dal client) |
| **Comunicazione** | Input/output terminale | stdio JSON-RPC |
| **Autonomia** | Claude decide quali tool invocare | Il client decide quali tool invocare |
| **Costo API** | Richiede API key Anthropic | Nessun costo diretto |
| **Orchestrazione** | Loop tool-use interno | Delegata al client MCP |
| **Interattività** | Conversazione multi-turno | Chiamate singole a tool |

---

## Flusso Dati Condiviso

Entrambe le interfacce agentiche condividono lo stesso flusso di elaborazione:

```
                         Input (file_path / folder_path)
                                    │
                                    ▼
               ┌────────────────────────────────────────┐
               │           classifier.py                 │
               │  (classificazione tipo documento)       │
               └───────────────────┬────────────────────┘
                                   │
                    ┌──────────────┼──────────────┐
                    ▼              ▼              ▼
             BilancioParser  DichiarazioniP.  ContributivoP.
                    │              │              │
                    ▼              ▼              ▼
              DatiBilancio   DatiDichiaraz.  DatiContributivi
                    │              │              │
                    ▼              │              ▼
           AnalizzatoreBilancio    │   AnalizzatorePrevidenziale
                    │              │              │
                    ▼              │              ▼
             AnalisiCompleta       │   AnalisiPrevidenziale
                    │              │              │
                    └──────────────┼──────────────┘
                                   │
                                   ▼
                          ┌────────────────┐
                          │   reports/     │
                          │  • export.py   │
                          │  → Excel report│
                          │  → output/     │
                          └────────────────┘
```

---

## Pipeline End-to-End (tool `analisi_bilancio_completa`)

Il tool più potente dell'agente esegue l'intero workflow in una singola chiamata:

```
1. Scansione cartella
   └─► Trova file PDF/Excel con "bilancio" o "situazione contabile" nel nome

2. Prioritizzazione
   └─► Bilanci depositati (priorità 1) > Situazioni contabili (priorità 2)
   └─► Se più file per lo stesso anno: tiene quello con più dati

3. Estrazione dati
   └─► BilancioParser.parse() per ogni file selezionato
   └─► Risultato: lista di DatiBilancio ordinata per anno

4. Analisi
   └─► AnalizzatoreBilancio.analizza(dati_list) → AnalisiCompleta
   └─► Calcolo di tutti gli indici per ogni esercizio

5. Generazione report
   └─► analisi_bilancio_to_excel() → BytesIO
   └─► save_excel() → output/report_bilancio.xlsx

6. Riepilogo
   └─► JSON con: anni, files usati, dati principali, indici ultimo anno, path report
```

---

## Serializzazione dei Dati

Nella versione agentica, tutti i dati transitano come **JSON**:

- I **parser** producono dataclass Python, che vengono convertite manualmente in dict/JSON nelle funzioni tool
- I **tool di calcolo** (`calcola_indici_bilancio`, `analisi_previdenziale_tool`) accettano JSON in input e ricostruiscono le dataclass internamente
- I **risultati** vengono restituiti come JSON stringificato per consentire a Claude (o al client MCP) di leggerli e commentarli

Questo è un punto di differenza rispetto alla versione web, dove i dati transitano come **dataclass native** in `session_state`.
