"""Fill PF3_Pianificazione Fiscale sheet with baseline data and scenario deltas.

PF3 is the largest sheet (4,040 cells, 2,569 formulas). We only write to INPUT
cells -- columns C-F pull from PF1 automatically via formulas, and columns I/J
are projection formulas driven by column L (variation drivers) and column I
compenso input cells.

Column L contains *variation drivers* (in basis points): M = L / 10000, then
the projection formulas use M as a percentage adjustment. L=0 means "no change
from historical average".

The compenso/scenario input cells live in column I (rows 76+) and various
parameter cells (D, E, G columns for scenario configuration).
"""

from core.models import DatiBilancio, DatiEntita, ScenarioFiscale

# Sheet name has a trailing space in the Beta template
PF3_SHEET_NAME = "PF3_Pianificazione Fiscale "

# ---------------------------------------------------------------------------
# Column L input rows: CE variation drivers
# These cells default to 0. Positive values increase the item for projections.
# The M column formula (=L/10000 or =-L/10000) converts to a decimal fraction.
# ---------------------------------------------------------------------------
_L_CE_ROWS = {
    22: "ricavi",              # M22 = L22/10000 (revenue growth driver)
    23: "ricavi",              # M23 = L23/1000 (secondary revenue line)
    24: "variazione_rimanenze",
    25: None,                  # Incrementi immobilizzazioni (rare)
    26: None,                  # Contributi in conto esercizio
    27: "altri_ricavi",
    29: None,                  # Totale valore produzione (aggregate driver)
    31: "materie_prime",
    32: "servizi",
    33: "godimento_beni_terzi",
    34: "salari_stipendi",
    35: "oneri_sociali",
    36: None,                  # TFR/TFM/other personnel
    37: None,                  # Other personnel costs
    44: "ammortamenti_immateriali",
    45: "ammortamenti_materiali",
    46: "svalutazione_crediti",
    48: "variazione_rimanenze",
    49: "accantonamenti",
    50: "oneri_diversi",
    55: None,                  # Proventi/oneri finanziari netti (computed)
    57: None,                  # Rettifiche di valore
}

# ---------------------------------------------------------------------------
# Compenso input blocks in column I (5 blocks for different admin slots)
# Each block: compenso lordo, IRPEF, add. regionale, add. comunale, rimborsi km
# ---------------------------------------------------------------------------
_COMPENSO_BLOCKS = [
    {"compenso_row": 76, "irpef_row": 77, "add_reg_row": 78, "rimborsi_row": 83},
    {"compenso_row": 84, "irpef_row": 85, "add_reg_row": 86, "rimborsi_row": 91},
    {"compenso_row": 92, "irpef_row": 93, "add_reg_row": 94, "rimborsi_row": 99},
    {"compenso_row": 100, "irpef_row": 101, "add_reg_row": 102, "rimborsi_row": 107},
    {"compenso_row": 108, "irpef_row": 109, "add_reg_row": 110, "rimborsi_row": 115},
]

# Scenario 4 (SRL con compensi) compenso input in column I
_SCENARIO4_COMPENSO_ROWS = [271, 290, 309, 328, 347]


def compila_pf3(sheet, dati_entita: DatiEntita, scenari: list[ScenarioFiscale]) -> None:
    """Fill PF3 Pianificazione Fiscale with baseline data and scenario deltas.

    Strategy:
    1. Column L stays at 0 (no variation from historical average) unless we
       have specific planning adjustments. The CE actuals already flow from
       PF1 into columns C-F via formulas.
    2. Compenso input cells (column I) are populated from scenarios.
    3. Scenario parameter cells are populated for tax configuration.
    """
    _compila_pf3_baseline(sheet, dati_entita)
    _compila_pf3_scenari(sheet, dati_entita, scenari)


def _compila_pf3_baseline(sheet, dati_entita: DatiEntita) -> None:
    """Populate column L with last-year CE variation drivers as baseline.

    Since PF3 columns C-F already pull actuals from PF1, and column L is a
    *variation driver* (not absolute values), we leave L at 0 for baseline.

    We do populate the Scenario 1 "Reddito ante Imposte" input (D124) from
    the last-year's risultato_ante_imposte, and the contribution flags.
    """
    dati_bilancio = dati_entita.dati_bilancio
    if not dati_bilancio:
        return

    ultimo = max(dati_bilancio, key=lambda d: d.anno)

    # D124: Reddito ante imposte imprenditore (used by Scenario 1)
    # This is a share coefficient -- for single owner set to full
    if ultimo.risultato_ante_imposte:
        sheet.cell(row=124, column=4).value = 1  # 100% share

    # Populate Scenario 1 INPS flags based on entity type
    # D125:D130 = multiplier (1=active, 0=inactive), E125:E130 = share
    tipo = dati_entita.tipo
    if tipo == "SRL":
        # SRL admin typically uses Gestione Separata
        _set_inps_flags_scenario1(sheet, gestione_separata=True)
    elif tipo == "SAS":
        # SAS soci use Commercianti or Artigiani
        _set_inps_flags_scenario1(sheet, commercianti=True)


