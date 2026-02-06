"""Modulo per compilare il template Excel del cliente con i dati estratti."""

from pathlib import Path
from io import BytesIO
from typing import Optional
from copy import copy

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from core.models import DatiBilancio, AnalisiCompleta, DatiDichiarazione, DatiINPS, DatiIRPEF
from config import OUTPUT_DIR


# Path del template pulito
TEMPLATE_PATH = Path(__file__).parent.parent / "templates" / "pianificazione_fiscale_template.xlsx"


# =============================================================================
# MAPPING CELLE - Foglio "Analisi di Bilancio"
# =============================================================================

# Colonne per gli anni (massimo 4 anni)
# Colonna C = primo anno, D = secondo anno, E = terzo, F = quarto
COLONNE_ANNI = {0: 3, 1: 4, 2: 5, 3: 6}  # indice_anno -> colonna Excel

# Mapping: riga -> (attributo DatiBilancio, descrizione)
MAPPING_STATO_PATRIMONIALE = {
    # ATTIVO
    3: ("immobilizzazioni", "Immobilizzazioni"),
    4: ("rimanenze", "Rimanenze"),
    5: ("crediti_verso_soci", "Crediti verso Soci"),
    6: ("crediti_entro", "Crediti Esigibili entro Es successivo"),
    7: ("crediti_oltre", "Crediti Esigibili oltre Es successivo"),
    8: ("liquidita", "Disponibilità Liquide"),
    9: ("ratei_risconti_attivo", "Ratei e Risconti Attivo"),
    # PASSIVO
    11: ("patrimonio_netto", "Patrimonio Netto"),
    12: ("tfr", "Trattamento di fine rapporto"),
    13: ("tfm", "Trattamento di fine mandato"),
    14: ("fondi_rischi", "Fondi Oneri e Rischi"),
    15: ("debiti_lungo", "Debiti a M/L"),
    16: ("debiti_breve", "Debiti a Breve"),
    17: ("ratei_risconti_passivo", "Ratei e Risconti Passivo"),
}

MAPPING_CONTO_ECONOMICO = {
    22: ("ricavi", "1) ricavi delle vendite e delle prestazioni"),
    23: (None, "1) ricavi prestazioni (secondo rigo)"),  # Spesso 0
    24: (None, "2) Variazioni rimanenze prodotti"),
    25: (None, "4) Incrementi immobilizzazioni"),
    26: (None, "Contributi in conto esercizio"),
    27: ("altri_ricavi", "altri ricavi"),
    # COSTI
    31: ("materie_prime", "6) materie prime"),
    32: ("servizi", "7) per servizi"),
    33: ("godimento_beni_terzi", "8) godimento beni terzi"),
    34: ("salari_stipendi", "a) salari e stipendi"),
    35: ("oneri_sociali", "b) oneri sociali"),
    36: (None, "c) TFR e altri"),
    37: (None, "Altri costi personale"),
    44: ("ammortamenti_immateriali", "a) ammort immateriali"),
    45: ("ammortamenti_materiali", "b) ammort materiali"),
    46: ("svalutazione_crediti", "d) Svalutazione crediti"),
    48: ("variazione_rimanenze", "11) Var rimanenze materie"),
    49: ("accantonamenti", "12) Accantonamenti rischi"),
    50: ("oneri_diversi", "14) oneri diversi gestione"),
    55: ("_oneri_fin_netti", "Totale proventi/oneri finanziari"),  # Calcolato
    57: (None, "Rettifiche valore"),
    65: (None, "imposte esercizi precedenti"),
    66: ("imposte", "imposte correnti"),
}


def _calcola_oneri_finanziari_netti(dati: DatiBilancio) -> float:
    """Calcola oneri finanziari netti (proventi - oneri, negativo se oneri > proventi)."""
    return dati.proventi_finanziari - dati.oneri_finanziari


