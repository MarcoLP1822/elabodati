# Implementation Plan: Agente Pianificazione Fiscale Autonomo

**Depth**: Comprehensive
**Approach**: A — Orchestratore Modulare
**Date**: 2026-02-20

---

## 1. Overview

Build an autonomous agent pipeline that: classifies uploaded documents → extracts financial data → validates consistency → generates optimization scenarios → fills the Beta Excel template (19 sheets) → outputs 1 Excel per company + 1 consolidated. Exposed via CLI agent, Streamlit, and MCP server.

## 2. Current State

### Working Components
- **Parsers**: `bilancio_parser.py` extracts 43 SP+CE fields, `dichiarazioni_parser.py` extracts RPF/RSC/IRAP fields, `contributivo_parser.py` extracts INPS contributions — all functional
- **Classifier**: `classifier.py:74-82` uses filename regex → content analysis fallback. **Bug**: RPF/RSC regex uses `\s*` instead of `[\s_]*`, causing misclassification of underscore-delimited filenames
- **Template Filler**: `template_filler.py:16` references non-existent `pianificazione_fiscale_template.xlsx`. Sheet names (`"Analisi di Bilancio"`, `"Pianificazione Fiscale "`) don't match Beta (`"PF1_Analisi di Bilancio"`, `"PF3_Pianificazione Fiscale"`)
- **Agent**: `agent.py:541-642` has `analisi_bilancio_completa` — 5-step orchestration pattern (discover → parse → analyze → export → summarize)
- **MCP Server**: `mcp_server.py` mirrors agent tools with `@mcp.tool()` decorators
- **Models**: `core/models.py` has `DatiBilancio` (43 fields), `DatiDichiarazione` (11 fields), `DatiContributivi` (8 fields), `DatiINPS`, `DatiIRPEF`

### What's Missing
1. No end-to-end orchestration across ALL document types
2. No scenario optimization engine
3. Template filler doesn't work with Beta template
4. No output validation
5. No multi-company awareness (current pipeline assumes single entity)
6. No developer documentation

## 3. Desired End State

A single tool call `pianificazione_fiscale_completa(folder_path="uploads")` produces:
```
output/
  pianificazione_ciardiello_holding_srl.xlsx
  pianificazione_cg_rappresentanze_sas.xlsx
  pianificazione_ciardiello_building_sas.xlsx
  pianificazione_afg_farma_srl.xlsx
  pianificazione_consolidato_gruppo.xlsx
```

Each Excel has all 19 sheets populated with extracted data + 2-3 optimization scenarios with delta adjustments (compenso admin, TFM, dividendi mix).

## 4. Out of Scope

- New parsers for visure, atti costitutivi, centrale rischi, cedolini
- New Streamlit dashboard (only add a button to existing page)
- Telegram/bot integration
- Analisi previdenziale pensionistica
- Modifying the Beta template structure (only fill input cells)

## 5. Technical Approach

### 5.1 Classifier Fix (Small, Surgical)

**File**: `parsers/classifier.py:10-21`

Change regex patterns from `\s*` to `[\s_]*` for:
- `rpf`: `r"rpf[\s_]*\d{4}"` (was `r"rpf\s*\d{4}"`)
- `rsc`: `r"rsc[\s_]*\d{4}"` (was `r"rsc\s*\d{4}"`)
- `irap`: `r"irap[\s_]*\d{4}"` (was `r"irap\s*\d{4}"`)

Also clear stale cache entries in `uploads/_classificazione_cache.json`.

### 5.2 Multi-Company Document Router (New Logic)

**Problem**: Documents belong to 4 different companies + 1 person. Need to group them.

**Approach**: After classification, group documents by entity using filename patterns:
```python
ENTITY_PATTERNS = {
    "Ciardiello Holding Srl": [r"ciardiello[\s_]*holding", r"holding"],
    "CG Rappresentanze SAS": [r"cg[\s_]*rappresentanze", r"c\.?g\.?\s*rapp"],
    "Ciardiello Building SAS": [r"ciardiello[\s_]*building", r"building"],
    "AFG Farma Srl": [r"afg[\s_]*farma", r"afg"],
    "Gianluca Ciardiello (PF)": [r"ciardiello[\s_]*gianluca", r"rpf"],
}
```

For bilanci without company name in filename, use `DatiBilancio.denominazione` (extracted from PDF content by `bilancio_parser.py`).

**Location**: New function in `parsers/classifier.py` — `classifica_per_entita(classificazione: list[dict]) -> dict[str, list[dict]]`

