"""Modelli dati condivisi tra tutti i moduli."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class VoceBilancio:
    """Singola voce di bilancio (SP o CE)."""
    codice: str
    descrizione: str
    valore: float
    anno: int
    sezione: str  # "attivo", "passivo", "costi", "ricavi"


@dataclass
class DatiBilancio:
    """Dati estratti da un bilancio completo."""
    anno: int
    denominazione: str = ""
    # Stato Patrimoniale - Attivo
    immobilizzazioni: float = 0.0
    attivo_circolante: float = 0.0
    liquidita: float = 0.0
    crediti: float = 0.0
    crediti_verso_soci: float = 0.0  # Crediti verso Soci per Versamenti Ancora Dovuti
    crediti_entro: float = 0.0  # Crediti Esigibili entro Es successivo
    crediti_oltre: float = 0.0  # Crediti Esigibili oltre Es successivo
    rimanenze: float = 0.0
    ratei_risconti_attivo: float = 0.0  # Ratei e Risconti Attivo
    totale_attivo: float = 0.0
    # Stato Patrimoniale - Passivo
    patrimonio_netto: float = 0.0
    capitale_sociale: float = 0.0
    debiti: float = 0.0
    debiti_breve: float = 0.0
    debiti_lungo: float = 0.0
    tfr: float = 0.0
    tfm: float = 0.0  # Trattamento Fine Mandato
    fondi_rischi: float = 0.0  # Fondi per Rischi e Oneri
    ratei_risconti_passivo: float = 0.0  # Ratei e Risconti Passivo
    totale_passivo: float = 0.0
    # Conto Economico - Ricavi
    ricavi: float = 0.0
    altri_ricavi: float = 0.0
    valore_produzione: float = 0.0
    # Conto Economico - Costi
    costi_produzione: float = 0.0
    costo_produzione: float = 0.0
    materie_prime: float = 0.0
    servizi: float = 0.0
    godimento_beni_terzi: float = 0.0
    costo_personale: float = 0.0
    salari_stipendi: float = 0.0
    oneri_sociali: float = 0.0
    ammortamenti: float = 0.0
    ammortamenti_immateriali: float = 0.0
    ammortamenti_materiali: float = 0.0
    svalutazione_crediti: float = 0.0
    variazione_rimanenze: float = 0.0
    accantonamenti: float = 0.0
    oneri_diversi: float = 0.0
    # Conto Economico - Risultati
    differenza_ab: float = 0.0  # A - B
    proventi_finanziari: float = 0.0
    oneri_finanziari: float = 0.0
    risultato_ante_imposte: float = 0.0
    imposte: float = 0.0
    utile_perdita: float = 0.0
    # Voci derivate
    ebitda: float = 0.0
    posizione_finanziaria_netta: float = 0.0
    # Voci raw per flessibilita
    voci: list[VoceBilancio] = field(default_factory=list)


@dataclass
class IndiciResult:
    """Risultato del calcolo di un indice."""
    nome: str
    valore: Optional[float]
    categoria: str  # redditivita, liquidita, indebitamento, crisi
    anno: int
    benchmark: Optional[float] = None
    giudizio: str = ""  # "positivo", "neutro", "negativo", "critico"
    nota: str = ""


@dataclass
class AnalisiCompleta:
    """Risultato completo di un'analisi di bilancio multi-anno."""
    denominazione: str
    anni: list[int] = field(default_factory=list)
    dati_bilancio: list[DatiBilancio] = field(default_factory=list)
    indici: list[IndiciResult] = field(default_factory=list)


@dataclass
class DatiContributivi:
    """Dati estratti dall'estratto contributivo."""
    nome: str = ""
    codice_fiscale: str = ""
    cassa: str = ""  # INPS, ENPAF, ecc.
    contributi_annuali: dict[int, float] = field(default_factory=dict)  # anno -> importo
    settimane_annuali: dict[int, int] = field(default_factory=dict)  # anno -> settimane
    montante_maturato: float = 0.0
    anni_contribuzione: int = 0


@dataclass
class AnalisiPrevidenziale:
    """Risultato analisi previdenziale."""
    nome: str = ""
    eta_attuale: int = 0
    eta_pensione: int = 67
    anni_mancanti: int = 0
    montante_attuale: float = 0.0
    montante_stimato_pensione: float = 0.0
    pensione_annua_stimata: float = 0.0
    pensione_mensile_stimata: float = 0.0
    ultimo_reddito: float = 0.0
    tasso_sostituzione: float = 0.0  # pensione / ultimo reddito
    gap_previdenziale_mensile: float = 0.0
    dettaglio_casse: list[DatiContributivi] = field(default_factory=list)


@dataclass
class DatiDichiarazione:
    """Dati estratti da una dichiarazione dei redditi (RPF/RSC)."""
    tipo: str = ""  # "RPF", "RSC", "IRAP"
    anno_dichiarazione: int = 0
    anno_reddito: int = 0
    reddito_complessivo: float = 0.0
    reddito_imponibile: float = 0.0
    imposta_netta: float = 0.0
    reddito_impresa: float = 0.0
    reddito_lavoro_autonomo: float = 0.0
    reddito_partecipazione: float = 0.0
    volume_affari: float = 0.0
    punteggio_isa: Optional[float] = None


@dataclass
class DatiINPS:
    """Parametri per il calcolo contributi INPS artigiani/commercianti."""
    tipo_contribuente: str = "Artigiano"  # "Artigiano" o "Commerciante"
    reddito_imponibile: float = 0.0  # Reddito per calcolo contributi
    qualifica: str = "Titolare"  # "Titolare", "Collaboratore d'età > 21 anni", "Collaboratore d'età < 21 anni"
    anzianita_1995: str = "No"  # Anzianità contributiva al 31/12/1995: "Sì" o "No"
    over_65_pensionato: str = "No"  # Over 65 già pensionato INPS: "Sì" o "No"
    mesi_attivita: int = 12  # Mesi di attività nell'anno (1-12)
    acconti_versati: float = 0.0  # Acconti già versati


@dataclass
class DatiIRPEF:
    """Parametri per il Simulatore IRPEF."""
    reddito_imponibile: float = 0.0  # Reddito complessivo imponibile
    royalties: float = 0.0  # Redditi da royalties/diritti d'autore (tassazione separata)
    num_figli: int = 0  # Numero figli a carico per detrazioni


@dataclass
class ScenarioFiscale:
    """Scenario di ottimizzazione fiscale con leve e risultati stimati."""
    nome: str
    descrizione: str
    compenso_amministratore: float = 0.0
    dividendi: float = 0.0
    tfm_annuale: float = 0.0
    costi_deducibili_extra: float = 0.0
    irpef_stimata: float = 0.0
    ires_stimata: float = 0.0
    irap_stimata: float = 0.0
    inps_stimata: float = 0.0
    carico_fiscale_totale: float = 0.0
    risparmio_vs_base: float = 0.0


@dataclass
class DatiEntita:
    """Dati aggregati di una singola entita (societa o persona fisica)."""
    nome: str
    tipo: str  # "SRL", "SAS", "PF"
    settore_cndcec: str = ""  # "A"-"S"
    dati_bilancio: list[DatiBilancio] = field(default_factory=list)
    dati_dichiarazioni: list[DatiDichiarazione] = field(default_factory=list)
    dati_contributivi: Optional[DatiContributivi] = None
    scenari: list[ScenarioFiscale] = field(default_factory=list)


@dataclass
class PianificazioneFiscaleResult:
    """Risultato completo della pianificazione fiscale autonoma."""
    entita: list[DatiEntita] = field(default_factory=list)
    file_output: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
