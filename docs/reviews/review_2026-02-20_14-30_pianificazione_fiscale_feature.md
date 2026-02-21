# Review Analysis: Agente Pianificazione Fiscale Autonomo -- Full Feature Review

**Date**: 2026-02-20 14:30
**Focus Area**: Critical/High bugs, integration wiring, data flow correctness
**Context**: All new/modified files for the "Pianificazione Fiscale Autonomo" feature

---

## Summary

The feature is **well-architected and fundamentally sound**. The data flow from parsers through scenario engine to template filler is correctly wired. The 9-step pipeline in `agent.py` and `mcp_server.py` is logically complete. I found **no show-stopping CRITICAL bugs** that would crash the system on a normal run.

There are **3 HIGH issues** that affect correctness of output, **5 MEDIUM issues** affecting robustness, and several LOW items.

---

## Strengths

1. **Clean separation of concerns**: Pure functions in `scenario_fiscale.py`, data models in `models.py`, orchestration in `agent.py`. Easy to test each layer independently.

2. **Fiscal constants centralized**: All tax rates in `config.py` FISCAL_CONSTANTS, referenced everywhere via aliases. Single source of truth for 2025 rates.

3. **Defensive coding**: `_ultimo_anno_bilancio()` returns None safely, `max(..., 0.0)` guards negative imponibile, `getattr(dati, attr, 0) or 0` handles missing fields gracefully.

4. **Template sheet name handling**: The trailing space in `PF3_Pianificazione Fiscale ` is correctly captured in `_pf3_filler.py:PF3_SHEET_NAME` and used by `template_filler.py` via import. Verified against actual template.

5. **Deduplication logic**: Bilanci per-anno deduplication with priority (bilancio depositato > situazione contabile) is well-implemented in both `agent.py` and `mcp_server.py`.

6. **Security layer**: Path validation, file size limits, sanitized error messages, JSON payload validation -- all consistently applied.

---

## Critical Issues

**None found.** The system will not crash on a normal execution path.

---

## High Issues

### H1. `_aggrega_bilanci` field type check is fragile (template_filler.py:174)

```python
if f.type == "float" or f.type is float:
```

This works TODAY because dataclass fields with `float = 0.0` defaults resolve to `<class 'float'>` at runtime. However, if anyone adds `from __future__ import annotations` to `models.py` (as is already done in `validation.py`), all type annotations become **strings** and `f.type` would be `'float'` (a string), not `<class 'float'>`. The `f.type == "float"` branch handles this, BUT `Optional[float]` fields (like `punteggio_isa` in DatiDichiarazione) would return `'Optional[float]'` which matches neither check.

**Impact**: Currently safe. Becomes a silent data-loss bug if `from __future__ import annotations` is added to `models.py`. The consolidation aggregation would silently skip some float fields.

**Fix**: Use `isinstance(getattr(consolidato, f.name), (int, float))` as the check, or explicitly list the fields to aggregate.

**Severity**: HIGH (latent bug, easy to trigger accidentally)

### H2. `genera_scenario_base` extracts compenso from wrong RPF field (scenario_fiscale.py:203)

```python
compenso = rpf.reddito_lavoro_autonomo or rpf.reddito_impresa or 0.0
```

For an SRL administrator, the compenso should come from `reddito_complessivo` or a specific "redditi assimilati al lavoro dipendente" field. `reddito_lavoro_autonomo` is for professionisti (P.IVA), not for compensi amministratore. If the administrator has no other self-employment income, this will be 0, and the base scenario's IRPEF will be 0 -- making all `risparmio_vs_base` calculations meaningless.

**Impact**: Base scenario may show zero tax burden, making optimization deltas incorrect. The report will show misleading savings.

**Fix**: Either add a `reddito_assimilato` field to `DatiDichiarazione`, or fall back to `reddito_complessivo` as a proxy.

**Severity**: HIGH (incorrect output, not a crash)

### H3. IRAP calculation uses utile_ante_imposte as base, not valore_produzione (scenario_fiscale.py:147)

```python
irap = calcola_irap(utile_ante_imposte)
```

In `_calcola_carico_totale_srl`, IRAP is computed on `utile_ante_imposte`. But IRAP's base is the **valore della produzione netta** (A - B in the CE, before financial items and taxes), NOT the pre-tax profit. This will systematically understate IRAP if there are significant financial charges or income.

**Impact**: IRAP calculation is wrong for entities with material financial items. All scenarios will have the same IRAP error (so relative comparisons are partially preserved), but absolute tax burden numbers will be inaccurate.

**Fix**: Pass `valore_produzione` (or `differenza_ab`) as a separate parameter to `_calcola_carico_totale_srl` and use it for IRAP.

