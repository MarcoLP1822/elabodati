# Guida per lo Sviluppatore — Agente Pianificazione Fiscale

**Versione**: 1.0
**Ultimo aggiornamento**: 2026-02-20

---

## 1. Panoramica del Sistema

Questo progetto implementa un **agente AI autonomo** per la pianificazione fiscale di gruppi societari italiani. Il sistema:

1. **Classifica** automaticamente documenti caricati (bilanci, dichiarazioni redditi, estratti contributivi)
2. **Estrae** dati strutturati dai PDF tramite regex su testo pdfplumber
3. **Raggruppa** i documenti per entita aziendale (multi-company)
4. **Valida** la coerenza dei dati estratti (quadratura SP, sanity check CE)
5. **Genera scenari** di ottimizzazione fiscale (compenso, TFM, dividendi via holding)
6. **Compila** il template Excel "Pianificazione Fiscale Beta" (19 fogli) con i dati
7. **Produce** 1 file Excel per azienda + 1 consolidato di gruppo

**Utente target**: Commercialista / consulente fiscale che gestisce clienti con strutture societarie complesse (holding + operative).

**Stack tecnologico**: Python, openpyxl, pdfplumber, Anthropic SDK (Claude), FastMCP, Streamlit.

---

## 2. Architettura

### Pipeline di elaborazione

```
  Documenti PDF
       |
       v
  +---------------------+
  | classifier.py       |  classifica_documento() / classifica_cartella()
  | Classificazione per  |  filename regex + content analysis fallback
  | tipo e per entita   |  classifica_per_entita() -> raggruppamento multi-company
  +---------------------+
       |
       v
  +---------------------+
  | bilancio_parser.py   |  DatiBilancio (43 campi SP+CE)
  | dichiarazioni_parser |  DatiDichiarazione (RPF/RSC/IRAP)
  | contributivo_parser  |  DatiContributivi (INPS)
  +---------------------+
       |
       v
  +---------------------+
  | validation.py       |  valida_dati_bilancio() -> list[str] warnings
  | Quadratura SP       |  valida_output_excel() -> list[str] warnings
  | Coerenza CE         |
  +---------------------+
       |
       v
  +---------------------+
  | scenario_fiscale.py |  genera_scenari(bilanci, dichiarazioni, tipo_entita)
  | 4 scenari per SRL   |  -> list[ScenarioFiscale]
  | 2 per SAS, 1 per PF |
  +---------------------+
       |
       v
  +---------------------+
  | template_filler.py  |  compila_template_beta(DatiEntita) -> BytesIO
  | _pf3_filler.py      |  PF1 (SP+CE), PF2 (CNDCEC), PF3 (scenari)
  | _irpef_filler.py    |  15 fogli Calcolo Irpef (scaglioni 2025)
  +---------------------+
       |
       v
  Output Excel (.xlsx)
  1 file per entita + 1 consolidato gruppo
```

### Struttura directory

```
elabodati/
  agent.py                  # CLI agent (orchestrazione tool-based)
  mcp_server.py             # MCP server (FastMCP, stesse funzioni dell'agent)
  app.py                    # Streamlit entrypoint
  config.py                 # Configurazione globale + costanti fiscali
  core/
    models.py               # Dataclass condivisi (DatiBilancio, ScenarioFiscale, ...)
    validation.py           # Validazione dati e output Excel
    security.py             # Path validation, PII masking
    utils.py                # Utility condivise
  parsers/
    base.py                 # BaseParser (ABC con extract_text via pdfplumber)
    classifier.py           # Classificazione documenti + routing per entita
    bilancio_parser.py      # Estrazione SP+CE da bilanci depositati
    dichiarazioni_parser.py # Estrazione RPF/RSC/IRAP
    contributivo_parser.py  # Estrazione estratto contributivo INPS
    excel_parser.py         # Parser generico file Excel
  analyzers/
    scenario_fiscale.py     # Motore scenari di ottimizzazione fiscale
    bilancio.py             # Calcolo indici di bilancio
    previdenziale.py        # Analisi previdenziale (fuori scope pianificazione)
  reports/
    template_filler.py      # Orchestratore compilazione template Beta
    _pf3_filler.py          # Logica specifica foglio PF3
    _irpef_filler.py        # Logica specifica fogli Calcolo Irpef
    export.py               # Export generico (PDF, charts)
    charts.py               # Generazione grafici
  pages/
    1_upload.py             # Streamlit: upload documenti
    2_analisi_bilancio.py   # Streamlit: analisi bilancio
    3_analisi_previdenziale.py
  templates/
    Pianificazione Fiscale_Foglio di Lavoro_Versione Beta.xlsx
  uploads/                  # Documenti caricati (GDPR: retention 24h)
  output/                   # File Excel generati (GDPR: retention 48h)
```

---

## 3. Componenti Principali

### 3.1 `parsers/classifier.py` — Classificazione e routing documenti

**Responsabilita**: Classificare ogni documento per tipo (bilancio, RPF, RSC, IRAP, contributivo, ...) e raggrupparlo per entita aziendale.

**Funzioni principali**:

- `classifica_documento(file_path)` (riga 57): Classifica un singolo file. Step 1: regex su filename (`FILENAME_PATTERNS`, righe 11-22). Step 2: estrai anno. Step 3: se PDF con confidenza < 0.9, analizza contenuto (`CONTENT_PATTERNS`, righe 25-54). Restituisce `dict` con chiavi: `tipo`, `confidenza`, `anno`, `file`.

- `classifica_cartella(folder_path)` (riga 126): Itera tutti i file PDF/Excel nella cartella e classifica ciascuno.

- `classifica_per_entita(classificazione)` (riga 153): Raggruppa i documenti classificati per entita usando `ENTITY_PATTERNS` (righe 144-150). I file non riconosciuti finiscono in `"non_classificati"`.

- `rileva_tipo_entita(nome_entita)` (riga 187): Determina il tipo societario ("SRL", "SAS", "PF") dal nome.

- `rileva_settore_cndcec(nome_entita)` (riga 203): Mappa il nome al settore CNDCEC usando `SETTORE_CNDCEC_MAP` da `config.py`.

**Pattern entita configurati** (riga 144):
```python
ENTITY_PATTERNS = {
    "Ciardiello Holding Srl": [r"ciardiello[\s_]*holding", r"holding"],
    "CG Rappresentanze SAS":  [r"cg[\s_]*rappresentanze", ...],
    "Ciardiello Building SAS": [r"ciardiello[\s_]*building", ...],
    "AFG Farma Srl":          [r"afg[\s_]*farma", r"afg"],
    "Gianluca Ciardiello (PF)": [r"ciardiello[\s_]*gianluca", r"rpf[\s_]*\d{4}"],
}
```

### 3.2 `parsers/bilancio_parser.py` — Estrazione bilanci

**Responsabilita**: Estrarre 43 campi SP+CE dai PDF di bilanci depositati e situazioni contabili.

**Output**: `DatiBilancio` (dataclass in `core/models.py`, riga 18). Contiene:
- SP Attivo: immobilizzazioni, rimanenze, crediti_verso_soci, crediti_entro, crediti_oltre, liquidita, ratei_risconti_attivo, totale_attivo
- SP Passivo: patrimonio_netto, capitale_sociale, debiti_breve, debiti_lungo, tfr, tfm, fondi_rischi, ratei_risconti_passivo, totale_passivo
- CE: ricavi, altri_ricavi, valore_produzione, materie_prime, servizi, godimento_beni_terzi, salari_stipendi, oneri_sociali, ammortamenti_immateriali/materiali, svalutazione_crediti, variazione_rimanenze, accantonamenti, oneri_diversi, proventi_finanziari, oneri_finanziari, risultato_ante_imposte, imposte, utile_perdita

**Tecnica**: pdfplumber per estrazione testo, regex per matching voci di bilancio.

### 3.3 `parsers/dichiarazioni_parser.py` — Estrazione dichiarazioni redditi

**Responsabilita**: Estrarre dati da dichiarazioni RPF (Redditi Persone Fisiche), RSC (Redditi Societa di Capitali), IRAP.

**Output**: `DatiDichiarazione` (dataclass in `core/models.py`, riga 129). Campi: tipo, anno_dichiarazione, anno_reddito, reddito_complessivo, reddito_imponibile, imposta_netta, reddito_impresa, reddito_lavoro_autonomo, reddito_partecipazione, volume_affari, punteggio_isa.

### 3.4 `parsers/contributivo_parser.py` — Estrazione contributivo

**Responsabilita**: Estrarre dati dall'estratto contributivo INPS.

**Output**: `DatiContributivi` (dataclass in `core/models.py`, riga 100). Campi: nome, codice_fiscale, cassa, contributi_annuali (dict anno->importo), settimane_annuali, montante_maturato, anni_contribuzione.

### 3.5 `analyzers/scenario_fiscale.py` — Motore di ottimizzazione fiscale

**Responsabilita**: Generare scenari di ottimizzazione fiscale. Modulo di **funzioni pure** (nessun side effect).

**Funzione entry-point**: `genera_scenari(dati_bilancio, dati_dichiarazioni, tipo_entita)` (riga 418).

Genera scenari diversi a seconda del tipo entita:
- **PF**: solo Scenario Base
- **SAS**: Scenario Base + Compenso Ottimale
- **SRL**: Scenario Base + Compenso Ottimale + Compenso+TFM + Mix Dividendi via Holding

**Funzioni helper di calcolo fiscale**:
- `calcola_irpef(reddito_imponibile)` (riga 36): IRPEF progressiva 2025 + addizionali
- `calcola_ires(imponibile)` (riga 60): IRES 24% flat
- `calcola_irap(valore_produzione)` (riga 67): IRAP 3.9% base
- `calcola_inps_gestione_separata(compenso, ha_altra_copertura)` (riga 74): INPS GS con split 1/3 admin + 2/3 azienda
- `_calcola_carico_totale_srl(compenso, utile_ante_imposte, tfm, dividendi_rate)` (riga 122): Calcolo completo del carico fiscale per uno scenario SRL

