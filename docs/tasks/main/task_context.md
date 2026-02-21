# Task Context: Agente Pianificazione Fiscale Autonomo

**Feature**: Agente AI che estrae dati dai documenti caricati, compila il template Excel di pianificazione fiscale (19 fogli), propone scenari di ottimizzazione, e produce output per singola azienda + consolidato.

**Scope doc**: `docs/tasks/main/concepts/scope.md`

---

## Architecture Patterns

### Tool Registration (agent.py)
- Tools defined as dicts in `TOOLS` list (name, description, input_schema)
- Routing via `TOOL_FUNCTIONS` dict mapping name → lambda
- `FinancialAgent.call_tool(name, input)` dispatches and handles errors
- Pattern per nuovo tool: add to TOOLS + TOOL_FUNCTIONS + implement function

### MCP Server (mcp_server.py)
- `@mcp.tool()` decorator, schema auto-generated from type hints
- Return type `str` (JSON serialized)
- Same implementation logic as agent.py tools

### Orchestration Pattern (analisi_bilancio_completa)
- 5-step: DISCOVER → PARSE → ANALYZE → EXPORT → SUMMARIZE
- Per-file error collection without stopping
- Priority logic: bilancio_depositato > situazione_contabile
- Deduplication per anno (keep highest totale_attivo)

### Template Filler (template_filler.py)
- `load_workbook(template)` → fill cells via `sheet.cell(row, col).value = valore`
- Mapping dicts: `MAPPING_STATO_PATRIMONIALE` (row → field name) and `MAPPING_CONTO_ECONOMICO`
- `COLONNE_ANNI = {0: 3, 1: 4, 2: 5, 3: 6}` (columns C-F for 4 years)
- Returns BytesIO, optionally saves to disk

### Streamlit Pattern (pages/1_upload.py)
- `@st.fragment` for isolated state
- `st.button("Label", type="primary")` triggers action
- Results in `st.session_state`
- Progress bar with `st.progress()`

---

## Dependencies

### Files to Modify
| File | Change |
|------|--------|
| `parsers/classifier.py` | Fix regex: `\s*` → `[\s_]*` for RPF, RSC, IRAP patterns |
| `reports/template_filler.py` | Complete rewrite for Beta template (19 sheets, new cell mappings) |
| `agent.py` | New tool `pianificazione_fiscale_completa` + scenario engine |
| `mcp_server.py` | New MCP tool matching agent.py |
| `pages/1_upload.py` (or new page) | Streamlit integration |
| `config.py` | Update template path to Beta |
| `core/models.py` | New dataclasses for scenarios (DatiScenario, ScenarioOttimizzazione) |

### Files NOT to Modify
- `parsers/bilancio_parser.py` — working, 43 fields extracted
- `parsers/dichiarazioni_parser.py` — working (once classifier routes correctly)
- `parsers/contributivo_parser.py` — working
- `analyzers/` — not needed (template formulas handle analysis)
- `core/security.py` — unchanged
- `core/utils.py` — unchanged

### Critical Dependency: Template Beta Structure
19 sheets:
1. **PF1_Analisi di Bilancio** — 1,040 cells, 746 formulas, SP+CE+indices
2. **PF2_Indici CNDCEC** — 147 cells, 70 formulas, CNDCEC financial health
3. **PF3_Pianificazione Fiscale** — 4,040 cells, 2,569 formulas, tax scenarios (IRPEF/IRES/IRAP/INPS/TFM/compensi)
4-19. **Calcolo Irpef (Scen 1 through 9)** — 15 sheets, 152 cells each, 66 formulas each

### Cell Mapping Mismatch
Old template_filler.py references:
- Sheet "Analisi di Bilancio" → now "PF1_Analisi di Bilancio"
- Sheet "Pianificazione Fiscale " → now "PF3_Pianificazione Fiscale"
- Sheet "Inps_Art_Comm_Si_Pian" → verify name in Beta
- Sheet "Simulatore Irpef" → now 15 separate "Calcolo Irpef" sheets
- TEMPLATE_PATH points to non-existent `pianificazione_fiscale_template.xlsx`

---

## Implementation Approaches

### Approach A: Minimal Orchestrator (Recommended)
- Fix classifier regex
- Rewrite template_filler.py with new cell mappings for all 19 sheets
- New orchestrator tool that calls existing parsers → fills template
- Scenario engine as a separate module (`analyzers/scenario_fiscale.py`)
- Validation module (`core/validation.py`)

### Approach B: Full Pipeline Rewrite
- Same as A but also rewrite parsers with better error handling
- More robust but scope creep risk

