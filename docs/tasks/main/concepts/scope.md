# Scope: Agente Pianificazione Fiscale Autonomo

**Data**: 2026-02-20
**Stato**: Approvato
**Complessità**: L (Large)

---

## Il Problema

Oggi l'estrazione dati dai documenti fiscali e la compilazione del template di pianificazione fiscale sono processi manuali e frammentati. I parsers, il classificatore, il template filler e l'agente esistono come componenti separati ma **non lavorano insieme in modo autonomo**. Un professionista deve:

1. Caricare i documenti manualmente
2. Classificarli (con errori — RPF/RSC non vengono riconosciuti)
3. Lanciare estrazioni singole per tipo
4. Copiare i dati nel template Excel a mano
5. Costruire scenari di ottimizzazione fiscale da zero

**Impatto**: ore di lavoro manuale per ogni cliente, errori di trascrizione, nessuna proposta automatica di ottimizzazione.

---

## Utenti Target

**Primario**: Commercialista / consulente fiscale che gestisce clienti con strutture societarie complesse (holding + operative).

**Secondario**: Il cliente stesso (Gianluca Ciardiello) che riceve l'Excel compilato come deliverable.

**Bisogni**:
- Processo completamente autonomo: carica documenti → ottieni Excel compilato con scenari
- Affidabilità: dati estratti devono quadrare (attivo=passivo, coerenza CE)
- Scenari actionable: non solo dati grezzi, ma proposte concrete di ottimizzazione

---

## Criteri di Successo

1. **Autonomia totale**: un singolo comando produce l'Excel compilato senza intervento umano
2. **Copertura dati**: tutti i 19 fogli del template Beta compilati con dati reali
3. **Classificazione corretta**: RPF, RSC, IRAP, bilanci, contributivo tutti riconosciuti (0 misclassificazioni sui file presenti)
4. **Validazione**: check automatici di coerenza con report degli errori trovati
5. **Scenari di ottimizzazione**: almeno 3-5 scenari proposti con leve fiscali diverse
6. **Multi-azienda**: output per singola azienda + consolidato di gruppo
7. **Tre interfacce funzionanti**: CLI (agent.py), Streamlit (app.py), MCP server
8. **Documentazione sviluppatore**: documento tecnico completo per onboarding

---

## Esperienza Utente

### Flusso principale (CLI)
```
Utente: "Analizza i documenti e compila la pianificazione fiscale"
Agente: Classifico 29 documenti... ✓
        Estraggo dati bilancio (4 aziende × 4 anni)... ✓
        Estraggo dichiarazioni RPF/RSC/IRAP... ✓
        Estraggo dati contributivi... ✓
        Valido coerenza dati... ✓ (2 warning: TFM non trovato per CG Rappresentanze)
        Compilo template pianificazione fiscale... ✓
        Genero scenari ottimizzazione... ✓

Output:
  - output/pianificazione_ciardiello_holding.xlsx
  - output/pianificazione_cg_rappresentanze.xlsx
  - output/pianificazione_ciardiello_building.xlsx
  - output/pianificazione_afg_farma.xlsx
  - output/pianificazione_consolidato_gruppo.xlsx
```

### Principi UX
- **Zero domande**: l'agente non chiede mai conferme, procede con le migliori assunzioni
- **Trasparenza**: logga ogni step con risultati e warning
- **Fail-forward**: se un documento non è parsabile, logga il warning e continua con gli altri

---

## Scope Boundaries

### ✅ IN (v1)

| Area | Dettaglio |
|------|-----------|
| **Fix classificatore** | Regex `[\s_]*` per RPF/RSC, pulizia cache, copertura IRAP migliorata |
| **Riscrittura template_filler.py** | Nuovo path al template Beta, mapping a tutti i 19 fogli (PF1, PF2, PF3 + 15 Calcolo IRPEF + 1 scenario extra), nomi fogli corretti |
| **Foglio PF1 — Analisi di Bilancio** | SP + CE multi-anno (ultimi 4 anni), indici finanziari con giudizi |
| **Foglio PF2 — Indici CNDCEC** | Indici secondo standard CNDCEC, riferimenti a PF1 |
| **Foglio PF3 — Pianificazione Fiscale** | Input dati fiscali + scenari di ottimizzazione automatici |
| **15 Fogli Calcolo IRPEF** | Compilazione di tutti i fogli scenario con parametri diversi |
| **Scenari di ottimizzazione** | Leve: compensi amministratore, TFM, mix costi deducibili, dividendi vs reinvestimento, distribuzione utili |
| **Multi-azienda** | 1 Excel per ciascuna delle 4 società + 1 consolidato gruppo (5 file totali) |
| **Dati persona fisica** | RPF usato sia per simulatore IRPEF personale che come input scenari ottimizzazione |
| **Anni di riferimento** | Sempre gli ultimi 4 anni disponibili dai documenti |
| **Orchestrazione autonoma** | Nuovo tool `pianificazione_fiscale_completa` che esegue l'intero flusso |
| **Validazione output** | Quadratura SP (attivo=passivo), coerenza CE, sanity check importi, report warning |
| **Tre interfacce** | agent.py CLI, Streamlit page, MCP server tool |
| **Documentazione sviluppatore** | Doc tecnico completo: architettura, flusso dati, mapping celle, come estendere |