### 5.3 Scenario Engine (New Module)

**File**: `analyzers/scenario_fiscale.py` (new)

**Design**: Pure functions, no side effects. Takes extracted data → returns scenario dicts.

```python
@dataclass
class ScenarioFiscale:
    nome: str                    # "Scenario Base", "Ottimizzazione Compenso", etc.
    descrizione: str
    compenso_amministratore: float
    dividendi: float
    tfm_annuale: float
    costi_deducibili_extra: float
    irpef_stimata: float
    ires_stimata: float
    irap_stimata: float
    inps_stimata: float
    carico_fiscale_totale: float
    risparmio_vs_base: float

def genera_scenari(
    dati_bilancio: list[DatiBilancio],
    dati_dichiarazioni: list[DatiDichiarazione],
    tipo_entita: str,  # "SRL", "SAS"
) -> list[ScenarioFiscale]:
```

**Scenarios generated**:

1. **Scenario Base**: dati reali estratti, nessuna ottimizzazione
2. **Ottimizzazione Compenso**: compenso admin al livello ottimale (break-even IRPEF vs dividendi ~28K-50K)
3. **Compenso + TFM**: compenso ottimale + accantonamento TFM (10-20% del compenso, tassazione separata)
4. **Mix Dividendi**: compenso minimo + massimo dividendi via holding (1.2% effective)

**Fiscal constants**: Imported from `config.py` (new section with all hardcoded rates from research).

### 5.4 Template Filler Rewrite

**File**: `reports/template_filler.py` (complete rewrite)

**Strategy**: Write ONLY to input cells. Let the 4,243 formulas do the rest.

#### Sheet PF1_Analisi di Bilancio — Input Cell Map

| Row Range | Content | Source |
|-----------|---------|--------|
| C2 | Start year (e.g., 2021) | `min(dati_bilancio[*].anno)` |
| C3:F9 | SP Attivo (4 years × 7 rows) | `DatiBilancio` fields |
| C11:F17 | SP Passivo (4 years × 7 rows) | `DatiBilancio` fields |
| C22:F55 | Conto Economico (4 years × 34 rows) | `DatiBilancio` fields |

Column mapping: C=year1, D=year2, E=year3, F=year4 (sorted ascending).

Row-to-field mapping (reuse existing `MAPPING_STATO_PATRIMONIALE` and `MAPPING_CONTO_ECONOMICO` from old template_filler, verified against Beta):

```python
# SP Attivo: rows 3-9
SP_ATTIVO_ROWS = {
    3: "immobilizzazioni",
    4: "rimanenze",
    5: "crediti_verso_soci",
    6: "crediti_entro",
    7: "crediti_oltre",
    8: "liquidita",
    9: "ratei_risconti_attivo",
}

# SP Passivo: rows 11-17
SP_PASSIVO_ROWS = {
    11: "patrimonio_netto",
    12: "tfr",
    13: "tfm",
    14: "fondi_rischi",
    15: "debiti_lungo",
    16: "debiti_breve",
    17: "ratei_risconti_passivo",
}

# CE: rows 22-66
CE_ROWS = {
    22: "ricavi",
    27: "altri_ricavi",
    31: "materie_prime",
    32: "servizi",
    33: "godimento_beni_terzi",
    34: "salari_stipendi",
    35: "oneri_sociali",
    44: "ammortamenti_immateriali",
    45: "ammortamenti_materiali",
    46: "svalutazione_crediti",
    48: "variazione_rimanenze",
    49: "accantonamenti",
    50: "oneri_diversi",
    55: "_oneri_fin_netti",  # computed: proventi_finanziari - oneri_finanziari
    66: "imposte",
}
```

#### Sheet PF2_Indici CNDCEC — Input Cell Map

| Cell | Content | Source |
|------|---------|--------|
| B22 | Sector selection letter (A-S) | Auto-detected from entity type |

Sector auto-detection logic:
- Farmacia → G (Commercio)
- SAS Rappresentanze → G (Commercio)
- SRL Holding → K (Attività finanziarie)
- SAS Building → F (Costruzioni)

#### Sheet PF3_Pianificazione Fiscale — Input Cell Map

This is the largest sheet. Input cells are in columns L and N.

**Columns L/N** contain the "planning year" adjustments. The engine:
1. Copies last-year actuals from PF1 into column L (baseline)
2. Generates scenario deltas in column N (adjustments)

