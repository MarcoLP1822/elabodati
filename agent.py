"""Agente AI per analisi finanziaria."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv

# Carica variabili da .env
load_dotenv(Path(__file__).parent / ".env")

from anthropic import Anthropic

# Import diretto delle funzioni dal progetto
from parsers.classifier import classifica_documento, classifica_cartella, classifica_per_entita, rileva_tipo_entita, rileva_settore_cndcec
from analyzers.scenario_fiscale import genera_scenari
from reports.template_filler import compila_template_beta, compila_template_consolidato
from core.validation import valida_dati_bilancio, valida_output_excel
from core.models import DatiEntita, PianificazioneFiscaleResult
from parsers.bilancio_parser import BilancioParser
from parsers.dichiarazioni_parser import DichiarazioniParser
from parsers.contributivo_parser import ContributivoParser
from analyzers.bilancio import AnalizzatoreBilancio
from analyzers.previdenziale import AnalizzatorePrevidenziale
from reports.export import analisi_bilancio_to_excel, analisi_previdenziale_to_excel, save_excel
from core.models import DatiBilancio, DatiContributivi, DatiDichiarazione
from core.utils import format_euro, format_percentuale
from core.security import (
    validate_path, validate_folder_path, SecurityError, sanitize_error,
    validate_json_payload, BILANCIO_KEYS, CONTRIBUTIVI_KEYS,
)
from config import TIPO_DOCUMENTO, CATEGORIE_INDICI, OUTPUT_DIR, UPLOAD_DIR, AGENT_MAX_ITERATIONS, ENVIRONMENT

# Directory consentite per le operazioni su file
_ALLOWED_FILE_ROOTS = [UPLOAD_DIR, OUTPUT_DIR]
_ALLOWED_FOLDER_ROOTS = [UPLOAD_DIR]

# Configurazione
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
MODEL = "claude-haiku-4-5-20251001"  # Haiku 4.5 per costi ridotti

SYSTEM_PROMPT = """Sei un analista finanziario esperto. Hai accesso a strumenti per:
- Classificare documenti finanziari (bilanci, dichiarazioni redditi, estratti contributivi)
- Estrarre dati da PDF di bilanci, dichiarazioni, estratti contributivi
- Calcolare indici di bilancio (ROE, ROI, ROS, current ratio, debt/equity, DSCR, ecc.)
- Eseguire analisi previdenziali (gap, proiezione pensionistica, tasso di sostituzione)
- Generare report Excel

IMPORTANTE - Per analisi di bilancio:
- Usa `analisi_bilancio_completa` quando l'utente chiede di analizzare bilanci in una cartella.
  Questo tool fa tutto in automatico: trova i bilanci, estrae i dati, calcola gli indici e genera il report Excel.

Per analisi previdenziale:
1. Usa `estrai_dati_contributivi` per estrarre i dati dall'estratto contributivo
2. Usa `analisi_previdenziale` con i dati estratti