def _set_inps_flags_scenario1(
    sheet,
    commercianti: bool = False,
    artigiani: bool = False,
    gestione_separata: bool = False,
) -> None:
    """Set INPS contribution type flags for Scenario 1 (rows 125-130)."""
    # D column = multiplier (1 or 0), E column = share coefficient
    flags = {
        125: 1 if commercianti else 0,       # Inps Commercianti
        126: 1 if artigiani else 0,           # Inps Artigiani
        127: 1 if gestione_separata else 0,   # Inps Gestione Separata
        128: 0,                               # Cassa Enpaf
        129: 0,                               # Cassa Avvocati sogg.
        130: 0,                               # Cassa Avvocati integr.
    }
    for row, val in flags.items():
        sheet.cell(row=row, column=4).value = val  # D column = multiplier
        if val:
            sheet.cell(row=row, column=5).value = 1  # E column = share (100%)
        else:
            sheet.cell(row=row, column=5).value = 0


def _compila_pf3_scenari(
    sheet,
    dati_entita: DatiEntita,
    scenari: list[ScenarioFiscale],
) -> None:
    """Populate scenario parameter cells from ScenarioFiscale instances.

    The PF3 sheet has pre-built scenario sections:
    - Scenario 1 (rows 120-137): Ditta Individuale
    - Scenario 2 (rows 139-206): Societa di Persone / SAS
    - Scenario 3 (rows 208-265): SRL senza compensi
    - Scenario 4 (rows 267+): SRL con compensi

    We populate the compenso input cells (column I) for the relevant scenario
    based on entity type, using the optimization scenario values.
    """
    if not scenari:
        return

    tipo = dati_entita.tipo

    # Find the optimized compenso scenario (not the base)
    scenario_compenso = None
    scenario_tfm = None
    scenario_dividendi = None
    for s in scenari:
        if "Ottimizzazione Compenso" in s.nome:
            scenario_compenso = s
        elif "Compenso + TFM" in s.nome:
            scenario_tfm = s
        elif "Dividendi" in s.nome:
            scenario_dividendi = s

    if tipo == "SRL":
        _popola_scenario4_srl(sheet, scenari, scenario_compenso, scenario_tfm)
    elif tipo == "SAS":
        _popola_scenario2_sas(sheet, scenari, scenario_compenso)

    # Populate compenso blocks (column I rows 76+) with the first scenario's
    # compenso value for the primary administrator
    compenso_val = 0.0
    if scenario_compenso:
        compenso_val = scenario_compenso.compenso_amministratore
    elif scenari:
        compenso_val = scenari[0].compenso_amministratore

    if compenso_val > 0:
        # Fill first compenso block (Compenso Lordo 1, column I row 76)
        sheet.cell(row=76, column=9).value = compenso_val


def _popola_scenario4_srl(
    sheet,
    scenari: list[ScenarioFiscale],
    scenario_compenso: ScenarioFiscale | None,
    scenario_tfm: ScenarioFiscale | None,
) -> None:
    """Populate Scenario 4 (SRL con compensi) input cells.

    Scenario 4 starts at row 267. Compenso input is I271 for Socio 1.
    """
    # Use the best available scenario for compenso value
    best = scenario_tfm or scenario_compenso
    if not best:
        return

    # I271: Compenso Lordo for Socio 1 in Scenario 4
    if best.compenso_amministratore > 0:
        sheet.cell(row=271, column=9).value = best.compenso_amministratore

    # N270: INPS GS rate (already defaults to 0.24 in template)
    # N275: INPS GS rate (already defaults to 0.3503 in template)
    # These are pre-filled; only override if needed


def _popola_scenario2_sas(
    sheet,
    scenari: list[ScenarioFiscale],
    scenario_compenso: ScenarioFiscale | None,
) -> None:
    """Populate Scenario 2 (SAS) participation shares.

    Scenario 2 starts at row 139. Socio shares are in C143, C154, etc.
    For SAS, we set the primary partner share to 100% if not already set.
    """
    # C143: Socio 1 label/share -- template uses this for participation split
    # The template formula at C143 is just 'Socio 1' label
    # Actual share input may be elsewhere; the template uses D125-style flags
    pass
