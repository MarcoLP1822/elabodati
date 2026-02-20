# Duplicate Code Clusters

**Date**: 2026-02-20
**Branch**: main

## Cluster 1: DatiBilancio JSON Construction (4 instances)
- `agent.py:341-388`
- `agent.py:472-508`
- `mcp_server.py:236-277`
- `mcp_server.py:414-449`

**Pattern**: ~40-line blocks parsing JSON into DatiBilancio objects with stato_patrimoniale/conto_economico nesting
**Recommendation**: Extract to `parse_bilancio_json()` in core/utils.py
**Effort**: low

## Cluster 2: DatiContributivi JSON Parsing (2 instances)
- `agent.py:414-429`
- `mcp_server.py:317-332`

**Pattern**: JSON → DatiContributivi object construction
**Recommendation**: Extract to `parse_contributivi_json()` in core/utils.py
**Effort**: low

## Cluster 3: Bilancio JSON Serialization (2 instances)
- `agent.py:268-303`
- `mcp_server.py:121-156`

**Pattern**: 30-line JSON serialization of DatiBilancio to structured dict
**Recommendation**: Add `to_json_dict()` method to DatiBilancio dataclass
**Effort**: low

## Cluster 4: Other Model Serialization (4 instances)
- `agent.py:311-323` (dichiarazioni)
- `mcp_server.py:177-189` (dichiarazioni)
- `agent.py:331-338` (contributivi)
- `mcp_server.py:210-217` (contributivi)

**Pattern**: Model → JSON dict conversion
**Recommendation**: Add `to_json_dict()` to DatiDichiarazione and DatiContributivi
**Effort**: low

## Cluster 5: Agent/MCP Tool Duplication (~20 instances)
- `agent.py:246-658` vs `mcp_server.py:38-481`

**Pattern**: ~10 nearly identical tool implementations with different interface wrappers
**Recommendation**: Extract shared core logic to core/tools.py (medium-term)
**Effort**: high

## Estimated Reduction
~200-250 lines from Clusters 1-4 alone.