**Funzioni generazione scenari**:
- `genera_scenario_base()` (riga 189): Dati reali dall'ultimo anno
- `genera_scenario_compenso_ottimale()` (riga 241): Ricerca brute-force del compenso con carico totale minimo (step 1.000 EUR)
- `genera_scenario_compenso_tfm()` (riga 302): Compenso ottimale + TFM al 15% del compenso
- `genera_scenario_dividendi_mix()` (riga 362): Compenso zero + dividendi via holding (PEX 1.2%)

Tutte le costanti fiscali sono importate da `config.py` (`FISCAL_CONSTANTS`), mai hardcodate nel modulo.

### 3.6 `reports/template_filler.py` — Compilazione template Beta

**Responsabilita**: Orchestrare la compilazione di tutti i fogli del template Excel Beta.

**Funzione entry-point**: `compila_template_beta(dati_entita, output_path=None)` (riga 66). Carica il template, compila PF1, PF2, PF3 e fogli IRPEF, salva in BytesIO (e opzionalmente su disco).

**Funzioni interne**:
- `_compila_pf1(sheet, dati_entita)` (riga 109): Riempie SP Attivo (righe 3-9), SP Passivo (righe 11-17), CE (righe 22-66) per 4 anni, colonne C-F.
- `_compila_pf2(sheet, dati_entita)` (riga 147): Imposta il settore CNDCEC in B22.
- `compila_template_consolidato(entita_list, output_path)` (riga 182): Aggrega bilanci multi-entita e compila un template unico di gruppo.

**Costanti di mapping**: `COLONNE_ANNI` (riga 22), `SP_ATTIVO_ROWS` (riga 25), `SP_PASSIVO_ROWS` (riga 36), `CE_ROWS` (riga 47).

### 3.7 `reports/_pf3_filler.py` — Logica specifica foglio PF3

**Responsabilita**: Compilare il foglio PF3_Pianificazione Fiscale (4.040 celle, 2.569 formule).

**Nota importante**: Il nome del foglio nel template Beta ha uno spazio finale: `"PF3_Pianificazione Fiscale "` (costante `PF3_SHEET_NAME`, riga 19).

**Funzione entry-point**: `compila_pf3(sheet, dati_entita, scenari)` (riga 67).

**Strategia di compilazione**:
- Colonna L: driver di variazione CE (default 0 = nessuna variazione rispetto alla media storica)
- Colonna I: input compenso amministratore (5 blocchi, righe 76/84/92/100/108)
- D124: quota di partecipazione per Scenario 1
- D125-D130: flag tipo contribuzione INPS per Scenario 1
- Scenario 4 (SRL): compenso in I271, I290, I309, I328, I347

**Blocchi compenso** (`_COMPENSO_BLOCKS`, riga 55):
```
Blocco 1: compenso riga 76, IRPEF riga 77, add.reg riga 78, rimborsi riga 83
Blocco 2: compenso riga 84, IRPEF riga 85, add.reg riga 86, rimborsi riga 91
...fino a Blocco 5
```

### 3.8 `reports/_irpef_filler.py` — Logica fogli Calcolo Irpef

**Responsabilita**: Verificare e aggiornare gli scaglioni IRPEF nei 16 fogli Calcolo Irpef.

**Funzione entry-point**: `compila_calcolo_irpef(wb, fiscal_constants)` (riga 53).

**Fogli gestiti** (costante `IRPEF_SHEET_NAMES`, riga 16): 16 fogli con nomi come "Calcolo Irpef Scen 1", "Calcolo Irpef Scen 2_1", ..., "Calcolo Irpef (9)".

**Scaglioni 2025** (`_IRPEF_2025_BRACKETS`, riga 37):
```
Riga 5:  0 - 15.000     al 23%
Riga 6:  15.000 - 28.000 al 23%
Riga 7:  28.000 - 50.000 al 35%
Riga 8:  50.000 - 75.000 al 43%
Riga 9:  75.000 - 100.000 al 43%
Riga 10: 100.000+         al 43%
```

Ogni foglio ha due tabelle di scaglioni: B5:D10 (lavoro dipendente) e J5:L10 (redditi assimilati).

### 3.9 `core/models.py` — Dataclass condivisi

**Responsabilita**: Definire tutte le strutture dati condivise tra i moduli.

**Dataclass principali**:
- `DatiBilancio` (riga 18): 43 campi SP+CE per un singolo anno
- `DatiDichiarazione` (riga 129): Dati da dichiarazione RPF/RSC/IRAP
- `DatiContributivi` (riga 100): Estratto contributivo INPS
- `ScenarioFiscale` (riga 165): Scenario con leve e risultati fiscali stimati
- `DatiEntita` (riga 182): Dati aggregati di una singola entita (bilanci + dichiarazioni + scenari)
- `PianificazioneFiscaleResult` (riga 194): Risultato completo della pipeline
- `DatiINPS` (riga 145): Parametri per calcolo INPS artigiani/commercianti
- `DatiIRPEF` (riga 157): Parametri per simulatore IRPEF

### 3.10 `core/validation.py` — Validazione dati

**Responsabilita**: Validare i dati estratti e l'output Excel compilato.

