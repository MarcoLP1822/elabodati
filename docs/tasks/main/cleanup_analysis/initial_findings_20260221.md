# Initial Dead Code Findings (Post-Implementation)

**Scope**: 20 committed files (pianificazione fiscale feature), post code-review
**Date**: 2026-02-21
**Branch**: main

## Pattern Counts

| Pattern | Count |
|---------|-------|
| Orphaned imports | 3 |
| Unused constants/variables | 2 |
| Commented-out code | 1 block |
| No-op functions | 1 |
| Redundant re-imports | 1 |

## Findings by File

### reports/template_filler.py
1. **Orphaned import**: `Workbook` from `openpyxl.workbook` (line 9) — not used in any annotation or code
2. **Orphaned import**: `ScenarioFiscale` from `core.models` (line 12) — not referenced in template_filler.py

### reports/_pf3_filler.py
3. **Unused constant**: `_L_CE_ROWS` (lines 26-49) — dict defined but never iterated
4. **Unused constant**: `_SCENARIO4_COMPENSO_ROWS` (line 64) — list defined but not iterated
5. **No-op function**: `_popola_scenario2_sas()` (lines 211-224) — body is `pass`

### pages/2_analisi_bilancio.py
6. **Commented-out code**: Lines 14-18 — old import + multi-line comment about removed API

### mcp_server.py
7. **Redundant re-import**: Line 320 `from core.models import DatiContributivi, DatiDichiarazione` — already imported at line 20

## Investigation Chunks

### Chunk A: Report Modules
- `reports/template_filler.py`, `reports/_pf3_filler.py`, `reports/_irpef_filler.py`

### Chunk B: Interface Modules
- `agent.py`, `mcp_server.py`, `pages/1_upload.py`, `pages/2_analisi_bilancio.py`
