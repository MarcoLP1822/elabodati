# 📋 Piano di Implementazione - Refactoring Codebase

## 🛠️ Linee Guida di Sviluppo

Ogni implementazione deve rispettare i seguenti principi:

| Principio | Descrizione |
|-----------|-------------|
| **DRY Compliant** | Riutilizzare al massimo il codice esistente. Nessuna duplicazione. |
| **Best Practices** | Seguire le best practice di web development e software engineering |
| **Critici e Accurati** | Ogni modifica va valutata criticamente. No soluzioni "quick & dirty" |
| **Production Ready** | L'app deve essere pronta per la produzione, non un prototipo |
| **Backward Compatible** | Zero breaking changes. Le feature esistenti devono continuare a funzionare |
| **Clean Architecture** | Separazione delle responsabilità, codice leggibile e manutenibile |
| **State of the Art** | Usare pattern e tecnologie moderne e consolidate |

**Prima di implementare qualsiasi feature, chiedersi:**
1. Esiste già codice che fa qualcosa di simile? → Riutilizzalo o estendilo
2. Questa modifica rompe qualcosa di esistente? → Se sì, ripensaci
3. Il codice è testabile e manutenibile? → Se no, refactora
4. Un altro sviluppatore capirebbe questo codice? → Se no, documenta o semplifica

---

## 📊 Stato Attuale dell'Analisi

| Area | Stato | Priorità |
|------|-------|----------|
| DRY Compliance | 🔴 4/10 | CRITICA |
| Best Practices | 🟡 6/10 | ALTA |
| Clean Architecture | 🟢 8/10 | MEDIA |
| Production Ready | 🔴 5/10 | ALTA |
| Backward Compatible | 🟢 9/10 | - |
| State of the Art | 🟡 6/10 | MEDIA |

---

## 🚀 Step di Implementazione

### FASE 1: Eliminazione Duplicazioni (DRY) 
**Priorità: CRITICA** | **Stima: 4-6 ore**

#### Step 1.1: Creazione Layer Services
- [ ] Creare cartella `services/`
- [ ] Creare `services/__init__.py`
- [ ] Creare `services/bilancio_service.py` con funzioni:
  - `estrai_dati_bilancio(file_path, anno=None) -> DatiBilancio`
  - `calcola_indici(dati_bilancio) -> list[IndiciResult]`
  - `analizza_bilanci(dati_list) -> AnalisiCompleta`
  - `genera_report_bilancio(analisi) -> BytesIO`
- [ ] Creare `services/previdenziale_service.py` con funzioni:
  - `estrai_dati_contributivi(file_path) -> DatiContributivi`
  - `analizza_previdenziale(dati_contrib, dichiarazioni, eta_attuale, eta_pensione) -> AnalisiPrevidenziale`
  - `genera_report_previdenziale(analisi) -> BytesIO`
- [ ] Creare `services/classificazione_service.py` con funzioni:
  - `classifica_documento(file_path) -> dict`
  - `classifica_cartella(folder_path) -> list[dict]`

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno (i services sono addizionali)

#### Step 1.2: Refactor agent.py
- [ ] Rimuovere le implementazioni tool_* duplicate
- [ ] Importare le funzioni da `services/`
- [ ] Mantenere solo:
  - Definizione `TOOLS`
  - `TOOL_FUNCTIONS` dispatcher
  - Classe `FinancialAgent`
  - Funzione `main()`
- [ ] Target: da 731 righe a ~300 righe

**Dipendenze:** Step 1.1  
**Breaking changes:** Nessuno

#### Step 1.3: Refactor mcp_server.py
- [ ] Rimuovere le implementazioni duplicate
- [ ] Importare le funzioni da `services/`
- [ ] Mantenere solo decoratori `@mcp.tool()` che chiamano i services
- [ ] Target: da 407 righe a ~150 righe

**Dipendenze:** Step 1.1  
**Breaking changes:** Nessuno