**Funzioni**:
- `valida_dati_bilancio(dati: DatiBilancio) -> list[str]` (riga 16): Controlla quadratura SP (attivo = passivo, tolleranza 1 EUR), coerenza CE (ricavi con utile/imposte a zero), sanity check importi (ricavi negativi, patrimonio netto estremamente negativo), completezza dati minimi.
- `valida_output_excel(wb: Workbook) -> list[str]` (riga 68): Verifica esistenza fogli principali (PF1, PF2, PF3), presenza dati in PF1 C3:F9, anno in C2.

### 3.11 `config.py` — Configurazione e costanti fiscali

**Responsabilita**: Configurazione globale, path, costanti fiscali italiane 2025.

**Sezioni principali**:
- Directory: `BASE_DIR`, `UPLOAD_DIR`, `OUTPUT_DIR` (righe 7-9)
- Security: `MAX_FILE_SIZE_MB`, `MAX_FILES_PER_SESSION`, `AGENT_MAX_ITERATIONS` (righe 16-21)
- GDPR: `UPLOAD_RETENTION_HOURS` (24h), `OUTPUT_RETENTION_HOURS` (48h) (righe 26-27)
- Tipi documento: `TIPO_DOCUMENTO` (riga 30)
- Template: `TEMPLATE_BETA_PATH` (riga 61)
- Costanti fiscali: `FISCAL_CONSTANTS` (riga 64) — vedi sezione 7
- Settore CNDCEC: `SETTORE_CNDCEC_MAP` (riga 105)

---

## 4. Flusso Dati

### Step-by-step dall'input all'output

```
STEP 1 — CLASSIFICAZIONE
  Input:  cartella con file PDF
  Azione: classifica_cartella(folder_path) -> list[dict]
          classifica_per_entita(classificazione) -> dict[str, list[dict]]
  Output: documenti raggruppati per entita
          es. {"Ciardiello Holding Srl": [{tipo:"bilancio", anno:2023, ...}, ...]}

STEP 2 — ESTRAZIONE (per ogni entita)
  Input:  lista file classificati per una entita
  Azione: bilancio_parser.parse(file) -> DatiBilancio    (per ogni bilancio)
          dichiarazioni_parser.parse(file) -> DatiDichiarazione  (per RPF/RSC/IRAP)
          contributivo_parser.parse(file) -> DatiContributivi    (se presente)
  Output: DatiEntita con:
          - dati_bilancio: list[DatiBilancio]  (fino a 4 anni)
          - dati_dichiarazioni: list[DatiDichiarazione]
          - dati_contributivi: Optional[DatiContributivi]

STEP 3 — VALIDAZIONE
  Input:  DatiBilancio (per ogni anno)
  Azione: valida_dati_bilancio(dati) -> list[str]
  Output: lista di warning in italiano
          es. ["Anno 2023: Attivo (500000) != Passivo (499998), differenza=2.00"]

STEP 4 — GENERAZIONE SCENARI
  Input:  DatiEntita.dati_bilancio + DatiEntita.dati_dichiarazioni + tipo_entita
  Azione: genera_scenari(bilanci, dichiarazioni, tipo) -> list[ScenarioFiscale]
  Output: SRL: 4 scenari (Base, Compenso Ottimale, Compenso+TFM, Mix Dividendi)
          SAS: 2 scenari (Base, Compenso Ottimale)
          PF:  1 scenario (Base)

STEP 5 — COMPILAZIONE TEMPLATE
  Input:  DatiEntita (con scenari popolati)
  Azione: compila_template_beta(dati_entita, output_path) -> BytesIO
  Output: file .xlsx con tutti i 19 fogli compilati

STEP 6 — CONSOLIDATO
  Input:  lista di tutti i DatiEntita
  Azione: compila_template_consolidato(entita_list, output_path) -> BytesIO
  Output: file .xlsx con dati aggregati di gruppo
```

### Tipi coinvolti nel flusso

```
PDF (raw)
  -> pdfplumber.extract_text() -> str (testo grezzo)
    -> regex extraction -> DatiBilancio / DatiDichiarazione / DatiContributivi
      -> valida_dati_bilancio() -> list[str] (warnings)
      -> genera_scenari() -> list[ScenarioFiscale]
        -> DatiEntita (aggregato completo)
          -> compila_template_beta() -> BytesIO -> .xlsx su disco
```

---

## 5. Mapping Celle Template Beta

Il template Beta ha 19 fogli. L'agente scrive SOLO nelle celle di input; le 2.569+ formule calcolano il resto.

### 5.1 PF1_Analisi di Bilancio

**Nome foglio**: `"PF1_Analisi di Bilancio"`

**B1**: Nome dell'entita

**C2**: Anno di partenza (le formule in D2:F2 auto-incrementano)

**Colonne anno**: C = anno 1, D = anno 2, E = anno 3, F = anno 4 (sempre gli ultimi 4 anni disponibili, ordinati crescente).

**SP Attivo (righe 3-9)**:

| Riga | Campo DatiBilancio | Descrizione |
|------|--------------------|-------------|
| 3 | `immobilizzazioni` | Immobilizzazioni (immateriali + materiali + finanziarie) |
| 4 | `rimanenze` | Rimanenze |
| 5 | `crediti_verso_soci` | Crediti verso Soci per Versamenti Ancora Dovuti |
| 6 | `crediti_entro` | Crediti Esigibili entro l'esercizio successivo |
| 7 | `crediti_oltre` | Crediti Esigibili oltre l'esercizio successivo |
| 8 | `liquidita` | Disponibilita liquide |
| 9 | `ratei_risconti_attivo` | Ratei e Risconti Attivo |