Key input areas in PF3:
- Rows 22-57: CE adjustments for planning year
- Rows 60-80: Compenso amministratore parameters
- Rows 85-100: TFM parameters
- Rows 105-130: Dividendi distribution
- Rows 131+: IRPEF scenario inputs (feeds into Calcolo Irpef sheets)

#### Calcolo Irpef Sheets (×15) — Input Cell Map

Each sheet pulls its reddito imponibile from a specific PF3 row via formula. The tax brackets in B5:D11 and J5:L11 are pre-filled with current IRPEF rates.

**Agent action**: Verify brackets match current rates (2025 structural). If not, update:
- B5:D5 → 0, 15000, 23%
- B6:D6 → 15001, 28000, 23%
- B7:D7 → 28001, 50000, 35%
- B8:D8 → 50001, 75000, 43%
- B9:D9 → 75001, 100000, 43%
- B10:D10 → 100001+, 43%

### 5.5 Output Validation (New Module)

**File**: `core/validation.py` (new)

```python
def valida_dati_bilancio(dati: DatiBilancio) -> list[str]:
    """Returns list of warnings/errors."""
    warnings = []
    # Quadratura SP
    if dati.totale_attivo > 0 and dati.totale_passivo > 0:
        diff = abs(dati.totale_attivo - dati.totale_passivo)
        if diff > 1.0:  # tolerance for rounding
            warnings.append(f"Anno {dati.anno}: Attivo ({dati.totale_attivo}) ≠ Passivo ({dati.totale_passivo}), diff={diff}")
    # CE coerenza
    if dati.ricavi > 0 and dati.utile_perdita == 0 and dati.imposte == 0:
        warnings.append(f"Anno {dati.anno}: Ricavi presenti ma utile e imposte a zero")
    # Sanity check importi
    if dati.ricavi < 0:
        warnings.append(f"Anno {dati.anno}: Ricavi negativi ({dati.ricavi})")
    return warnings

def valida_output_excel(wb: Workbook) -> list[str]:
    """Validate filled template for consistency."""
```

### 5.6 Orchestrator Tool

**File**: `agent.py` (new function) + `mcp_server.py` (new decorator)

**Flow**:
```
pianificazione_fiscale_completa(folder_path)
│
├─ 1. CLASSIFY: classifica_cartella(folder_path) → list[ClassificazioneDoc]
├─ 2. GROUP: classifica_per_entita(classificazione) → dict[entity, files]
├─ 3. PARSE (per entity):
│   ├─ bilancio_parser.parse(file) → DatiBilancio (×N years)
│   ├─ dichiarazioni_parser.parse(file) → DatiDichiarazione (RPF/RSC/IRAP)
│   └─ contributivo_parser.parse(file) → DatiContributivi
├─ 4. VALIDATE: valida_dati_bilancio(dati) → warnings[]
├─ 5. SCENARIOS: genera_scenari(dati_bilancio, dati_dichiarazioni, tipo_entita)
│   ├─ Scenario Base (dati reali)
│   ├─ Scenario Compenso Ottimale
│   ├─ Scenario Compenso + TFM
│   └─ Scenario Mix Dividendi
├─ 6. FILL: compila_template_beta(dati, scenari) → BytesIO (per entity)
├─ 7. CONSOLIDATE: compila_template_consolidato(all_entities_data) → BytesIO
├─ 8. SAVE: save to output/ directory
└─ 9. SUMMARIZE: return JSON with file paths, warnings, scenario highlights
```

### 5.7 Config Updates

**File**: `config.py`

Add:
```python
# Template Pianificazione Fiscale
TEMPLATE_BETA_PATH = BASE_DIR / "templates" / "Pianificazione Fiscale_Foglio di Lavoro_Versione Beta.xlsx"

# Fiscal Constants 2025
FISCAL_CONSTANTS = {
    "irpef_brackets": [(28_000, 0.23), (50_000, 0.35), (float('inf'), 0.43)],
    "ires_rate": 0.24,
    "irap_rate_base": 0.039,
    "inps_gs_rate": 0.3372,
    "inps_gs_massimale": 120_607,
    "dividendi_flat_tax": 0.26,
    "dividendi_holding_rate": 0.012,
    "addizionale_regionale": 0.0173,
    "addizionale_comunale": 0.008,
}
```

### 5.8 New Data Models

**File**: `core/models.py`