**Severity**: HIGH (systematically wrong output)

---

## Medium Issues

### M1. `SHEET_PF3` dead constant creates confusion (template_filler.py:19)

```python
SHEET_PF3 = "PF3_Pianificazione Fiscale"   # No trailing space -- WRONG
```

This constant is defined but never used. If a future developer references it instead of `PF3_SHEET_NAME`, they will get a KeyError on `wb[SHEET_PF3]` or a silent skip on `if SHEET_PF3 in wb.sheetnames`.

**Fix**: Remove the dead constant or fix it to include the trailing space.

### M2. `valida_output_excel` EXPECTED_SHEETS has wrong PF3 name (validation.py:13)

```python
"PF3_Pianificazione Fiscale",  # Missing trailing space
```

If `valida_output_excel` is ever called, it will always report "Foglio mancante: PF3_Pianificazione Fiscale" as a false-positive warning. Currently not called in the pipeline, but misleading if used for QA.

**Fix**: Change to `"PF3_Pianificazione Fiscale "` (with trailing space).

### M3. `_irpef_filler.py` lists 16 sheet names but template has 15 (line 16-33)

The code lists:
```python
IRPEF_SHEET_NAMES = [
    "Calcolo Irpef Scen 1",
    ...
    "Calcolo Irpef (9)",    # 16 entries
]
```

Counting: the list has 16 entries. The template has 15 Calcolo Irpef sheets (confirmed). However, the code skips missing sheets (`if sheet_name not in wb.sheetnames: continue`), so no crash occurs.

**Actual count verification**: Scen 1, Scen 2_1 to 2_5 (5), Scen 4_1 to 4_5 (5), (5) through (9) (5) = 1+5+5+5 = 16 entries in code, and 15 sheets in template. One name must not match.

**Fix**: Verify which sheet name is extra and remove it, or confirm the template should have it.

### M4. Duplicate code between agent.py and mcp_server.py

The entire `pianificazione_fiscale_completa` function is copy-pasted between `agent.py` (lines 663-798) and `mcp_server.py` (lines 489-637). They are almost identical. Any bug fix must be applied twice.

**Fix**: Extract into a shared function in a service layer module (e.g., `services/pianificazione.py`), call from both.

### M5. `_popola_scenario2_sas` is a no-op (pf3_filler.py:211-224)

The function body is just `pass`. When a SAS entity goes through the pipeline, Scenario 2 cells in PF3 will remain empty. The code at line 172 calls it but it does nothing.

**Impact**: SAS entities get no scenario data filled into PF3. The sheet will rely solely on whatever PF1 formulas pull from columns C-F.

**Fix**: Implement or add a TODO comment explaining why it's deferred.

---

## Low Issues

### L1. `_IRPEF_2025_BRACKETS` in _irpef_filler.py uses 6 rows with split 0-15K and 15K-28K at same rate

The code splits the first bracket (0-28K at 23%) into two rows (0-15K and 15K-28K) to match the template's 6-row layout. This is intentional and correct for the template structure, but the comment could be clearer about why.

### L2. ENTITY_PATTERNS hardcodes client-specific company names (classifier.py:144-150)

`ENTITY_PATTERNS` contains names like "Ciardiello Holding Srl", "AFG Farma Srl", etc. This works for the current client but makes the code non-reusable. Should eventually be configuration-driven.

### L3. `has_holding=True` is hardcoded (scenario_fiscale.py:453)

```python
scenario_div = genera_scenario_dividendi_mix(
    utile_ante_imposte, scenario_base, has_holding=True
)
```

This assumes every SRL has a holding company above it. For entities without a holding, dividendi will be taxed at 1.2% instead of 26%, producing wildly optimistic scenarios.

**Borderline HIGH**: For the current client (Ciardiello group with holding), this is correct. For general use, it's a logic error.

### L4. TFM tassazione separata approximation is rough (scenario_fiscale.py:161)

```python
tfm_tax = round(tfm * aliquota_media * 0.5, 2)
```

The factor of 0.5 on the average rate is an approximation. Actual tassazione separata uses the average rate of the prior 2 years. This is documented as approximate but may produce misleading savings numbers.

### L5. `DatiINPS` and `DatiIRPEF` dataclasses defined but not used in the pipeline (models.py:145-162)

These are referenced only in `pages/2_analisi_bilancio.py` for the Streamlit UI but not connected to the fiscal planning pipeline.

---

## Data Flow Verification

### Happy Path: `tool_pianificazione_fiscale_completa(folder_path)`