**SP Passivo (righe 11-17)**:

| Riga | Campo DatiBilancio | Descrizione |
|------|--------------------|-------------|
| 11 | `patrimonio_netto` | Patrimonio Netto |
| 12 | `tfr` | Trattamento Fine Rapporto |
| 13 | `tfm` | Trattamento Fine Mandato |
| 14 | `fondi_rischi` | Fondi per Rischi e Oneri |
| 15 | `debiti_lungo` | Debiti a lungo termine (oltre 12 mesi) |
| 16 | `debiti_breve` | Debiti a breve termine (entro 12 mesi) |
| 17 | `ratei_risconti_passivo` | Ratei e Risconti Passivo |

**CE (righe 22-66)**:

| Riga | Campo DatiBilancio | Descrizione |
|------|--------------------|-------------|
| 22 | `ricavi` | Ricavi delle vendite e delle prestazioni |
| 27 | `altri_ricavi` | Altri ricavi e proventi |
| 31 | `materie_prime` | Costi per materie prime |
| 32 | `servizi` | Costi per servizi |
| 33 | `godimento_beni_terzi` | Costi per godimento beni di terzi |
| 34 | `salari_stipendi` | Salari e stipendi |
| 35 | `oneri_sociali` | Oneri sociali |
| 44 | `ammortamenti_immateriali` | Ammortamenti immobilizzazioni immateriali |
| 45 | `ammortamenti_materiali` | Ammortamenti immobilizzazioni materiali |
| 46 | `svalutazione_crediti` | Svalutazione crediti |
| 48 | `variazione_rimanenze` | Variazione rimanenze |
| 49 | `accantonamenti` | Accantonamenti per rischi e oneri |
| 50 | `oneri_diversi` | Oneri diversi di gestione |
| 55 | (calcolato) | Oneri finanziari netti = proventi_finanziari - oneri_finanziari |
| 66 | `imposte` | Imposte sul reddito dell'esercizio |

### 5.2 PF2_Indici CNDCEC

**Nome foglio**: `"PF2_Indici CNDCEC"`

| Cella | Contenuto | Logica |
|-------|-----------|--------|
| B22 | Lettera settore CNDCEC (A-S) | Auto-detect da nome entita tramite `SETTORE_CNDCEC_MAP` |

**Mapping settore** (da `config.py` riga 105):
- Farmacia -> G (Commercio)
- Rappresentanze -> G (Commercio)
- Holding -> K (Attivita finanziarie)
- Building -> F (Costruzioni)
- Default -> G

### 5.3 PF3_Pianificazione Fiscale

**Nome foglio**: `"PF3_Pianificazione Fiscale "` (attenzione: spazio finale nel nome)

Foglio piu complesso: 4.040 celle, 2.569 formule.

**Colonna L — Driver variazione CE** (righe 22-57):
I valori in L sono driver di variazione (in basis point). M = L / 10000 usato come percentuale di aggiustamento. L = 0 significa "nessuna variazione dalla media storica".

| Riga | Campo | Note |
|------|-------|------|
| 22 | ricavi | M22 = L22/10000 |
| 27 | altri_ricavi | |
| 31 | materie_prime | |
| 32 | servizi | |
| 33 | godimento_beni_terzi | |
| 34 | salari_stipendi | |
| 35 | oneri_sociali | |
| 44 | ammortamenti_immateriali | |
| 45 | ammortamenti_materiali | |
| 46 | svalutazione_crediti | |
| 48 | variazione_rimanenze | |
| 49 | accantonamenti | |
| 50 | oneri_diversi | |

**Colonna I — Input compenso amministratore** (5 blocchi):

| Blocco | Compenso lordo | IRPEF | Add. regionale | Rimborsi km |
|--------|---------------|-------|----------------|-------------|
| 1 | I76 | I77 | I78 | I83 |
| 2 | I84 | I85 | I86 | I91 |
| 3 | I92 | I93 | I94 | I99 |
| 4 | I100 | I101 | I102 | I107 |
| 5 | I108 | I109 | I110 | I115 |

**Parametri Scenario 1** (righe 120-137):
- D124: Quota partecipazione imprenditore (1 = 100%)
- D125-D130: Flag tipo contribuzione INPS (1 = attivo, 0 = inattivo)
- E125-E130: Quota contribuzione (1 = 100%)

**Flag INPS per Scenario 1** (righe 125-130):
| Riga | Contribuzione | SRL | SAS |
|------|---------------|-----|-----|
| 125 | INPS Commercianti | 0 | 1 |
| 126 | INPS Artigiani | 0 | 0 |
| 127 | INPS Gestione Separata | 1 | 0 |
| 128 | Cassa Enpaf | 0 | 0 |
| 129 | Cassa Avvocati sogg. | 0 | 0 |
| 130 | Cassa Avvocati integr. | 0 | 0 |

