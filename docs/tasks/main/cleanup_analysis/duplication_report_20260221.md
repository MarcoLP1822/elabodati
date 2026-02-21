# Duplicate Code Clusters (Post-Implementation)

**Date**: 2026-02-21
**Branch**: main

## Cluster 1: pianificazione_fiscale_completa (2 instances)
- `agent.py:663-798` (~135 lines)
- `mcp_server.py:489-637` (~148 lines)

**Pattern**: Identical 9-step pipeline (classify, group, parse, validate, scenarios, fill, consolidate, summarize) copy-pasted between agent and MCP server
**Recommendation**: Extract shared logic to a function in a shared module (e.g., `core/pianificazione.py`) and call it from both agent.py and mcp_server.py
**Effort**: medium

## Pre-Existing Duplication (from previous report)
See `duplication_report.md` for Clusters 1-5 covering DatiBilancio JSON construction, serialization, and general agent/MCP tool duplication (~200-250 lines reducible).

## Note
The new pianificazione_fiscale_completa duplication is the largest single duplicated block added by this feature. All other duplication is pre-existing.