### Approach C: AI-Driven Template Filling
- Let Claude read the template and decide which cells to fill
- Flexible but unreliable and slow

**Selected: Approach A** — builds on working parsers, focused scope

---

## Impact Summary

### New Components
1. `analyzers/scenario_fiscale.py` — optimization scenario engine with Italian tax rules
2. `core/validation.py` — output validation (quadratura SP, coerenza CE)
3. `docs/DEVELOPER_GUIDE.md` — developer documentation

### Modified Components
4. `parsers/classifier.py` — regex fix (small change)
5. `reports/template_filler.py` — complete rewrite (largest change)
6. `agent.py` — new tool + orchestration logic
7. `mcp_server.py` — new MCP tool
8. `pages/1_upload.py` — new section/page
9. `config.py` — template path
10. `core/models.py` — new dataclasses

---

## External Research: Italian Fiscal Rules (Hardcodable Constants)

### IRPEF 2025 (Structural — 3 brackets)
```python
IRPEF_BRACKETS = [
    (28_000, 0.23),
    (50_000, 0.35),
    (float('inf'), 0.43),
]
ADDIZIONALE_REGIONALE_DEFAULT = 0.0173
ADDIZIONALE_COMUNALE_DEFAULT = 0.008
```

### IRES
```python
IRES_RATE = 0.24
```

### IRAP
```python
IRAP_RATE_BASE = 0.039
IRAP_RATES_BY_REGION = {
    "Trento": 0.0268, "Sardegna": 0.0293, "Lombardia": 0.039,
    "Veneto": 0.0408, "Marche": 0.0473, "Lazio": 0.0482, "Campania": 0.0497,
}
```

### INPS Gestione Artigiani/Commercianti 2025
```python
INPS_ARTIGIANI_RATE = 0.24
INPS_COMMERCIANTI_RATE = 0.2448
INPS_MINIMALE = 18_555
INPS_CONTRIBUTO_FISSO_ARTIGIANI = 4_460.64
INPS_CONTRIBUTO_FISSO_COMMERCIANTI = 4_549.70
INPS_SOGLIA_ADDIZIONALE = 55_448
INPS_MASSIMALE = 120_607
```

### INPS Gestione Separata (Amministratori SRL) 2025
```python
INPS_GS_RATE_NO_COPERTURA = 0.3372
INPS_GS_RATE_CON_COPERTURA = 0.24
INPS_GS_MASSIMALE = 120_607
INPS_GS_SPLIT_ADMIN = 1/3
INPS_GS_SPLIT_COMPANY = 2/3
```

### Dividendi
```python
DIVIDENDI_FLAT_TAX_PF = 0.26
DIVIDENDI_HOLDING_EXEMPTION = 0.95  # 95% esente
DIVIDENDI_HOLDING_EFFECTIVE_RATE = 0.012  # 1.2%
```

### TFM
```python
TFM_TASSAZIONE_SEPARATA_LIMIT = 1_000_000
TFM_REQUIRES_DATA_CERTA = True
```

### Optimization Break-Even Thresholds
```python
COMPENSO_EFFICIENT_ZONE = 28_000   # clearly better than dividendi
COMPENSO_BREAKEVEN_ZONE = 50_000   # above this, dividendi win
COMBINED_CORPORATE_TAX = 0.279     # IRES + IRAP approximate
COMBINED_DIVIDENDI_TAX = 0.466     # corporate + 26% individual
```

### Optimization Strategies (Engine Logic)
1. **Compenso + Dividendi Mix**: compenso up to ~28K-50K (IRPEF efficiency), dividendi above
2. **TFM Accrual**: annual accrual reduces IRES base, deferred personal taxation at average rate
3. **Holding Dividend Flow**: 1.2% effective tax on intragroup dividends (vs 26% to individual)
4. **SAS Trasparenza**: income splitting across partners, accomandanti exempt from INPS
5. **Trasparenza Fiscale SRL**: eliminates IRES if shareholders have low marginal IRPEF rates
6. **Intercompany Transactions**: management fees, asset rental between group entities (arm's length)
7. **Welfare Aziendale**: fringe benefits deductible for company, exempt for administrator up to 1,000 EUR

### Sources
- Agenzia delle Entrate — IRPEF aliquote, IRES, IRAP
- INPS — Gestione artigiani/commercianti 2025, Gestione Separata 2025
- Fiscomania — Dividendi 2025, TFM, Pianificazione fiscale SRL
- Soluzione Tasse — Compenso vs dividendi, PEX regime