**Scenario 4 — SRL con compensi** (righe 267+):
- I271: Compenso Lordo Socio 1
- I290: Compenso Lordo Socio 2
- I309: Compenso Lordo Socio 3
- I328: Compenso Lordo Socio 4
- I347: Compenso Lordo Socio 5

### 5.4 Calcolo Irpef (16 fogli)

**Nomi fogli**: "Calcolo Irpef Scen 1", "Calcolo Irpef Scen 2_1" ... "Calcolo Irpef Scen 2_5", "Calcolo Irpef Scen 4_1" ... "Calcolo Irpef Scen 4_5", "Calcolo Irpef (5)" ... "Calcolo Irpef (9)".

Ogni foglio ha:
- **F3**: Reddito imponibile (formula che punta a una riga specifica di PF3 — NON toccare)
- **B5:D10**: Scaglioni IRPEF lavoro dipendente (da, a, aliquota)
- **J5:L10**: Scaglioni IRPEF redditi assimilati (da, a, aliquota)

I valori degli scaglioni sono verificati/aggiornati automaticamente al 2025 strutturale.

---

## 6. Scenari di Ottimizzazione

Il motore scenari (`analyzers/scenario_fiscale.py`) genera proposte concrete per minimizzare il carico fiscale complessivo.

### 6.1 Scenario Base

**Funzione**: `genera_scenario_base()` (riga 189)

Fotografa la situazione fiscale reale dall'ultimo anno disponibile:
- Compenso reale estratto da RPF (reddito_lavoro_autonomo o reddito_impresa)
- IRPEF reale da RPF (imposta_netta)
- IRES reale da RSC (imposta_netta)
- IRAP reale da dichiarazione IRAP o stimata da valore_produzione
- INPS stimata da calcolo su compenso

Serve come **baseline** per calcolare i risparmi degli altri scenari.

### 6.2 Compenso Ottimale

**Funzione**: `genera_scenario_compenso_ottimale()` (riga 241)

**Logica**: Ricerca brute-force del livello di compenso amministratore che minimizza il carico fiscale totale (IRPEF + INPS admin + IRES + IRAP + tassa dividendi). Step di 1.000 EUR, da 0 a utile ante imposte.

**Il trade-off**:
- Compenso basso: poco IRPEF+INPS personale, ma alto IRES+IRAP + 26% dividendi
- Compenso alto: alto IRPEF+INPS, ma il compenso e deducibile per la societa

Il break-even tipico e tra 28.000 e 50.000 EUR (zona di efficienza definita in `FISCAL_CONSTANTS`).

### 6.3 Compenso + TFM

**Funzione**: `genera_scenario_compenso_tfm()` (riga 302)

**Logica**: Partendo dal compenso ottimale, aggiunge un accantonamento TFM (Trattamento Fine Mandato) pari al 15% del compenso.

**Vantaggi**:
- Il TFM e deducibile per la societa (riduce base IRES)
- Il TFM e tassato a tassazione separata per l'amministratore (aliquota media, circa meta della marginale)
- Differimento fiscale: la tassazione avviene al momento dell'erogazione

**Requisiti**: Data certa dell'atto che delibera il TFM (verbale assemblea con data certa ante).

### 6.4 Mix Dividendi via Holding

**Funzione**: `genera_scenario_dividendi_mix()` (riga 362)

**Logica**: Compenso azzerato, tutto l'utile distribuito come dividendi.

**Con holding (PEX)**: Aliquota effettiva 1.2% sui dividendi infragruppo:
- La holding gode dell'esenzione PEX al 95% sui dividendi ricevuti
- Solo il 5% del dividendo concorre a formare reddito
- 5% * 24% IRES = 1.2% effettivo

**Senza holding**: Dividendi tassati al 26% flat (imposta sostitutiva persona fisica).

**Quando conviene**: Quando l'utile e elevato e la holding puo reinvestire senza distribuire ulteriormente alla persona fisica.

---

## 7. Costanti Fiscali

Tutte le costanti fiscali sono centralizzate in `config.py` nel dizionario `FISCAL_CONSTANTS` (riga 64).

### 7.1 IRPEF 2025 (3 scaglioni strutturali)

```python
"irpef_brackets": [(28_000, 0.23), (50_000, 0.35), (float("inf"), 0.43)]
"addizionale_regionale": 0.0173    # 1.73%
"addizionale_comunale": 0.008      # 0.8%
```

### 7.2 IRES e IRAP

```python
"ires_rate": 0.24                  # 24%
"irap_rate_base": 0.039            # 3.9%
"irap_rates_by_region": {          # Aliquote regionali specifiche
    "Trento": 0.0268, "Sardegna": 0.0293, "Lombardia": 0.039,
    "Veneto": 0.0408, "Marche": 0.0473, "Lazio": 0.0482, "Campania": 0.0497,
}
```

### 7.3 INPS Gestione Separata (Amministratori SRL)

```python
"inps_gs_rate_no_copertura": 0.3372    # 33.72% senza altra copertura
"inps_gs_rate_con_copertura": 0.24     # 24% con altra copertura
"inps_gs_massimale": 120_607           # Massimale contribuzione
"inps_gs_split_admin": 1/3             # 1/3 a carico admin
"inps_gs_split_company": 2/3           # 2/3 a carico azienda
```

