"""Compila il template Excel Pianificazione Fiscale (versione Beta)."""

from dataclasses import fields as dataclass_fields
from io import BytesIO
from pathlib import Path
from typing import Optional

from openpyxl import load_workbook
from openpyxl.workbook import Workbook

from config import FISCAL_CONSTANTS, TEMPLATE_BETA_PATH, SETTORE_CNDCEC_MAP
from core.models import DatiBilancio, DatiEntita, ScenarioFiscale
from reports._irpef_filler import compila_calcolo_irpef
from reports._pf3_filler import PF3_SHEET_NAME, compila_pf3

# Sheet name constants
SHEET_PF1 = "PF1_Analisi di Bilancio"
SHEET_PF2 = "PF2_Indici CNDCEC"
# Column mapping: year index -> Excel column (C=3, D=4, E=5, F=6)
COLONNE_ANNI = {0: 3, 1: 4, 2: 5, 3: 6}

# SP Attivo row mapping
SP_ATTIVO_ROWS = {
    3: "immobilizzazioni",
    4: "rimanenze",
    5: "crediti_verso_soci",
    6: "crediti_entro",
    7: "crediti_oltre",
    8: "liquidita",
    9: "ratei_risconti_attivo",
}

# SP Passivo row mapping
SP_PASSIVO_ROWS = {
    11: "patrimonio_netto",
    12: "tfr",
    13: "tfm",
    14: "fondi_rischi",
    15: "debiti_lungo",
    16: "debiti_breve",
    17: "ratei_risconti_passivo",
}

# CE row mapping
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
    55: "_oneri_fin_netti",
    66: "imposte",
}


def compila_template_beta(
    dati_entita: DatiEntita,
    output_path: Optional[Path] = None,
) -> BytesIO:
    """Compila il template Beta con i dati dell'entita.

    Args:
        dati_entita: DatiEntita con bilanci, dichiarazioni, scenari
        output_path: Path opzionale per salvare su disco
    Returns:
        BytesIO con il file Excel compilato
    """
    if not TEMPLATE_BETA_PATH.exists():
        raise FileNotFoundError(f"Template non trovato: {TEMPLATE_BETA_PATH}")

    wb = load_workbook(TEMPLATE_BETA_PATH)

    # Fill each sheet
    if SHEET_PF1 in wb.sheetnames:
        _compila_pf1(wb[SHEET_PF1], dati_entita)
    if SHEET_PF2 in wb.sheetnames:
        _compila_pf2(wb[SHEET_PF2], dati_entita)

    # PF3 - Pianificazione Fiscale
    if PF3_SHEET_NAME in wb.sheetnames:
        compila_pf3(wb[PF3_SHEET_NAME], dati_entita, dati_entita.scenari)

    # Calcolo IRPEF sheets - verify/update tax brackets
    compila_calcolo_irpef(wb, FISCAL_CONSTANTS)

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(output.getvalue())
        output.seek(0)

    return output


def _compila_pf1(sheet, dati_entita: DatiEntita) -> None:
    """Fill PF1 sheet with SP and CE data for up to 4 years."""
    dati_list = sorted(dati_entita.dati_bilancio, key=lambda d: d.anno)
    dati_list = dati_list[-4:]  # Keep last 4 years

    # Company name in B1
    if dati_entita.nome:
        sheet.cell(1, 2).value = dati_entita.nome

    # Year in C2 (formulas auto-increment D2:F2)
    if dati_list:
        sheet.cell(2, 3).value = dati_list[0].anno

    # Fill SP and CE
    for idx, dati in enumerate(dati_list):
        col = COLONNE_ANNI.get(idx)
        if not col:
            continue

        # SP Attivo
        for row, attr in SP_ATTIVO_ROWS.items():
            sheet.cell(row, col).value = getattr(dati, attr, 0) or 0

        # SP Passivo
        for row, attr in SP_PASSIVO_ROWS.items():
            sheet.cell(row, col).value = getattr(dati, attr, 0) or 0

        # CE
        for row, attr in CE_ROWS.items():
            if attr == "_oneri_fin_netti":
                val = (getattr(dati, "proventi_finanziari", 0) or 0) - (
                    getattr(dati, "oneri_finanziari", 0) or 0
                )
            else:
                val = getattr(dati, attr, 0) or 0
            sheet.cell(row, col).value = val


def _compila_pf2(sheet, dati_entita: DatiEntita) -> None:
    """Fill PF2 sheet with CNDCEC sector selection."""
    settore = dati_entita.settore_cndcec
    if not settore:
        # Auto-detect from entity name
        nome_lower = dati_entita.nome.lower()
        for keyword, sector in SETTORE_CNDCEC_MAP.items():
            if keyword != "default" and keyword in nome_lower:
                settore = sector
                break
        else:
            settore = SETTORE_CNDCEC_MAP.get("default", "G")

    sheet.cell(22, 2).value = settore  # B22


def _aggrega_bilanci(entita_list: list[DatiEntita]) -> list[DatiBilancio]:
    """Sum balance sheet data across entities per year."""
    anni_data: dict[int, list[DatiBilancio]] = {}
    for entita in entita_list:
        for db in entita.dati_bilancio:
            anni_data.setdefault(db.anno, []).append(db)

    result = []
    for anno, bilanci in sorted(anni_data.items()):
        consolidato = DatiBilancio(anno=anno, denominazione="Gruppo Ciardiello")
        for f in dataclass_fields(DatiBilancio):
            if f.name in ("anno", "denominazione", "voci"):
                continue  # skip non-numeric fields
            val = sum(getattr(b, f.name, 0) or 0 for b in bilanci)
            setattr(consolidato, f.name, val)
        result.append(consolidato)

    return result[-4:]  # Last 4 years


def compila_template_consolidato(
    entita_list: list[DatiEntita],
    output_path: Optional[Path] = None,
) -> BytesIO:
    """Compila il template con dati consolidati di gruppo (somma di tutte le entita)."""
    bilanci_consolidati = _aggrega_bilanci(entita_list)

    gruppo = DatiEntita(
        nome="Gruppo Ciardiello",
        tipo="GRUPPO",
        dati_bilancio=bilanci_consolidati,
    )

    return compila_template_beta(gruppo, output_path=output_path)