#### Step 1.4: Fix attributo duplicato in models.py
- [ ] Rimuovere `costi_produzione` (duplicato di `costo_produzione`)
- [ ] Verificare che nessun codice usi `costi_produzione`
- [ ] Aggiornare eventuali riferimenti

**Dipendenze:** Nessuna  
**Breaking changes:** Possibile se qualcuno usa `costi_produzione`

#### Step 1.5: Aggiungere metodi serializzazione ai modelli
- [ ] Aggiungere `DatiBilancio.to_dict() -> dict`
- [ ] Aggiungere `DatiContributivi.to_dict() -> dict`
- [ ] Aggiungere `AnalisiCompleta.to_dict() -> dict`
- [ ] Aggiungere `AnalisiPrevidenziale.to_dict() -> dict`
- [ ] Sostituire le conversioni manuali nei services

**Dipendenze:** Step 1.1-1.3  
**Breaking changes:** Nessuno

---

### FASE 2: Logging e Error Handling
**Priorità: ALTA** | **Stima: 2-3 ore**

#### Step 2.1: Setup logging strutturato
- [ ] Creare `core/logging_config.py` con:
  - Configurazione logging base
  - Formattazione consistente (timestamp, level, module)
  - Handler per file e console
  - Livelli configurabili via env
- [ ] Aggiornare `config.py` con parametri logging

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

#### Step 2.2: Aggiungere logging ai parsers
- [ ] Importare logger in `parsers/base.py`
- [ ] Loggare apertura file, errori parsing
- [ ] Sostituire `except: pass` con `except Exception as e: logger.warning(...)`
- [ ] Aggiungere logging in `parsers/classifier.py`
- [ ] Aggiungere logging in `parsers/bilancio_parser.py`
- [ ] Aggiungere logging in `parsers/dichiarazioni_parser.py`
- [ ] Aggiungere logging in `parsers/contributivo_parser.py`

**Dipendenze:** Step 2.1  
**Breaking changes:** Nessuno

#### Step 2.3: Aggiungere logging agli analyzers
- [ ] Importare logger in `analyzers/bilancio.py`
- [ ] Importare logger in `analyzers/previdenziale.py`
- [ ] Loggare inizio/fine analisi, warning su dati mancanti

**Dipendenze:** Step 2.1  
**Breaking changes:** Nessuno

#### Step 2.4: Aggiungere logging a agent e mcp_server
- [ ] Sostituire tutti i `print()` con `logger.info()`
- [ ] Loggare tool calls, errori, tempo esecuzione
- [ ] Aggiungere correlation ID per tracciare conversazioni

**Dipendenze:** Step 2.1  
**Breaking changes:** Nessuno

#### Step 2.5: Migliorare error handling
- [ ] Creare `core/exceptions.py` con eccezioni custom:
  - `ParsingError`
  - `AnalysisError`
  - `ValidationError`
  - `FileNotFoundError` (wrapped)
- [ ] Sostituire `RuntimeError` generici con eccezioni specifiche
- [ ] Aggiungere try/except con logging appropriato

**Dipendenze:** Step 2.1  
**Breaking changes:** Nessuno (le eccezioni sono sottoclassi di Exception)

---

### FASE 3: Configurazione e Validazione
**Priorità: ALTA** | **Stima: 2-3 ore**

#### Step 3.1: Centralizzare soglie indici
- [ ] Spostare soglie da `analyzers/bilancio.py` a `config.py`
- [ ] Creare struttura configurabile:
  ```python
  SOGLIE_INDICI = {
      "ROE": {"positivo": 0.15, "neutro": 0.05, "negativo": 0, "critico": float("-inf")},
      ...
  }
  ```
- [ ] Aggiornare `_giudizio_indice()` per usare la config

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

#### Step 3.2: Aggiungere validazione input
- [ ] Creare `core/validators.py` con:
  - `validate_file_path(path) -> Path` (verifica esistenza, estensione)
  - `validate_folder_path(path) -> Path`
  - `validate_anno(anno) -> int`
  - `validate_eta(eta, min_val, max_val) -> int`