### 7.4 INPS Artigiani/Commercianti

```python
"inps_artigiani_rate": 0.24
"inps_commercianti_rate": 0.2448
"inps_minimale": 18_555
"inps_contributo_fisso_artigiani": 4_460.64
"inps_contributo_fisso_commercianti": 4_549.70
"inps_soglia_addizionale": 55_448
"inps_massimale": 120_607
```

### 7.5 Dividendi

```python
"dividendi_flat_tax_pf": 0.26             # 26% imposta sostitutiva PF
"dividendi_holding_exemption": 0.95        # 95% esente PEX
"dividendi_holding_effective_rate": 0.012  # 1.2% aliquota effettiva holding
```

### 7.6 TFM e soglie di break-even

```python
"tfm_tassazione_separata_limit": 1_000_000
"compenso_efficient_zone": 28_000          # Sotto questa soglia, compenso e sempre efficiente
"compenso_breakeven_zone": 50_000          # Sopra questa soglia, dividendi sono piu efficienti
"combined_corporate_tax": 0.279            # IRES + IRAP approssimato
"combined_dividendi_tax": 0.466            # Tassa societa + 26% individuo
```

### 7.7 Come aggiornare le costanti per un nuovo anno fiscale

1. Aprire `config.py`
2. Aggiornare i valori nel dizionario `FISCAL_CONSTANTS`
3. Se cambiano gli scaglioni IRPEF: aggiornare anche `_IRPEF_2025_BRACKETS` in `reports/_irpef_filler.py` (riga 37)
4. Se cambia il massimale INPS: aggiornare `inps_gs_massimale` e `inps_massimale`
5. Le costanti in `analyzers/scenario_fiscale.py` sono alias importati da config (righe 13-26), quindi si aggiornano automaticamente

**Attenzione**: Non ci sono costanti hardcodate nei moduli di calcolo. Tutto passa per `FISCAL_CONSTANTS`.

---

## 8. Come Estendere

### 8.1 Aggiungere un nuovo parser di documenti

1. Creare `parsers/nuovo_parser.py` seguendo il pattern di `bilancio_parser.py`
2. Il parser deve ereditare da `parsers.base.BaseParser` e implementare `parse(file_path)` e `can_parse(file_path)`
3. Usare `self.extract_text(file_path)` per ottenere il testo via pdfplumber
4. Creare un dataclass di output in `core/models.py`
5. Aggiungere il tipo documento in `config.py` -> `TIPO_DOCUMENTO`
6. Aggiungere i pattern di riconoscimento in `parsers/classifier.py`:
   - `FILENAME_PATTERNS` (riga 11) per il nome file
   - `CONTENT_PATTERNS` (riga 25) per il contenuto PDF

### 8.2 Aggiungere un nuovo scenario di ottimizzazione

1. Aprire `analyzers/scenario_fiscale.py`
2. Creare una nuova funzione `genera_scenario_xxx()` che restituisce `ScenarioFiscale`
3. Seguire il pattern delle funzioni esistenti: ricevere `utile_ante_imposte` e `scenario_base`, restituire un `ScenarioFiscale` con `risparmio_vs_base` calcolato
4. Aggiungere la chiamata in `genera_scenari()` (riga 418), nella sezione del tipo entita appropriato
5. Se servono nuove costanti fiscali, aggiungerle a `FISCAL_CONSTANTS` in `config.py`

Esempio:
```python
def genera_scenario_welfare(utile_ante_imposte, scenario_base):
    """Fringe benefit + welfare aziendale (deducibile azienda, esente admin fino a 1.000 EUR)."""
    # ... calcoli ...
    return ScenarioFiscale(
        nome="Welfare Aziendale",
        descrizione="...",
        # ... campi ...
        risparmio_vs_base=round(risparmio, 2),
    )
```

### 8.3 Aggiornare le costanti fiscali per un nuovo anno

Vedi sezione 7.7 sopra. In sintesi:
1. `config.py` -> `FISCAL_CONSTANTS`: aggiornare aliquote, massimali, soglie
2. `reports/_irpef_filler.py` -> `_IRPEF_2025_BRACKETS` (riga 37): aggiornare gli scaglioni se cambiati
3. Rinominare eventuali costanti/commenti che riferiscono "2025" al nuovo anno

### 8.4 Aggiungere un nuovo tipo di entita

1. In `parsers/classifier.py`:
   - Aggiungere l'entita a `ENTITY_PATTERNS` (riga 144) con i pattern regex per il nome file
   - Aggiornare `rileva_tipo_entita()` (riga 187) se serve un nuovo tipo societario
   - Aggiornare `rileva_settore_cndcec()` (riga 203) per il settore CNDCEC
2. In `config.py`:
   - Aggiungere il mapping settore in `SETTORE_CNDCEC_MAP` (riga 105)
3. In `analyzers/scenario_fiscale.py`:
   - Se il tipo ha regole fiscali specifiche, aggiungere un ramo in `genera_scenari()` (riga 418)

### 8.5 Aggiungere un nuovo foglio filler al template

