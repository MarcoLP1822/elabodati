# Cleanup Summary

**Date**: 2026-02-20
**Branch**: main
**Scope**: Full repo — 34 files analyzed

## Executive Summary

Analyzed all tracked files across 3 commits. Found **7 confirmed safe removals** and **6 items needing manual review**. The codebase is generally clean with minimal dead code. Main issues are orphaned imports and one dead code block.

## Safe Removals (CONFIRMED_SAFE)

| # | File | Line(s) | What | Why Safe |
|---|------|---------|------|----------|
| 1 | mcp_server.py | 12 | `ExcelParser` import | Never used in file |
| 2 | mcp_server.py | 13 | `calcola_indici` import | Never called in file |
| 3 | agent.py | 544 | `extract_year_from_filename` import | Never called in function |
| 4 | config.py | 53 | `CASSE_PREVIDENZIALI` constant | Never imported anywhere |
| 5 | parsers/bilancio_parser.py | 6 | `VoceBilancio` import | Never used in file |
| 6 | pages/2_analisi_bilancio.py | 6 | `calcola_indici` import | Never called in page |
| 7 | parsers/contributivo_parser.py | 86-91 | Dead settimane loop | Loop body is `pass` — does nothing |

## Manual Review Required (UNCERTAIN)

| # | File | Line(s) | What | Concern |
|---|------|---------|------|---------|
| 1 | analyzers/bilancio.py | 171-173 | `confronta()` method | Never called — maybe future API? |
| 2 | analyzers/base.py | 16-23 | Abstract methods | Implemented but never called |
| 3 | core/models.py | 8-14 | `VoceBilancio` dataclass | Never instantiated |
| 4 | core/models.py | various | ~15 unused DatiBilancio fields | May be needed for template filling |
| 5 | reports/template_filler.py | 324-331 | `get_fogli_disponibili()` | Only used in __main__ test |
| 6 | reports/template_filler.py | 334-350 | `verifica_template()` | Only used in __main__ test |

## Excluded (KEEP)

- agent.py print statements — intentional CLI output
- Empty `__init__.py` files — standard Python package markers
- `__main__` test blocks — standard self-test pattern
- Parser abstract base class pattern — by design
- Streamlit page patterns — framework convention
- All error handling with `sanitize_error` — correct pattern

## Estimated Impact

- **Safe removals**: ~20 lines of dead code
- **If UNCERTAIN items also removed**: ~60 additional lines
- **Duplication consolidation** (separate effort): ~200-250 lines reducible