Rispondi sempre in italiano. Spiega i risultati in modo chiaro e comprensibile.
Quando presenti i risultati, commenta gli indici principali e segnala eventuali criticità."""


# ============================================================
# DEFINIZIONE TOOLS
# ============================================================

TOOLS = [
    {
        "name": "lista_analisi_disponibili",
        "description": "Elenca tutti i tipi di analisi e documenti supportati. Usa questo tool per capire cosa può fare il sistema.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "classifica_documento",
        "description": "Classifica un singolo documento finanziario (PDF o Excel). Riconosce automaticamente il tipo: bilancio, dichiarazione redditi, estratto contributivo, visura, ecc.",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Percorso assoluto al file da classificare",
                },
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "classifica_cartella",
        "description": "Classifica tutti i documenti PDF e Excel in una cartella. Restituisce tipo, anno e confidenza per ogni file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "folder_path": {
                    "type": "string",
                    "description": "Percorso assoluto alla cartella",
                },
            },
            "required": ["folder_path"],
        },
    },
    {
        "name": "estrai_dati_bilancio",
        "description": "Estrae i dati di Stato Patrimoniale e Conto Economico da un bilancio PDF. Restituisce ricavi, costi, attivo, passivo, patrimonio netto, EBITDA, utile/perdita.",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Percorso al file PDF del bilancio",
                },
                "anno": {
                    "type": "integer",
                    "description": "Anno di riferimento (opzionale, se non specificato viene estratto dal nome file)",
                },
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "estrai_dati_dichiarazione",
        "description": "Estrae dati da una dichiarazione dei redditi (RPF, RSC, IRAP). Restituisce reddito complessivo, imponibile, imposta, punteggio ISA.",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Percorso al file PDF della dichiarazione",
                },
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "estrai_dati_contributivi",
        "description": "Estrae dati dall'estratto conto contributivo. Restituisce contributi annuali, montante maturato, cassa previdenziale.",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Percorso al file PDF dell'estratto contributivo",
                },
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "calcola_indici_bilancio",
        "description": "Calcola tutti gli indici di bilancio (redditività, liquidità, indebitamento, crisi). Accetta i dati di bilancio in formato JSON e restituisce tutti gli indici calcolati con giudizio qualitativo.",
        "input_schema": {
            "type": "object",
            "properties": {
                "dati_bilancio_json": {
                    "type": "string",
                    "description": "JSON con i dati di bilancio (output di estrai_dati_bilancio). Può essere un singolo oggetto o una lista per analisi multi-anno.",
                },
            },
            "required": ["dati_bilancio_json"],
        },
    },
    {
        "name": "analisi_previdenziale",
        "description": "Esegue l'analisi previdenziale completa. Calcola gap previdenziale, proiezione pensionistica, tasso di sostituzione.",
        "input_schema": {
            "type": "object",
            "properties": {
                "dati_contributivi_json": {
                    "type": "string",
                    "description": "JSON con i dati contributivi (output di estrai_dati_contributivi)",
                },
                "eta_attuale": {
                    "type": "integer",
                    "description": "Età attuale del soggetto",
                    "default": 50,
                },
                "eta_pensione": {
                    "type": "integer",
                    "description": "Età prevista di pensionamento",
                    "default": 67,
                },
                "dichiarazioni_json": {
                    "type": "string",
                    "description": "JSON opzionale con le dichiarazioni redditi per calcolare il tasso di sostituzione",
                },
            },
            "required": ["dati_contributivi_json", "eta_attuale"],
        },
    },
    {
        "name": "genera_report",
        "description": "Genera un report Excel dall'analisi.",
        "input_schema": {
            "type": "object",
            "properties": {
                "analisi_json": {
                    "type": "string",
                    "description": "JSON con i risultati dell'analisi",
                },
                "tipo_analisi": {
                    "type": "string",
                    "description": "'bilancio' o 'previdenziale'",
                    "enum": ["bilancio", "previdenziale"],
                },
            },
            "required": ["analisi_json", "tipo_analisi"],
        },
    },
    {
        "name": "analisi_bilancio_completa",
        "description": "Esegue l'analisi di bilancio COMPLETA: trova tutti i bilanci nella cartella, estrae i dati, calcola gli indici e genera il report Excel. USA QUESTO TOOL quando l'utente chiede di analizzare una cartella di bilanci.",
        "input_schema": {
            "type": "object",
            "properties": {
                "folder_path": {
                    "type": "string",
                    "description": "Percorso alla cartella contenente i bilanci PDF",
                },
            },
            "required": ["folder_path"],
        },
    },
    {
        "name": "pianificazione_fiscale_completa",
        "description": "Esegue la pianificazione fiscale COMPLETA: classifica documenti, estrae dati, genera scenari di ottimizzazione fiscale, compila template Excel per ogni azienda + consolidato di gruppo. Usa questo tool quando l'utente chiede di analizzare i documenti per la pianificazione fiscale.",
        "input_schema": {
            "type": "object",
            "properties": {
                "folder_path": {
                    "type": "string",
                    "description": "Percorso alla cartella con i documenti (bilanci, dichiarazioni, estratti contributivi)",
                },
            },
            "required": ["folder_path"],
        },
    },
]


# ============================================================
# IMPLEMENTAZIONE TOOLS
# ============================================================

def tool_lista_analisi_disponibili() -> str:
    return json.dumps({
        "analisi_disponibili": [
            {
                "tipo": "bilancio",
                "descrizione": "Analisi di bilancio con indici di redditività, liquidità, indebitamento e indicatori di crisi",
                "documenti_necessari": ["bilancio depositato PDF", "situazione contabile PDF"],
                "indici_calcolati": CATEGORIE_INDICI,
            },
            {
                "tipo": "previdenziale",
                "descrizione": "Analisi previdenziale con gap, proiezione pensionistica e confronto casse",
                "documenti_necessari": ["estratto contributivo PDF", "dichiarazioni redditi PDF (opzionale)"],
            },
        ],
        "tipi_documento_supportati": TIPO_DOCUMENTO,
    }, ensure_ascii=False, indent=2)


def tool_classifica_documento(file_path: str) -> str:
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    result = classifica_documento(str(safe_path))
    result["tipo_descrizione"] = TIPO_DOCUMENTO.get(result["tipo"], result["tipo"])
    return json.dumps(result, ensure_ascii=False, indent=2)


def tool_classifica_cartella(folder_path: str) -> str:
    safe_folder = validate_folder_path(folder_path, _ALLOWED_FOLDER_ROOTS)
    risultati = classifica_cartella(str(safe_folder))
    for r in risultati:
        r["tipo_descrizione"] = TIPO_DOCUMENTO.get(r["tipo"], r["tipo"])
    return json.dumps(risultati, ensure_ascii=False, indent=2)


def tool_estrai_dati_bilancio(file_path: str, anno: int | None = None) -> str:
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    parser = BilancioParser()
    dati = parser.parse(str(safe_path))
    if anno:
        dati.anno = anno

    return json.dumps({
        "anno": dati.anno,
        "denominazione": dati.denominazione,
        "stato_patrimoniale": {
            "totale_attivo": dati.totale_attivo,
            "immobilizzazioni": dati.immobilizzazioni,
            "attivo_circolante": dati.attivo_circolante,
            "liquidita": dati.liquidita,
            "crediti": dati.crediti,
            "crediti_verso_soci": dati.crediti_verso_soci,
            "crediti_entro": dati.crediti_entro,
            "crediti_oltre": dati.crediti_oltre,
            "rimanenze": dati.rimanenze,
            "ratei_risconti_attivo": dati.ratei_risconti_attivo,
            "patrimonio_netto": dati.patrimonio_netto,
            "tfr": dati.tfr,
            "tfm": dati.tfm,
            "fondi_rischi": dati.fondi_rischi,
            "debiti": dati.debiti,
            "debiti_breve": dati.debiti_breve,
            "debiti_lungo": dati.debiti_lungo,
            "ratei_risconti_passivo": dati.ratei_risconti_passivo,
            "totale_passivo": dati.totale_passivo,
        },
        "conto_economico": {
            "ricavi": dati.ricavi,
            "valore_produzione": dati.valore_produzione,
            "costo_produzione": dati.costo_produzione,
            "ebitda": dati.ebitda,
            "oneri_finanziari": dati.oneri_finanziari,
            "risultato_ante_imposte": dati.risultato_ante_imposte,
            "imposte": dati.imposte,
            "utile_perdita": dati.utile_perdita,
        },
        "posizione_finanziaria_netta": dati.posizione_finanziaria_netta,
    }, ensure_ascii=False, indent=2)


def tool_estrai_dati_dichiarazione(file_path: str) -> str:
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    parser = DichiarazioniParser()
    dati = parser.parse(str(safe_path))

    return json.dumps({
        "tipo": dati.tipo,
        "anno_dichiarazione": dati.anno_dichiarazione,
        "anno_reddito": dati.anno_reddito,
        "reddito_complessivo": dati.reddito_complessivo,
        "reddito_imponibile": dati.reddito_imponibile,
        "imposta_netta": dati.imposta_netta,
        "reddito_impresa": dati.reddito_impresa,
        "reddito_lavoro_autonomo": dati.reddito_lavoro_autonomo,
        "reddito_partecipazione": dati.reddito_partecipazione,
        "volume_affari": dati.volume_affari,
        "punteggio_isa": dati.punteggio_isa,
    }, ensure_ascii=False, indent=2)


def tool_estrai_dati_contributivi(file_path: str) -> str:
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    parser = ContributivoParser()
    dati = parser.parse(str(safe_path))

    return json.dumps({
        "nome": dati.nome,
        "codice_fiscale": dati.codice_fiscale,
        "cassa": dati.cassa,
        "anni_contribuzione": dati.anni_contribuzione,
        "montante_maturato": dati.montante_maturato,
        "contributi_annuali": {str(k): v for k, v in sorted(dati.contributi_annuali.items())},
    }, ensure_ascii=False, indent=2)


def tool_calcola_indici_bilancio(dati_bilancio_json: str) -> str:
    raw = json.loads(dati_bilancio_json)

    if isinstance(raw, dict):
        raw = [raw]

    dati_list = []
    for r in raw:
        r = validate_json_payload(r, BILANCIO_KEYS)
        sp = r.get("stato_patrimoniale", r)
        if isinstance(sp, dict) and sp is not r:
            sp = validate_json_payload(sp, BILANCIO_KEYS)
        ce = r.get("conto_economico", r)
        if isinstance(ce, dict) and ce is not r:
            ce = validate_json_payload(ce, BILANCIO_KEYS)
        d = DatiBilancio(
            anno=r.get("anno", 0),
            denominazione=r.get("denominazione", ""),
            totale_attivo=sp.get("totale_attivo", 0),
            immobilizzazioni=sp.get("immobilizzazioni", 0),
            attivo_circolante=sp.get("attivo_circolante", 0),
            liquidita=sp.get("liquidita", 0),
            crediti=sp.get("crediti", 0),
            crediti_verso_soci=sp.get("crediti_verso_soci", 0),
            crediti_entro=sp.get("crediti_entro", 0),
            crediti_oltre=sp.get("crediti_oltre", 0),
            rimanenze=sp.get("rimanenze", 0),
            ratei_risconti_attivo=sp.get("ratei_risconti_attivo", 0),
            patrimonio_netto=sp.get("patrimonio_netto", 0),
            tfr=sp.get("tfr", 0),
            tfm=sp.get("tfm", 0),
            fondi_rischi=sp.get("fondi_rischi", 0),
            debiti=sp.get("debiti", 0),
            debiti_breve=sp.get("debiti_breve", 0),
            debiti_lungo=sp.get("debiti_lungo", 0),
            ratei_risconti_passivo=sp.get("ratei_risconti_passivo", 0),
            totale_passivo=sp.get("totale_passivo", 0),
            ricavi=ce.get("ricavi", 0),
            valore_produzione=ce.get("valore_produzione", 0),
            costo_produzione=ce.get("costo_produzione", 0),
            ebitda=ce.get("ebitda", 0),
            oneri_finanziari=ce.get("oneri_finanziari", 0),
            risultato_ante_imposte=ce.get("risultato_ante_imposte", 0),
            imposte=ce.get("imposte", 0),
            utile_perdita=ce.get("utile_perdita", 0),
            posizione_finanziaria_netta=r.get("posizione_finanziaria_netta", 0),
        )
        dati_list.append(d)

    analyzer = AnalizzatoreBilancio()
    analisi = analyzer.analizza(dati_list)

    risultato = []
    for i in analisi.indici:
        risultato.append({
            "nome": i.nome,
            "valore": i.valore,
            "valore_formattato": format_percentuale(i.valore) if i.valore and abs(i.valore) < 100 else format_euro(i.valore or 0),
            "categoria": i.categoria,
            "anno": i.anno,
            "giudizio": i.giudizio,
            "formula": i.nota,
        })

    return json.dumps(risultato, ensure_ascii=False, indent=2)


def tool_analisi_previdenziale(
    dati_contributivi_json: str,
    eta_attuale: int = 50,
    eta_pensione: int = 67,
    dichiarazioni_json: str | None = None,
) -> str:
    raw_contrib = json.loads(dati_contributivi_json)
    if isinstance(raw_contrib, dict):
        raw_contrib = [raw_contrib]

    dati_contrib = []
    for r in raw_contrib:
        r = validate_json_payload(r, CONTRIBUTIVI_KEYS)
        d = DatiContributivi(
            nome=r.get("nome", ""),
            codice_fiscale=r.get("codice_fiscale", ""),
            cassa=r.get("cassa", ""),
            montante_maturato=r.get("montante_maturato", 0),
            anni_contribuzione=r.get("anni_contribuzione", 0),
            contributi_annuali={int(k): v for k, v in r.get("contributi_annuali", {}).items()},
        )
        dati_contrib.append(d)

    dichiarazioni = None
    if dichiarazioni_json:
        raw_dich = json.loads(dichiarazioni_json)
        if isinstance(raw_dich, dict):
            raw_dich = [raw_dich]
        dichiarazioni = []
        for r in raw_dich:
            d = DatiDichiarazione(
                tipo=r.get("tipo", ""),
                anno_reddito=r.get("anno_reddito", 0),
                reddito_complessivo=r.get("reddito_complessivo", 0),
            )
            dichiarazioni.append(d)

    analyzer = AnalizzatorePrevidenziale()
    result = analyzer.analizza(dati_contrib, dichiarazioni, eta_attuale, eta_pensione)

    return json.dumps({
        "nome": result.nome,
        "eta_attuale": result.eta_attuale,
        "eta_pensione": result.eta_pensione,
        "anni_mancanti": result.anni_mancanti,
        "montante_attuale": result.montante_attuale,
        "montante_stimato_pensione": result.montante_stimato_pensione,
        "pensione_annua_stimata": result.pensione_annua_stimata,
        "pensione_mensile_stimata": result.pensione_mensile_stimata,
        "ultimo_reddito": result.ultimo_reddito,
        "tasso_sostituzione": result.tasso_sostituzione,
        "tasso_sostituzione_pct": format_percentuale(result.tasso_sostituzione),
        "gap_previdenziale_mensile": result.gap_previdenziale_mensile,
        "dettaglio_casse": [
            {"cassa": c.cassa, "montante": c.montante_maturato, "anni": c.anni_contribuzione}
            for c in result.dettaglio_casse
        ],
    }, ensure_ascii=False, indent=2)


def tool_genera_report(analisi_json: str, tipo_analisi: str) -> str:
    raw = json.loads(analisi_json)

    if tipo_analisi == "bilancio":
        dati_list = []
        for r in raw if isinstance(raw, list) else [raw]:
            sp = r.get("stato_patrimoniale", r)
            ce = r.get("conto_economico", r)
            d = DatiBilancio(
                anno=r.get("anno", 0),
                denominazione=r.get("denominazione", ""),
                totale_attivo=sp.get("totale_attivo", 0),
                immobilizzazioni=sp.get("immobilizzazioni", 0),
                attivo_circolante=sp.get("attivo_circolante", 0),
                liquidita=sp.get("liquidita", 0),
                crediti=sp.get("crediti", 0),
                crediti_verso_soci=sp.get("crediti_verso_soci", 0),
                crediti_entro=sp.get("crediti_entro", 0),
                crediti_oltre=sp.get("crediti_oltre", 0),
                rimanenze=sp.get("rimanenze", 0),
                ratei_risconti_attivo=sp.get("ratei_risconti_attivo", 0),
                patrimonio_netto=sp.get("patrimonio_netto", 0),
                tfr=sp.get("tfr", 0),
                tfm=sp.get("tfm", 0),
                fondi_rischi=sp.get("fondi_rischi", 0),
                debiti=sp.get("debiti", 0),
                debiti_breve=sp.get("debiti_breve", 0),
                debiti_lungo=sp.get("debiti_lungo", 0),
                ratei_risconti_passivo=sp.get("ratei_risconti_passivo", 0),
                totale_passivo=sp.get("totale_passivo", 0),
                ricavi=ce.get("ricavi", 0),
                valore_produzione=ce.get("valore_produzione", 0),
                costo_produzione=ce.get("costo_produzione", 0),
                ebitda=ce.get("ebitda", 0),
                oneri_finanziari=ce.get("oneri_finanziari", 0),
                risultato_ante_imposte=ce.get("risultato_ante_imposte", 0),
                imposte=ce.get("imposte", 0),
                utile_perdita=ce.get("utile_perdita", 0),
                posizione_finanziaria_netta=r.get("posizione_finanziaria_netta", 0),
            )
            dati_list.append(d)

        analyzer = AnalizzatoreBilancio()
        analisi_obj = analyzer.analizza(dati_list)
        excel = analisi_bilancio_to_excel(analisi_obj)
        path = save_excel(excel, "report_bilancio.xlsx")

    elif tipo_analisi == "previdenziale":
        from core.models import AnalisiPrevidenziale as AP
        ap = AP(
            nome=raw.get("nome", ""),
            eta_attuale=raw.get("eta_attuale", 0),
            eta_pensione=raw.get("eta_pensione", 67),
            anni_mancanti=raw.get("anni_mancanti", 0),
            montante_attuale=raw.get("montante_attuale", 0),
            montante_stimato_pensione=raw.get("montante_stimato_pensione", 0),
            pensione_annua_stimata=raw.get("pensione_annua_stimata", 0),
            pensione_mensile_stimata=raw.get("pensione_mensile_stimata", 0),
            ultimo_reddito=raw.get("ultimo_reddito", 0),
            tasso_sostituzione=raw.get("tasso_sostituzione", 0),
            gap_previdenziale_mensile=raw.get("gap_previdenziale_mensile", 0),
        )
        excel = analisi_previdenziale_to_excel(ap)
        path = save_excel(excel, "report_previdenziale.xlsx")
    else:
        return json.dumps({"errore": f"Tipo analisi '{tipo_analisi}' non supportato."})

    return json.dumps({
        "successo": True,
        "file": str(path),
    }, ensure_ascii=False)


def tool_analisi_bilancio_completa(folder_path: str) -> str:
    """Analisi completa: trova bilanci, estrae dati, calcola indici, genera report."""
    from pathlib import Path
    safe_folder = validate_folder_path(folder_path, _ALLOWED_FOLDER_ROOTS)
    folder = safe_folder
    
    # Trova i bilanci nella cartella (priorità: bilancio depositato > situazione contabile)
    bilanci_depositati = []
    situazioni_contabili = []
    
    for f in folder.iterdir():
        if f.suffix.lower() in ('.pdf', '.xlsx', '.xls'):
            fname = f.stem.lower()
            if 'bilancio' in fname and 'situazione' not in fname:
                bilanci_depositati.append(f)
            elif 'situazione contabile' in fname or 'situazione_contabile' in fname:
                situazioni_contabili.append(f)
    
    if not bilanci_depositati and not situazioni_contabili:
        return json.dumps({"errore": f"Nessun bilancio trovato in '{folder_path}'"})
    
    # Estrai dati da ogni bilancio
    parser = BilancioParser()
    dati_per_anno = {}  # anno -> (dati, priorita, filename)
    errori = []
    
    # Prima i bilanci depositati (priorità alta = 1)
    for file in bilanci_depositati:
        try:
            dati = parser.parse(file)
            anno = dati.anno
            # Tieni il bilancio con più dati per ogni anno
            if anno not in dati_per_anno or dati.totale_attivo > dati_per_anno[anno][0].totale_attivo:
                dati_per_anno[anno] = (dati, 1, file.name)
        except Exception as e:
            errori.append(f"{file.name}: {sanitize_error(e, environment=ENVIRONMENT)}")
    
    # Poi le situazioni contabili (priorità bassa = 2)
    for file in situazioni_contabili:
        try:
            dati = parser.parse(file)
            anno = dati.anno
            # Solo se non abbiamo già un bilancio depositato per quell'anno
            if anno not in dati_per_anno:
                dati_per_anno[anno] = (dati, 2, file.name)
            elif dati_per_anno[anno][1] == 2 and dati.totale_attivo > dati_per_anno[anno][0].totale_attivo:
                dati_per_anno[anno] = (dati, 2, file.name)
        except Exception as e:
            errori.append(f"{file.name}: {sanitize_error(e, environment=ENVIRONMENT)}")
    
    if not dati_per_anno:
        return json.dumps({"errore": "Impossibile estrarre dati dai bilanci", "dettagli": errori})
    
    # Ordina per anno e crea la lista
    dati_list = [dati for dati, _, _ in sorted(dati_per_anno.values(), key=lambda x: x[0].anno)]
    files_usati = [fname for _, _, fname in sorted(dati_per_anno.values(), key=lambda x: x[0].anno)]
    
    # Analizza
    analyzer = AnalizzatoreBilancio()
    analisi = analyzer.analizza(dati_list)
    
    # Genera report
    excel = analisi_bilancio_to_excel(analisi)
    path = save_excel(excel, "report_bilancio.xlsx")
    
    # Prepara riepilogo
    riepilogo = {
        "successo": True,
        "bilanci_analizzati": len(dati_list),
        "anni": [d.anno for d in dati_list],
        "files_analizzati": files_usati,
        "file_report": str(path),
        "riepilogo_dati": [],
        "indici_principali": [],
    }
    
    # Aggiungi riepilogo per anno
    for d in dati_list:
        riepilogo["riepilogo_dati"].append({
            "anno": d.anno,
            "ricavi": format_euro(d.ricavi),
            "ebitda": format_euro(d.ebitda),
            "utile_perdita": format_euro(d.utile_perdita),
            "patrimonio_netto": format_euro(d.patrimonio_netto),
            "totale_attivo": format_euro(d.totale_attivo),
        })
    
    # Aggiungi indici principali dell'ultimo anno
    ultimo_anno = max(d.anno for d in dati_list)
    indici_chiave = ["ROE", "ROI", "current_ratio", "debt_equity", "dscr"]
    for i in analisi.indici:
        if i.anno == ultimo_anno and i.nome in indici_chiave:
            riepilogo["indici_principali"].append({
                "nome": i.nome,
                "valore": round(i.valore, 4) if i.valore else None,
                "giudizio": i.giudizio,
            })
    
    if errori:
        riepilogo["avvisi"] = errori
    
    return json.dumps(riepilogo, ensure_ascii=False, indent=2)


def tool_pianificazione_fiscale_completa(folder_path: str) -> str:
    """Pianificazione fiscale completa: classifica, estrae, genera scenari, compila template."""
    safe_folder = validate_folder_path(folder_path, _ALLOWED_FOLDER_ROOTS)
    errori: list[str] = []
    warnings: list[str] = []

    # 1. CLASSIFY: classifica tutti i documenti nella cartella
    classificazione = classifica_cartella(str(safe_folder))
    if not classificazione:
        return json.dumps({"errore": f"Nessun documento trovato in '{folder_path}'"})

    # 2. GROUP: raggruppa per entita
    gruppi = classifica_per_entita(classificazione)

    # 3-4. PARSE per entity + BUILD DatiEntita
    entita_list: list[DatiEntita] = []

    for nome_entita, docs in gruppi.items():
        if nome_entita == "non_classificati":
            continue

        tipo = rileva_tipo_entita(nome_entita)
        settore = rileva_settore_cndcec(nome_entita)

        bilanci_per_anno: dict[int, tuple[DatiBilancio, int, str]] = {}
        dichiarazioni: list[DatiDichiarazione] = []
        contributivi: DatiContributivi | None = None

        for doc in docs:
            file_path = safe_folder / doc["file"]
            tipo_doc = doc["tipo"]

            try:
                if tipo_doc in ("bilancio", "situazione_contabile"):
                    # Parse bilancio
                    parser = BilancioParser()
                    dati = parser.parse(file_path)
                    anno = dati.anno
                    priorita = 1 if tipo_doc == "bilancio" else 2

                    # Deduplication: keep one per anno, prefer bilancio over situazione_contabile
                    if anno not in bilanci_per_anno:
                        bilanci_per_anno[anno] = (dati, priorita, doc["file"])
                    elif priorita < bilanci_per_anno[anno][1]:
                        bilanci_per_anno[anno] = (dati, priorita, doc["file"])
                    elif (priorita == bilanci_per_anno[anno][1]
                          and dati.totale_attivo > bilanci_per_anno[anno][0].totale_attivo):
                        bilanci_per_anno[anno] = (dati, priorita, doc["file"])

                elif tipo_doc in ("rpf", "rsc", "irap"):
                    # Parse dichiarazione
                    parser_dich = DichiarazioniParser()
                    dati_dich = parser_dich.parse(file_path)
                    dichiarazioni.append(dati_dich)

                elif tipo_doc == "contributivo":
                    # Parse contributivo
                    parser_contr = ContributivoParser()
                    contributivi = parser_contr.parse(file_path)

                # Other types: skip (out of scope)

            except Exception as e:
                errori.append(f"{doc['file']}: {sanitize_error(e, environment=ENVIRONMENT)}")

        # Build sorted bilanci list
        bilanci = [dati for dati, _, _ in sorted(bilanci_per_anno.values(), key=lambda x: x[0].anno)]

        # 5. VALIDATE bilanci
        for bil in bilanci:
            warnings.extend(valida_dati_bilancio(bil))

        # 6. SCENARIOS
        scenari = []
        if bilanci:
            try:
                scenari = genera_scenari(bilanci, dichiarazioni, tipo)
            except Exception as e:
                errori.append(f"{nome_entita} scenari: {sanitize_error(e, environment=ENVIRONMENT)}")

        entita = DatiEntita(
            nome=nome_entita,
            tipo=tipo,
            settore_cndcec=settore,
            dati_bilancio=bilanci,
            dati_dichiarazioni=dichiarazioni,
            dati_contributivi=contributivi,
            scenari=scenari,
        )
        entita_list.append(entita)

    if not entita_list:
        return json.dumps({
            "errore": "Nessuna entita riconosciuta dai documenti",
            "errori": errori,
        }, ensure_ascii=False, indent=2)

    # 7. FILL: compila template per ogni entita
    file_generati: list[str] = []
    for entita in entita_list:
        if not entita.dati_bilancio:
            continue
        nome_sanitized = entita.nome.lower().replace(" ", "_")
        output_path = OUTPUT_DIR / f"pianificazione_{nome_sanitized}.xlsx"
        try:
            compila_template_beta(entita, output_path=output_path)
            file_generati.append(str(output_path))
        except Exception as e:
            errori.append(f"Template {entita.nome}: {sanitize_error(e, environment=ENVIRONMENT)}")

    # 8. CONSOLIDATE
    entita_con_bilanci = [e for e in entita_list if e.dati_bilancio]
    if len(entita_con_bilanci) > 1:
        output_consolidato = OUTPUT_DIR / "pianificazione_consolidato.xlsx"
        try:
            compila_template_consolidato(entita_con_bilanci, output_path=output_consolidato)
            file_generati.append(str(output_consolidato))
        except Exception as e:
            errori.append(f"Consolidato: {sanitize_error(e, environment=ENVIRONMENT)}")

    # 9. SUMMARIZE
    scenari_per_entita = {}
    for entita in entita_list:
        if entita.scenari:
            scenari_per_entita[entita.nome] = [s.nome for s in entita.scenari]

    riepilogo = {
        "successo": True,
        "entita_analizzate": len(entita_list),
        "file_generati": file_generati,
        "scenari_per_entita": scenari_per_entita,
        "warnings": warnings,
        "errori": errori,
    }

    return json.dumps(riepilogo, ensure_ascii=False, indent=2)


# Dispatcher
TOOL_FUNCTIONS = {
    "lista_analisi_disponibili": lambda **_: tool_lista_analisi_disponibili(),
    "classifica_documento": lambda file_path, **_: tool_classifica_documento(file_path),
    "classifica_cartella": lambda folder_path, **_: tool_classifica_cartella(folder_path),
    "estrai_dati_bilancio": lambda file_path, anno=None, **_: tool_estrai_dati_bilancio(file_path, anno),
    "estrai_dati_dichiarazione": lambda file_path, **_: tool_estrai_dati_dichiarazione(file_path),
    "estrai_dati_contributivi": lambda file_path, **_: tool_estrai_dati_contributivi(file_path),
    "calcola_indici_bilancio": lambda dati_bilancio_json, **_: tool_calcola_indici_bilancio(dati_bilancio_json),
    "analisi_previdenziale": lambda dati_contributivi_json, eta_attuale=50, eta_pensione=67, dichiarazioni_json=None, **_: tool_analisi_previdenziale(dati_contributivi_json, eta_attuale, eta_pensione, dichiarazioni_json),
    "genera_report": lambda analisi_json, tipo_analisi, **_: tool_genera_report(analisi_json, tipo_analisi),
    "analisi_bilancio_completa": lambda folder_path, **_: tool_analisi_bilancio_completa(folder_path),
    "pianificazione_fiscale_completa": lambda folder_path, **_: tool_pianificazione_fiscale_completa(folder_path),
}


# ============================================================
# AGENTE
# ============================================================

class FinancialAgent:
    """Agente che usa Claude per analisi finanziaria."""

    def __init__(self):
        self.client = Anthropic(api_key=ANTHROPIC_API_KEY)
        self.messages: list[dict] = []

    def call_tool(self, tool_name: str, tool_input: dict) -> str:
        """Chiama un tool e restituisce il risultato."""
        if tool_name not in TOOL_FUNCTIONS:
            return json.dumps({"errore": f"Tool '{tool_name}' non trovato"})
        
        try:
            return TOOL_FUNCTIONS[tool_name](**tool_input)
        except Exception as e:
            return json.dumps({"errore": sanitize_error(e, environment=ENVIRONMENT)})

    def chat(self, user_message: str) -> str:
        """Invia un messaggio e gestisce il loop di tool calls."""
        self.messages.append({"role": "user", "content": user_message})

        for _iteration in range(AGENT_MAX_ITERATIONS):
            response = self.client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=self.messages,
            )

            assistant_content = []
            tool_calls = []

            for block in response.content:
                if block.type == "text":
                    assistant_content.append({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    assistant_content.append({
                        "type": "tool_use",
                        "id": block.id,
                        "name": block.name,
                        "input": block.input,
                    })
                    tool_calls.append(block)

            self.messages.append({"role": "assistant", "content": assistant_content})

            if not tool_calls:
                return self._extract_text(response.content)

            tool_results = []
            for tool_call in tool_calls:
                print(f"  → Eseguo {tool_call.name}...")
                result = self.call_tool(tool_call.name, tool_call.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_call.id,
                    "content": result,
                })

            self.messages.append({"role": "user", "content": tool_results})

        # Raggiunto il limite di iterazioni
        return ("Ho raggiunto il limite di operazioni per questa richiesta. "
                "Prova a riformulare in modo più specifico.")

    def _extract_text(self, content) -> str:
        texts = []
        for block in content:
            if hasattr(block, "text"):
                texts.append(block.text)
        return "\n".join(texts)


def main():
    """Loop principale dell'agente."""
    print("=" * 60)
    print("  AGENTE ANALISI FINANZIARIA")
    print("=" * 60)

    if not ANTHROPIC_API_KEY:
        print("❌ Errore: imposta ANTHROPIC_API_KEY nel file .env")
        return

    agent = FinancialAgent()

    print(f"\n✓ Agente inizializzato. {len(TOOLS)} tool disponibili.")
    print("\nComandi speciali:")
    print("  /quit  - Esci")
    print("  /reset - Azzera la conversazione")
    print("  /tools - Mostra i tool disponibili")
    print("-" * 60)

    while True:
        try:
            user_input = input("\n👤 Tu: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nArrivederci!")
            break

        if not user_input:
            continue

        if user_input.lower() == "/quit":
            print("Arrivederci!")
            break

        if user_input.lower() == "/reset":
            agent.messages = []
            print("✓ Conversazione azzerata.")
            continue

        if user_input.lower() == "/tools":
            print("\nTool disponibili:")
            for t in TOOLS:
                print(f"  • {t['name']}: {t['description'][:60]}...")
            continue

        print("\n🤖 Agente: ", end="", flush=True)
        try:
            response = agent.chat(user_input)
            print(response)
        except Exception as e:
            print(f"❌ Errore: {e}")


if __name__ == "__main__":
    main()