```python
@dataclass
class ScenarioFiscale:
    nome: str
    descrizione: str
    compenso_amministratore: float = 0.0
    dividendi: float = 0.0
    tfm_annuale: float = 0.0
    costi_deducibili_extra: float = 0.0
    irpef_stimata: float = 0.0
    ires_stimata: float = 0.0
    irap_stimata: float = 0.0
    inps_stimata: float = 0.0
    carico_fiscale_totale: float = 0.0
    risparmio_vs_base: float = 0.0

@dataclass
class DatiEntita:
    nome: str
    tipo: str  # "SRL", "SAS", "PF"
    settore_cndcec: str = ""  # "A"-"S"
    dati_bilancio: list[DatiBilancio] = field(default_factory=list)
    dati_dichiarazioni: list[DatiDichiarazione] = field(default_factory=list)
    dati_contributivi: Optional[DatiContributivi] = None
    scenari: list[ScenarioFiscale] = field(default_factory=list)

@dataclass
class PianificazioneFiscaleResult:
    entita: list[DatiEntita] = field(default_factory=list)
    file_output: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
```

---

## 6. Implementation Phases

### Phase 1: Foundation (Fix + Models + Config)
1. Fix classifier regex (`parsers/classifier.py`)
2. Clear classification cache
3. Add new dataclasses to `core/models.py`
4. Add fiscal constants + template path to `config.py`
5. Create `core/validation.py` with validation functions

**Test gate**: Classify all 29 files correctly (0 misclassifications)

### Phase 2: Multi-Company Router
6. Add `classifica_per_entita()` to `parsers/classifier.py`
7. Add entity detection from `DatiBilancio.denominazione` fallback

**Test gate**: All 29 files correctly grouped into 5 entities

### Phase 3: Scenario Engine
8. Create `analyzers/scenario_fiscale.py`
9. Implement `genera_scenari()` with 4 scenario types
10. Implement IRPEF/IRES/IRAP/INPS calculation functions
11. Implement optimization logic (compenso break-even, TFM accrual, dividendi mix)

**Test gate**: Scenarios generate correct tax calculations for known inputs

### Phase 4: Template Filler Rewrite
12. Rewrite `reports/template_filler.py` for Beta template
13. Implement PF1 filling (SP + CE × 4 years)
14. Implement PF2 filling (sector auto-detect)
15. Implement PF3 filling (baseline + scenario deltas)
16. Implement Calcolo IRPEF sheets filling (verify/update brackets)
17. Implement consolidato logic (sum across entities)

**Test gate**: Filled Excel opens correctly, formulas calculate, no #REF! errors

### Phase 5: Orchestrator + Interfaces
18. Implement `tool_pianificazione_fiscale_completa()` in `agent.py`
19. Add tool to `TOOLS` list and `TOOL_FUNCTIONS` dict
20. Add `@mcp.tool() pianificazione_fiscale_completa()` in `mcp_server.py`
21. Add Streamlit button/section in `pages/1_upload.py`

**Test gate**: End-to-end run produces 5 Excel files from uploads/

### Phase 6: Documentation
22. Create `docs/DEVELOPER_GUIDE.md` with full architecture, data flow, cell mappings, how to extend

**Test gate**: A new developer can understand the system from the doc alone

---

## 7. Testing Strategy

### Unit Tests
- `test_classifier.py`: all 29 filenames correctly classified (especially RPF/RSC)
- `test_scenario_fiscale.py`: IRPEF calculation accuracy, break-even logic, scenario generation
- `test_validation.py`: quadratura checks, sanity checks

### Integration Tests
- `test_template_filler.py`: fill Beta template with known data, verify cell values
- `test_orchestrator.py`: end-to-end pipeline with test documents

### Manual Verification
- Open each generated Excel, verify formulas recalculate correctly
- Compare scenario numbers with manual calculation
- Verify no #REF!, #DIV/0!, #VALUE! errors

---

## 8. Critical Files for Implementation

| File | Role |
|------|------|
| `reports/template_filler.py` | **Largest change** — complete rewrite for Beta template, all 19 sheets |
| `analyzers/scenario_fiscale.py` | **New** — optimization engine with Italian tax rules |
| `agent.py:541-642` | **Pattern to follow** — `analisi_bilancio_completa` orchestration |
| `parsers/classifier.py:10-21` | **Fix** — regex patterns for RPF/RSC/IRAP |
| `core/models.py:18-161` | **Extend** — new dataclasses for scenarios and entities |
| `config.py` | **Extend** — fiscal constants and template path |
| `templates/Pianificazione Fiscale_Foglio di Lavoro_Versione Beta.xlsx` | **Reference** — the template to fill (read-only) |