- [ ] Usare i validatori all'ingresso dei services
- [ ] Restituire errori chiari e consistenti

**Dipendenze:** Step 2.5 (per usare eccezioni custom)  
**Breaking changes:** Nessuno

#### Step 3.3: Configurazione ambiente
- [ ] Creare `.env.example` con tutte le variabili
- [ ] Aggiungere a `config.py`:
  - `ENVIRONMENT` (dev/staging/prod)
  - `LOG_LEVEL`
  - `MAX_FILE_SIZE`
  - `MAX_FILES_PER_SESSION`
- [ ] Validare variabili ambiente all'avvio

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

---

### FASE 4: Testing
**Priorità: ALTA** | **Stima: 4-6 ore**

#### Step 4.1: Setup test framework
- [ ] Aggiungere `pytest` e `pytest-cov` a `requirements.txt`
- [ ] Creare cartella `tests/`
- [ ] Creare `tests/conftest.py` con fixture comuni:
  - `sample_bilancio_pdf`
  - `sample_dati_bilancio`
  - `temp_upload_dir`
- [ ] Creare `pytest.ini` con configurazione

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

#### Step 4.2: Test per core/
- [ ] Creare `tests/test_models.py`:
  - Test costruzione DatiBilancio
  - Test metodi to_dict()
  - Test valori default
- [ ] Creare `tests/test_utils.py`:
  - Test parse_importo() con vari formati
  - Test safe_divide()
  - Test format_euro() / format_percentuale()

**Dipendenze:** Step 4.1, Step 1.5  
**Breaking changes:** Nessuno

#### Step 4.3: Test per parsers/
- [ ] Creare `tests/test_parsers.py`:
  - Test BilancioParser con PDF mock
  - Test classificatore con filename
  - Test error handling file non esistente

**Dipendenze:** Step 4.1  
**Breaking changes:** Nessuno

#### Step 4.4: Test per analyzers/
- [ ] Creare `tests/test_analyzers.py`:
  - Test calcolo singoli indici
  - Test analisi multi-anno
  - Test edge cases (divisione per zero, dati mancanti)

**Dipendenze:** Step 4.1  
**Breaking changes:** Nessuno

#### Step 4.5: Test per services/
- [ ] Creare `tests/test_services.py`:
  - Test integrazione parser → analyzer → report
  - Test flusso completo bilancio
  - Test flusso completo previdenziale

**Dipendenze:** Step 4.1, Step 1.1  
**Breaking changes:** Nessuno

#### Step 4.6: CI con GitHub Actions
- [ ] Creare `.github/workflows/test.yml`:
  - Esegui test su push/PR
  - Report coverage
  - Fail se coverage < 70%

**Dipendenze:** Step 4.2-4.5  
**Breaking changes:** Nessuno

---

### FASE 5: Refactoring Struttura File
**Priorità: MEDIA** | **Stima: 2-3 ore**

#### Step 5.1: Split agent.py
- [ ] Creare cartella `agent/`
- [ ] Creare `agent/__init__.py`
- [ ] Creare `agent/tools.py` con definizione TOOLS
- [ ] Creare `agent/handlers.py` con TOOL_FUNCTIONS
- [ ] Creare `agent/chat.py` con FinancialAgent
- [ ] Aggiornare `agent.py` come entry point che importa da agent/

**Dipendenze:** Step 1.2  
**Breaking changes:** Nessuno (agent.py rimane entry point)

#### Step 5.2: Organizzare imports
- [ ] Spostare tutti gli import relativi in cima ai file
- [ ] Rimuovere import dentro funzioni (pages/2_analisi_bilancio.py)
- [ ] Usare `from __future__ import annotations` dove serve

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

