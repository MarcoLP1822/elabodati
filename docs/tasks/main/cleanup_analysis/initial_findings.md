# Initial Dead Code Findings

**Scope**: Full repo (4b55a91..5c2c545) — 34 files
**Date**: 2026-02-20
**Branch**: main

## Pattern Counts

| Pattern | Count |
|---------|-------|
| Orphaned imports | 5 |
| Unused functions/methods | 3 |
| Unused constants | 1 |
| Dead code blocks | 1 |
| Unused dataclass fields | ~15 |
| Abstract methods never called | 2 |

## SAFE_TO_REMOVE (Confirmed)

1. **mcp_server.py:12** — Orphaned import `ExcelParser`
2. **mcp_server.py:13** — Orphaned import `calcola_indici` (partial)
3. **agent.py:544** — Orphaned import `extract_year_from_filename`
4. **config.py:53** — Unused constant `CASSE_PREVIDENZIALI`
5. **parsers/bilancio_parser.py:6** — Orphaned import `VoceBilancio`
6. **pages/2_analisi_bilancio.py:6** — Orphaned import `calcola_indici`
7. **parsers/contributivo_parser.py:86-91** — Dead settimane parsing loop (does nothing)

## NEEDS_VALIDATION

1. **analyzers/bilancio.py:171-173** — `confronta()` method never called
2. **analyzers/base.py:16-23** — Abstract methods `get_nome_analisi()` / `get_descrizione()` never called
3. **core/models.py:8-14** — `VoceBilancio` dataclass never instantiated
4. **core/models.py** — ~15 unused DatiBilancio fields
5. **reports/template_filler.py:324-331** — `get_fogli_disponibili()` only in __main__
6. **reports/template_filler.py:334-350** — `verifica_template()` only in __main__