def compila_foglio_bilancio(
    sheet: Worksheet,
    dati_multi_anno: list[DatiBilancio],
    denominazione: str = ""
) -> None:
    """
    Compila il foglio 'Analisi di Bilancio' con i dati estratti.
    
    Args:
        sheet: Foglio Excel da compilare
        dati_multi_anno: Lista di DatiBilancio ordinati per anno
        denominazione: Nome azienda da inserire in B1
    """
    # Ordina per anno
    dati_multi_anno = sorted(dati_multi_anno, key=lambda d: d.anno)
    
    # Inserisci denominazione
    if denominazione:
        sheet.cell(1, 2).value = denominazione
    
    # Inserisci intestazioni anni (riga 2)
    for idx, dati in enumerate(dati_multi_anno[:4]):  # Max 4 anni
        col = COLONNE_ANNI.get(idx)
        if col:
            sheet.cell(2, col).value = dati.anno
            sheet.cell(21, col).value = dati.anno  # Anche per CE
    
    # Compila Stato Patrimoniale
    for row, (attr, desc) in MAPPING_STATO_PATRIMONIALE.items():
        if attr is None:
            continue  # Campo non mappato
        
        for idx, dati in enumerate(dati_multi_anno[:4]):
            col = COLONNE_ANNI.get(idx)
            if col:
                valore = getattr(dati, attr, 0) or 0
                sheet.cell(row, col).value = valore
    
    # Compila Conto Economico
    for row, (attr, desc) in MAPPING_CONTO_ECONOMICO.items():
        if attr is None:
            continue
        
        for idx, dati in enumerate(dati_multi_anno[:4]):
            col = COLONNE_ANNI.get(idx)
            if col:
                # Gestione attributi speciali calcolati
                if attr == "_oneri_fin_netti":
                    valore = _calcola_oneri_finanziari_netti(dati)
                else:
                    valore = getattr(dati, attr, 0) or 0
                sheet.cell(row, col).value = valore


def compila_template_bilancio(
    analisi: AnalisiCompleta,
    output_path: Optional[Path] = None,
    template_path: Optional[Path] = None,
    dati_inps: Optional[DatiINPS] = None,
    dati_irpef: Optional[DatiIRPEF] = None
) -> BytesIO:
    """
    Compila il template Excel con i dati dell'analisi.
    
    Args:
        analisi: AnalisiCompleta contenente dati_bilancio
        output_path: Path opzionale per salvare il file
        template_path: Path opzionale per template custom
        dati_inps: Dati INPS opzionali per compilare il foglio previdenziale
        dati_irpef: Dati IRPEF opzionali per compilare il simulatore fiscale
        
    Returns:
        BytesIO con il file Excel compilato
    """
    template = template_path or TEMPLATE_PATH
    
    if not template.exists():
        raise FileNotFoundError(f"Template non trovato: {template}")
    
    # Carica template
    wb = load_workbook(template)
    
    # Compila foglio principale
    if "Analisi di Bilancio" in wb.sheetnames:
        sheet = wb["Analisi di Bilancio"]
        compila_foglio_bilancio(
            sheet, 
            analisi.dati_bilancio,
            analisi.denominazione
        )
    
    # Compila anche Pianificazione Fiscale (stessa struttura)
    if "Pianificazione Fiscale " in wb.sheetnames:
        sheet_pf = wb["Pianificazione Fiscale "]
        compila_foglio_bilancio(
            sheet_pf,
            analisi.dati_bilancio,
            analisi.denominazione
        )
    
    # Compila foglio INPS se dati forniti
    if dati_inps and "Inps_Art_Comm_Si_Pian" in wb.sheetnames:
        sheet_inps = wb["Inps_Art_Comm_Si_Pian"]
        compila_foglio_inps(sheet_inps, dati_inps=dati_inps)
    
    # Compila Simulatore IRPEF se dati forniti
    if dati_irpef and "Simulatore Irpef" in wb.sheetnames:
        sheet_irpef = wb["Simulatore Irpef"]
        compila_simulatore_irpef(sheet_irpef, dati_irpef=dati_irpef)
    
    # Salva in memoria
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    # Salva anche su file se richiesto
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(output.getvalue())
        output.seek(0)
    
    return output


# =============================================================================
# MAPPING PER FOGLI PREVIDENZIALI (futuro)
# =============================================================================