#### Step 5.3: Docstring e commenti
- [ ] Aggiungere docstring modulo a tutti i file
- [ ] Verificare docstring funzioni pubbliche
- [ ] Rimuovere commenti obsoleti o ridondanti

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

---

### FASE 6: Miglioramenti Production
**Priorità: MEDIA** | **Stima: 3-4 ore**

#### Step 6.1: Gestione sessioni multi-utente
- [ ] Sostituire cache file JSON con cache in-memory thread-safe
- [ ] Usare `st.session_state` in modo più strutturato
- [ ] Aggiungere pulizia automatica file temporanei vecchi

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

#### Step 6.2: Rate limiting e sicurezza
- [ ] Aggiungere limite dimensione file upload
- [ ] Aggiungere limite numero file per sessione
- [ ] Sanitizzare nomi file in input
- [ ] Validare estensioni file

**Dipendenze:** Step 3.2  
**Breaking changes:** Nessuno

#### Step 6.3: Health check e monitoring
- [ ] Creare endpoint `/health` per Streamlit
- [ ] Aggiungere metriche base (tempo parsing, numero analisi)
- [ ] Loggare statistiche sessione

**Dipendenze:** Step 2.1  
**Breaking changes:** Nessuno

---

### FASE 7: Documentazione
**Priorità: BASSA** | **Stima: 2-3 ore**

#### Step 7.1: README.md
- [ ] Aggiornare README con istruzioni installazione
- [ ] Aggiungere sezione architettura
- [ ] Documentare variabili ambiente
- [ ] Aggiungere esempi uso agent e MCP

**Dipendenze:** Tutte le fasi precedenti  
**Breaking changes:** Nessuno

#### Step 7.2: Documentazione API
- [ ] Documentare tutti i services
- [ ] Creare diagramma architettura (Mermaid)
- [ ] Documentare formato dati input/output

**Dipendenze:** Step 1.1  
**Breaking changes:** Nessuno

#### Step 7.3: CHANGELOG
- [ ] Creare `CHANGELOG.md`
- [ ] Documentare tutte le modifiche per versione
- [ ] Seguire formato Keep a Changelog

**Dipendenze:** Nessuna  
**Breaking changes:** Nessuno

---

## 📅 Timeline Consigliata

```
Settimana 1:
├── Lunedì-Martedì: FASE 1 (DRY) - Step 1.1-1.3
├── Mercoledì: FASE 1 (DRY) - Step 1.4-1.5
├── Giovedì: FASE 2 (Logging) - Step 2.1-2.3
└── Venerdì: FASE 2 (Logging) - Step 2.4-2.5

Settimana 2:
├── Lunedì: FASE 3 (Config/Validazione)
├── Martedì-Mercoledì: FASE 4 (Testing) - Step 4.1-4.4
├── Giovedì: FASE 4 (Testing) - Step 4.5-4.6
└── Venerdì: FASE 5 (Refactoring struttura)

Settimana 3:
├── Lunedì-Martedì: FASE 6 (Production)
└── Mercoledì-Giovedì: FASE 7 (Documentazione)
```

---

## ✅ Checklist Pre-Rilascio

Prima di considerare il refactoring completato:

- [ ] Tutti i test passano
- [ ] Coverage > 70%
- [ ] Nessun warning linting (ruff/flake8)
- [ ] Nessuna duplicazione codice (SonarQube/pylint)
- [ ] Logging funzionante in tutti i moduli
- [ ] Documentazione aggiornata
- [ ] Migration path documentato per utenti esistenti
- [ ] Performance non degradata (benchmark prima/dopo)

---

## 🔄 Rollback Plan

In caso di problemi durante il rilascio:

1. **Step 1-3**: Revert dei services, agent.py e mcp_server.py tornano alla versione originale
2. **Step 4-7**: Non richiedono rollback (addizioni non breaking)

Ogni step è progettato per essere reversibile indipendentemente.

---

*Documento generato il 05/02/2026*  
*Ultima revisione: v1.0*