1. Creare `reports/_nuovo_filler.py` seguendo il pattern di `_pf3_filler.py`
2. Definire una costante per il nome esatto del foglio (attenzione a spazi finali)
3. Implementare la funzione `compila_xxx(sheet, dati_entita, ...)` che scrive solo nelle celle di input
4. Importare e chiamare la funzione in `reports/template_filler.py` -> `compila_template_beta()` (riga 66)
5. Aggiungere il nome del foglio a `EXPECTED_SHEETS` in `core/validation.py` (riga 9)

**Regola fondamentale**: Scrivere SOLO nelle celle di input. Le formule del template calcolano tutto il resto. Non sovrascrivere mai una cella che contiene una formula.

---

## 9. Interfacce

### 9.1 CLI Agent (`agent.py`)

**Pattern**: Tool-based agent con Anthropic SDK (Claude).

**Registrazione tool**:
- Lista `TOOLS`: definizioni JSON (nome, descrizione, schema input)
- Dizionario `TOOL_FUNCTIONS`: mapping nome -> funzione lambda
- `FinancialAgent.call_tool(name, input)`: dispatch con gestione errori

**Tool principale**: `pianificazione_fiscale_completa(folder_path)` — esegue l'intero flusso dalla classificazione all'output Excel.

**Pattern orchestrazione** (da `analisi_bilancio_completa`, righe 541-642):
1. DISCOVER: classifica documenti
2. PARSE: estrai dati per entita
3. ANALYZE: genera scenari
4. EXPORT: compila template
5. SUMMARIZE: restituisci JSON con path file e warning

### 9.2 Streamlit (`pages/1_upload.py`)

**Pattern**:
- `@st.fragment` per stato isolato
- `st.button("Label", type="primary")` per trigger azioni
- `st.session_state` per risultati
- `st.progress()` per barra avanzamento

**Punto di integrazione**: Pagina upload con bottone per lanciare la pianificazione fiscale completa.

### 9.3 MCP Server (`mcp_server.py`)

**Pattern**: FastMCP con `@mcp.tool()` decorator.
- Schema input auto-generato dai type hints Python
- Return type: `str` (JSON serializzato)
- Stessa logica implementativa dei tool agent.py

---

## 10. Troubleshooting

### 10.1 Errori #REF! nel template Excel

**Causa**: Una cella di formula e stata sovrascritta con un valore letterale, rompendo i riferimenti a catena.

**Soluzione**:
1. Verificare che il codice scriva SOLO nelle celle di input (non in celle con formule)
2. Confrontare le righe/colonne nel codice con il template originale
3. Riaprire il template originale e verificare quali celle contengono formule vs input
4. Controllare che i nomi dei fogli nel codice corrispondano esattamente (inclusi spazi finali, es. `"PF3_Pianificazione Fiscale "`)

### 10.2 Parser non riconosce un documento (mismatch classificazione)

**Causa**: Il filename non matcha nessun pattern in `FILENAME_PATTERNS` e il contenuto PDF non matcha `CONTENT_PATTERNS`.

**Soluzione**:
1. Verificare che il filename segua le convenzioni attese (es. `rpf_2023`, `bilancio_depositato_2022`)
2. Aggiungere un nuovo pattern a `FILENAME_PATTERNS` in `parsers/classifier.py` (riga 11)
3. Aggiungere un nuovo pattern a `CONTENT_PATTERNS` (riga 25) per il fallback contenuto
4. Testare con `classifica_documento(file_path)` e verificare tipo e confidenza

### 10.3 Cache di classificazione obsoleta

**Causa**: Il file `uploads/_classificazione_cache.json` contiene risultati vecchi che non riflettono le modifiche ai pattern.

**Soluzione**:
1. Eliminare il file `uploads/_classificazione_cache.json`
2. Rieseguire la classificazione

### 10.4 File template mancante

**Causa**: Il template Beta non e nella posizione attesa.

**Errore**: `FileNotFoundError: Template non trovato: ...`

**Soluzione**:
1. Verificare che il file esista in `templates/Pianificazione Fiscale_Foglio di Lavoro_Versione Beta.xlsx`
2. Il path e configurato in `config.py` riga 61: `TEMPLATE_BETA_PATH`
3. Il file NON deve essere modificato strutturalmente — solo copiato nella posizione corretta

### 10.5 Valori zero o mancanti nell'output Excel

**Causa**: Il parser non e riuscito a estrarre i dati dal PDF (testo non leggibile, formato inatteso).

**Soluzione**:
1. Controllare i warning di validazione (`valida_dati_bilancio()`)
2. Verificare che il PDF sia leggibile: `pdfplumber.open(path).pages[0].extract_text()`
3. Se il formato e nuovo, potrebbe servire aggiornare i pattern regex nel parser corrispondente

### 10.6 Scenari con risparmio zero o negativo

**Causa**: L'utile ante imposte e zero o negativo (azienda in perdita), oppure i dati delle dichiarazioni non sono stati estratti.

**Soluzione**:
1. Verificare che `risultato_ante_imposte` in `DatiBilancio` sia popolato
2. Verificare che `DatiDichiarazione` contenga i dati reali (imposta_netta, reddito_imponibile)
3. In caso di azienda in perdita, gli scenari di ottimizzazione non sono applicabili (comportamento corretto)