### ❌ OUT

| Area | Motivo |
|------|--------|
| Parsing visure camerali | Tipo documento non supportato, non necessario per pianificazione fiscale |
| Parsing atti costitutivi | Idem |
| Parsing centrale rischi | Idem |
| Parsing cedolini | Idem |
| Nuova dashboard Streamlit | Progetto separato futuro |
| Integrazione Telegram/bot | Progetto separato futuro |
| Analisi previdenziale pensionistica | Non presente nel template Beta |

### ⚠️ MAYBE / FUTURE

| Area | Note |
|------|------|
| Parsing nuovi tipi di documento | Quando necessario per futuri clienti |
| Export PDF del report | Potrebbe servire come deliverable alternativo |
| Storico analisi | Confronto tra pianificazioni di anni diversi |
| Multi-cliente | Supporto a più clienti nella stessa istanza |

---

## Vincoli

| Vincolo | Dettaglio |
|---------|-----------|
| **Template** | `templates/Pianificazione Fiscale_Foglio di Lavoro_Versione Beta.xlsx` — non modificare la struttura, solo compilare celle di input |
| **Formule** | Il template ha 2.569+ formule — l'agente scrive SOLO dati di input, le formule calcolano il resto |
| **Security** | Path validation via `core/security.py`, PII masking nei log, GDPR cleanup |
| **Modello AI** | Claude (attualmente Haiku 4.5 per costo) — potrebbe servire upgrade a Sonnet per ragionamento scenari |
| **Tech stack** | Python, openpyxl, pdfplumber, anthropic SDK, FastMCP |

---

## Integrazione

### Componenti che tocchiamo
- `parsers/classifier.py` — fix regex RPF/RSC/IRAP
- `reports/template_filler.py` — riscrittura completa per template Beta
- `agent.py` — nuovo tool orchestratore + logica scenari
- `mcp_server.py` — nuovo tool MCP corrispondente
- `pages/1_upload.py` o nuova page — integrazione Streamlit
- `core/models.py` — eventuali nuovi dataclass per scenari
- `config.py` — path template Beta

### Componenti che NON tocchiamo
- `parsers/bilancio_parser.py` — funziona, i pattern sono completi
- `parsers/dichiarazioni_parser.py` — funziona (una volta che il classificatore li riconosce)
- `parsers/contributivo_parser.py` — funziona
- `analyzers/` — non necessari per questo scope (indici calcolati dal template)
- `core/security.py` — invariato
- `core/utils.py` — invariato

### Dipendenze
- Il template Beta deve essere presente in `templates/`
- I documenti devono essere nella cartella `uploads/`
- Chiave API Anthropic in `.env`

---

## Decisioni Prese

| # | Decisione | Rationale |
|---|-----------|-----------|
| 1 | Template Beta come base (non il vecchio) | Più completo, 19 fogli, include scenari IRPEF |
| 2 | Output: 1 Excel per azienda + 1 consolidato | Massima flessibilità per il consulente |
| 3 | Scenari di ottimizzazione automatici | Leve: compensi admin, TFM, costi deducibili, dividendi. L'agente propone, il consulente decide |
| 4 | RPF usato per IRPEF personale + scenari | Visione integrata persona fisica + società per ottimizzazione globale |
| 5 | Sempre ultimi 4 anni | Coerente con le 4 colonne del template, dati più rilevanti |
| 6 | Processo completamente autonomo | Zero interazione richiesta, fail-forward con warning |
| 7 | Documentazione sviluppatore come deliverable | Richiesta esplicita dell'utente |

---

## Rischi

| Rischio | Probabilità | Impatto | Mitigazione |
|---------|-------------|---------|-------------|
| **Mapping celle errato** nel template Beta | Alta | Alto | Test cell-by-cell con dati noti, validazione output |
| **Dati non estratti** da PDF mal formattati | Media | Medio | Logging dettagliato, fallback a valori 0 con warning |
| **Scenari ottimizzazione non realistici** | Media | Alto | Vincoli fiscali italiani hardcoded, range di valori sensati |
| **Performance** con 29 PDF + 5 Excel output | Bassa | Basso | Parsing parallelo dove possibile |
| **Sheet names diversi** tra template e codice | Alta | Alto | Mappatura verificata prima dell'implementazione |

---

## Next Steps

1. **`/spectre:plan`** — Creare piano di implementazione dettagliato
2. **`/spectre:create_tasks`** — Trasformare in task eseguibili
3. **`/spectre:execute`** — Implementazione wave-based

**Complessità stimata**: **L (Large)** — riscrittura template_filler, nuovo orchestratore, logica scenari, 3 interfacce, documentazione.