```
folder_path
  |
  v
1. classifica_cartella(folder) --> list[dict] with {file, tipo, anno, confidenza}
  |
  v
2. classifica_per_entita(classificazione) --> dict[nome_entita -> list[dict]]
  |
  v
3. For each entity:
   - BilancioParser().parse(file) --> DatiBilancio  [VERIFIED: returns DatiBilancio]
   - DichiarazioniParser().parse(file) --> DatiDichiarazione  [VERIFIED]
   - ContributivoParser().parse(file) --> DatiContributivi  [VERIFIED]
  |
  v
4. Build DatiEntita(nome, tipo, settore, bilanci, dichiarazioni, contributivi, scenari=[])
  |
  v
5. valida_dati_bilancio(bil) --> warnings  [VERIFIED: accepts DatiBilancio, returns list[str]]
  |
  v
6. genera_scenari(bilanci, dichiarazioni, tipo) --> list[ScenarioFiscale]
   |
   +-- genera_scenario_base(bilanci, dichiarazioni) --> ScenarioFiscale
   +-- genera_scenario_compenso_ottimale(utile, base) --> ScenarioFiscale
   +-- genera_scenario_compenso_tfm(utile, compenso) --> ScenarioFiscale
   +-- genera_scenario_dividendi_mix(utile, base, has_holding) --> ScenarioFiscale
  |
  v
7. compila_template_beta(DatiEntita, output_path) --> BytesIO
   |
   +-- _compila_pf1(sheet, DatiEntita) -- fills SP/CE data
   +-- compila_pf3(sheet, DatiEntita, scenari) -- fills scenario params
   +-- compila_calcolo_irpef(wb, FISCAL_CONSTANTS) -- verifies IRPEF brackets
  |
  v
8. compila_template_consolidato(entita_list, output_path) --> BytesIO
   |
   +-- _aggrega_bilanci(entita_list) -- sums float fields per year
   +-- compila_template_beta(gruppo_entita)
  |
  v
9. JSON summary with file paths, warnings, errors
```

**Verdict**: The data flow is COMPLETE and correctly wired. All types match at each boundary. No broken imports or missing function signatures.

---

## Integration Verification

| Import | Source | Target | Status |
|--------|--------|--------|--------|
| `classifica_documento` | parsers/classifier.py | agent.py, mcp_server.py, pages/1_upload.py | OK |
| `classifica_per_entita` | parsers/classifier.py | agent.py, mcp_server.py | OK |
| `rileva_tipo_entita` | parsers/classifier.py | agent.py, mcp_server.py | OK |
| `rileva_settore_cndcec` | parsers/classifier.py | agent.py, mcp_server.py | OK |
| `genera_scenari` | analyzers/scenario_fiscale.py | agent.py, mcp_server.py | OK |
| `compila_template_beta` | reports/template_filler.py | agent.py, mcp_server.py | OK |
| `compila_template_consolidato` | reports/template_filler.py | agent.py, mcp_server.py | OK |
| `compila_pf3` | reports/_pf3_filler.py | reports/template_filler.py | OK |
| `compila_calcolo_irpef` | reports/_irpef_filler.py | reports/template_filler.py | OK |
| `PF3_SHEET_NAME` | reports/_pf3_filler.py | reports/template_filler.py | OK (trailing space correct) |
| `valida_dati_bilancio` | core/validation.py | agent.py, mcp_server.py | OK |
| `FISCAL_CONSTANTS` | config.py | scenario_fiscale.py, template_filler.py, _irpef_filler.py | OK |
| `SETTORE_CNDCEC_MAP` | config.py | classifier.py, template_filler.py | OK |
| `DatiEntita` | core/models.py | template_filler.py, _pf3_filler.py, agent.py, mcp_server.py | OK |
| `ScenarioFiscale` | core/models.py | scenario_fiscale.py, _pf3_filler.py, template_filler.py | OK |

All imports verified. No circular dependencies detected.

---

## Priority Action Items

1. **[HIGH] Fix IRAP base in `_calcola_carico_totale_srl`** -- use valore_produzione instead of utile_ante_imposte
2. **[HIGH] Fix compenso extraction in `genera_scenario_base`** -- use reddito_complessivo or add redditi_assimilati field
3. **[HIGH] Guard `_aggrega_bilanci` against future `from __future__ import annotations`** -- use runtime isinstance check
4. **[MEDIUM] Fix PF3 sheet name in validation.py EXPECTED_SHEETS** -- add trailing space
5. **[MEDIUM] Remove dead SHEET_PF3 constant in template_filler.py**
6. **[MEDIUM] Implement or stub `_popola_scenario2_sas`**
7. **[MEDIUM] Extract shared pipeline code from agent.py/mcp_server.py into service module**