def compila_foglio_inps(
    sheet: Worksheet,
    dati_inps: Optional[DatiINPS] = None,
    reddito: float = 0,
    tipo_contribuente: str = "Artigiano",  # o "Commerciante"
    titolare: bool = True,
    eta_over_21: bool = True,
    anzianita_1995: bool = False,
    pensionato_over_65: bool = False,
    mesi: int = 12,
    acconti_versati: float = 0
) -> None:
    """
    Compila il foglio 'Inps_Art_Comm_Si_Pian' con i dati del contribuente.
    
    Args:
        sheet: Foglio Excel INPS
        dati_inps: Oggetto DatiINPS (se fornito, sovrascrive gli altri parametri)
        reddito: Reddito imponibile previdenziale
        tipo_contribuente: "Artigiano" o "Commerciante"
        titolare: True se titolare, False se collaboratore
        eta_over_21: True se età > 21 anni (per collaboratori)
        anzianita_1995: True se ha anzianità contributiva al 31/12/1995
        pensionato_over_65: True se > 65 anni e già pensionato INPS
        mesi: Numero mesi di attività nell'anno
        acconti_versati: Acconti già versati nell'anno
    """
    # Se passato DatiINPS, estrai i valori
    if dati_inps:
        tipo_contribuente = dati_inps.tipo_contribuente
        reddito = dati_inps.reddito_imponibile
        qualifica = dati_inps.qualifica
        anzianita_1995 = dati_inps.anzianita_1995 == "Sì"
        pensionato_over_65 = dati_inps.over_65_pensionato == "Sì"
        mesi = dati_inps.mesi_attivita
        acconti_versati = dati_inps.acconti_versati
    else:
        # Determina qualifica dai parametri legacy
        if titolare:
            qualifica = "Titolare"
        else:
            qualifica = "Collaboratore d'età > 21 anni" if eta_over_21 else "Collaboratore d'età < 21 anni"
    
    # Cella B2: Tipo contribuente
    sheet.cell(2, 2).value = tipo_contribuente
    
    # Cella B3: Reddito per acconti
    sheet.cell(3, 2).value = reddito
    
    # Cella B5: Titolare o Collaboratore
    sheet.cell(5, 2).value = qualifica
    
    # Cella B6: Anzianità 1995
    sheet.cell(6, 2).value = "Sì" if anzianita_1995 else "No"
    
    # Cella B7: Pensionato over 65
    sheet.cell(7, 2).value = "Sì" if pensionato_over_65 else "No"
    
    # Cella B8: Mesi
    sheet.cell(8, 2).value = mesi
    
    # Cella B10: Reddito per saldo (stesso valore)
    sheet.cell(10, 2).value = reddito
    
    # Cella B12: Acconti già versati
    sheet.cell(12, 2).value = acconti_versati


def compila_simulatore_irpef(
    sheet: Worksheet,
    dati_irpef: Optional[DatiIRPEF] = None,
    reddito_imponibile: float = 0,
    royalties: float = 0,
    num_figli: int = 0
) -> None:
    """
    Compila il foglio 'Simulatore Irpef' con i dati del contribuente.
    
    Il foglio calcola automaticamente:
    - IRPEF lorda per scaglioni
    - Detrazioni lavoro/reddito
    - Addizionali regionali e comunali
    - Trattamento integrativo
    - Aliquota reale
    
    Args:
        sheet: Foglio Excel Simulatore Irpef
        dati_irpef: Oggetto DatiIRPEF (se fornito, sovrascrive altri parametri)
        reddito_imponibile: Reddito complessivo imponibile
        royalties: Redditi da royalties (tassazione separata)
        num_figli: Numero figli a carico
    """
    # Se passato DatiIRPEF, estrai i valori
    if dati_irpef:
        reddito_imponibile = dati_irpef.reddito_imponibile
        royalties = dati_irpef.royalties
        num_figli = dati_irpef.num_figli
    
    # Cella F3: Reddito imponibile (INPUT principale)
    if reddito_imponibile > 0:
        sheet.cell(3, 6).value = reddito_imponibile  # F3
    
    # Cella C27: Royalties (INPUT opzionale)
    if royalties > 0:
        sheet.cell(27, 3).value = royalties  # C27
    
    # Cella G23: Numero figli (per detrazione figli)
    if num_figli > 0:
        sheet.cell(23, 7).value = num_figli  # G23


# =============================================================================
# UTILITY
# =============================================================================

def get_fogli_disponibili(template_path: Optional[Path] = None) -> list[str]:
    """Restituisce l'elenco dei fogli disponibili nel template."""
    template = template_path or TEMPLATE_PATH
    if not template.exists():
        return []
    
    wb = load_workbook(template, read_only=True)
    return wb.sheetnames


def verifica_template() -> dict:
    """Verifica che il template esista e sia valido."""
    result = {
        "exists": TEMPLATE_PATH.exists(),
        "path": str(TEMPLATE_PATH),
        "fogli": [],
        "errore": None
    }
    
    if result["exists"]:
        try:
            wb = load_workbook(TEMPLATE_PATH, read_only=True)
            result["fogli"] = wb.sheetnames
        except Exception as e:
            result["errore"] = str(e)
    
    return result


if __name__ == "__main__":
    # Test verifica template
    info = verifica_template()
    print(f"Template: {info['path']}")
    print(f"Esiste: {info['exists']}")
    if info["fogli"]:
        print(f"Fogli: {len(info['fogli'])}")
        for f in info["fogli"][:10]:
            print(f"  - {f}")
