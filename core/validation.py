"""Validazione dati di bilancio estratti e output Excel compilato."""

from __future__ import annotations

from openpyxl import Workbook

from core.models import DatiBilancio

EXPECTED_SHEETS = [
    "PF1_Analisi di Bilancio",
    "PF2_Indici CNDCEC",
    "PF3_Pianificazione Fiscale ",
]


def valida_dati_bilancio(dati: DatiBilancio) -> list[str]:
    """Validates extracted balance sheet data for consistency.

    Returns list of human-readable warnings (in Italian) with anno context.
    """
    warnings: list[str] = []

    # 1. Quadratura SP: totale attivo deve essere uguale a totale passivo
    if dati.totale_attivo > 0 and dati.totale_passivo > 0:
        diff = abs(dati.totale_attivo - dati.totale_passivo)
        if diff > 1.0:
            warnings.append(
                f"Anno {dati.anno}: Attivo ({dati.totale_attivo}) "
                f"\u2260 Passivo ({dati.totale_passivo}), "
                f"differenza={diff:.2f}"
            )

    # 2. CE coerenza: ricavi presenti ma utile e imposte entrambi a zero
    if dati.ricavi > 0 and dati.utile_perdita == 0 and dati.imposte == 0:
        warnings.append(
            f"Anno {dati.anno}: Ricavi presenti ({dati.ricavi}) "
            f"ma utile e imposte entrambi a zero — possibile problema di estrazione"
        )

    # 3. Sanity check importi
    if dati.ricavi < 0:
        warnings.append(
            f"Anno {dati.anno}: Ricavi negativi ({dati.ricavi})"
        )

    if dati.patrimonio_netto < -1_000_000:
        warnings.append(
            f"Anno {dati.anno}: Patrimonio netto estremamente negativo "
            f"({dati.patrimonio_netto})"
        )

    # 4. Completeness: dati minimi presenti
    if dati.totale_attivo == 0:
        warnings.append(
            f"Anno {dati.anno}: Nessun dato Stato Patrimoniale estratto "
            f"(totale attivo = 0)"
        )

    if dati.ricavi == 0 and dati.valore_produzione == 0:
        warnings.append(
            f"Anno {dati.anno}: Nessun dato Conto Economico estratto "
            f"(ricavi e valore produzione = 0)"
        )

    return warnings


def valida_output_excel(wb: Workbook) -> list[str]:
    """Validates filled Excel template for consistency.

    Returns list of human-readable warnings (in Italian).
    """
    warnings: list[str] = []
    sheet_names = wb.sheetnames

    # 1. Verifica esistenza fogli principali
    for expected in EXPECTED_SHEETS:
        if expected not in sheet_names:
            warnings.append(
                f"Foglio mancante nel workbook: '{expected}'"
            )

    # 2. PF1 data presence: almeno alcune celle in C3:F9 non-zero
    if "PF1_Analisi di Bilancio" in sheet_names:
        ws = wb["PF1_Analisi di Bilancio"]
        has_data = False
        for row in range(3, 10):  # rows 3-9
            for col_letter in ("C", "D", "E", "F"):
                cell_value = ws[f"{col_letter}{row}"].value
                if cell_value is not None and cell_value != 0:
                    has_data = True
                    break
            if has_data:
                break

        if not has_data:
            warnings.append(
                "PF1_Analisi di Bilancio: nessun dato SP trovato "
                "nelle celle C3:F9 — il foglio potrebbe essere vuoto"
            )

        # 3. PF1 year headers: C2 deve contenere un anno intero
        year_value = ws["C2"].value
        if year_value is None:
            warnings.append(
                "PF1_Analisi di Bilancio: cella C2 vuota "
                "— anno di partenza non impostato"
            )
        elif not isinstance(year_value, (int, float)):
            warnings.append(
                f"PF1_Analisi di Bilancio: cella C2 contiene '{year_value}' "
                f"— atteso un anno intero (es. 2021)"
            )
        elif isinstance(year_value, float) and year_value != int(year_value):
            warnings.append(
                f"PF1_Analisi di Bilancio: cella C2 contiene {year_value} "
                f"— atteso un anno intero (es. 2021)"
            )

    return warnings
