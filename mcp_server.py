"""MCP Server per esporre le funzionalita di analisi finanziaria ad agenti AI."""

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from parsers.classifier import classifica_documento, classifica_cartella
from parsers.bilancio_parser import BilancioParser
from parsers.dichiarazioni_parser import DichiarazioniParser
from parsers.contributivo_parser import ContributivoParser
from parsers.excel_parser import ExcelParser
from analyzers.bilancio import AnalizzatoreBilancio, calcola_indici
from analyzers.previdenziale import AnalizzatorePrevidenziale
from reports.export import analisi_bilancio_to_excel, analisi_previdenziale_to_excel, save_excel
from core.models import DatiBilancio
from core.utils import format_euro, format_percentuale
from core.security import (
    validate_path, validate_folder_path, SecurityError,
    validate_json_payload, sanitize_error,
    BILANCIO_KEYS, CONTRIBUTIVI_KEYS,
)
from config import TIPO_DOCUMENTO, CATEGORIE_INDICI, UPLOAD_DIR, OUTPUT_DIR, ENVIRONMENT

# Directory consentite per le operazioni su file
_ALLOWED_FILE_ROOTS = [UPLOAD_DIR, OUTPUT_DIR]
_ALLOWED_FOLDER_ROOTS = [UPLOAD_DIR]

mcp = FastMCP(
    "Analisi Finanziaria",
    instructions="Tool per analisi di bilancio e analisi previdenziale. "
    "Supporta estrazione dati da PDF di bilanci, dichiarazioni dei redditi, "
    "estratti contributivi. Calcola indici di redditivita, liquidita, "
    "indebitamento, indicatori di crisi, gap previdenziale e proiezioni pensionistiche.",
)


@mcp.tool()
def lista_analisi_disponibili() -> str:
    """Elenca tutti i tipi di analisi e documenti supportati dal tool.

    Usa questo tool per capire cosa puo fare il sistema prima di iniziare.
    """
    return json.dumps({
        "analisi_disponibili": [
            {
                "tipo": "bilancio",
                "descrizione": "Analisi di bilancio con indici di redditivita, liquidita, indebitamento e indicatori di crisi",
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


@mcp.tool()
def classifica_documento_tool(file_path: str) -> str:
    """Classifica un singolo documento finanziario (PDF o Excel).

    Riconosce automaticamente il tipo: bilancio, dichiarazione redditi,
    estratto contributivo, visura, ecc.

    Args:
        file_path: Percorso assoluto al file da classificare.
    """
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    try:
        result = classifica_documento(str(safe_path))
    except SecurityError:
        raise
    except Exception as e:
        return json.dumps({"errore": sanitize_error(e, environment=ENVIRONMENT)})
    result["tipo_descrizione"] = TIPO_DOCUMENTO.get(result["tipo"], result["tipo"])
    return json.dumps(result, ensure_ascii=False, indent=2)


@mcp.tool()
def classifica_cartella_tool(folder_path: str) -> str:
    """Classifica tutti i documenti PDF e Excel in una cartella.

    Restituisce tipo, anno e confidenza per ogni file.

    Args:
        folder_path: Percorso assoluto alla cartella.
    """
    safe_folder = validate_folder_path(folder_path, _ALLOWED_FOLDER_ROOTS)
    risultati = classifica_cartella(str(safe_folder))
    for r in risultati:
        r["tipo_descrizione"] = TIPO_DOCUMENTO.get(r["tipo"], r["tipo"])
    return json.dumps(risultati, ensure_ascii=False, indent=2)


@mcp.tool()
def estrai_dati_bilancio(file_path: str, anno: int | None = None) -> str:
    """Estrae i dati di Stato Patrimoniale e Conto Economico da un bilancio PDF.

    Restituisce tutte le voci principali: ricavi, costi, attivo, passivo,
    patrimonio netto, EBITDA, utile/perdita.

    Args:
        file_path: Percorso al file PDF del bilancio.
        anno: Anno di riferimento (se non specificato, viene estratto dal nome file).
    """
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    try:
        parser = BilancioParser()
        dati = parser.parse(str(safe_path))
    except SecurityError:
        raise
    except Exception as e:
        return json.dumps({"errore": sanitize_error(e, environment=ENVIRONMENT)})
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


@mcp.tool()
def estrai_dati_dichiarazione(file_path: str) -> str:
    """Estrae dati da una dichiarazione dei redditi (RPF, RSC, IRAP).

    Restituisce reddito complessivo, imponibile, imposta, punteggio ISA.

    Args:
        file_path: Percorso al file PDF della dichiarazione.
    """
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    try:
        parser = DichiarazioniParser()
        dati = parser.parse(str(safe_path))
    except SecurityError:
        raise
    except Exception as e:
        return json.dumps({"errore": sanitize_error(e, environment=ENVIRONMENT)})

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


@mcp.tool()
def estrai_dati_contributivi(file_path: str) -> str:
    """Estrae dati dall'estratto conto contributivo.

    Restituisce contributi annuali, montante maturato, cassa previdenziale.

    Args:
        file_path: Percorso al file PDF dell'estratto contributivo.
    """
    safe_path = validate_path(file_path, _ALLOWED_FILE_ROOTS)
    try:
        parser = ContributivoParser()
        dati = parser.parse(str(safe_path))
    except SecurityError:
        raise
    except Exception as e:
        return json.dumps({"errore": sanitize_error(e, environment=ENVIRONMENT)})

    return json.dumps({
        "nome": dati.nome,
        "codice_fiscale": dati.codice_fiscale,
        "cassa": dati.cassa,
        "anni_contribuzione": dati.anni_contribuzione,
        "montante_maturato": dati.montante_maturato,
        "contributi_annuali": {str(k): v for k, v in sorted(dati.contributi_annuali.items())},
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def calcola_indici_bilancio(dati_bilancio_json: str) -> str:
    """Calcola tutti gli indici di bilancio (redditivita, liquidita, indebitamento, crisi).

    Accetta i dati di bilancio in formato JSON (output di estrai_dati_bilancio)
    e restituisce tutti gli indici calcolati con giudizio qualitativo.

    Args:
        dati_bilancio_json: JSON con i dati di bilancio. Puo essere un singolo oggetto
            o una lista di oggetti (per analisi multi-anno).
    """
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


@mcp.tool()
def analisi_previdenziale_tool(
    dati_contributivi_json: str,
    eta_attuale: int = 50,
    eta_pensione: int = 67,
    dichiarazioni_json: str | None = None,
) -> str:
    """Esegue l'analisi previdenziale completa.

    Calcola gap previdenziale, proiezione pensionistica, tasso di sostituzione.

    Args:
        dati_contributivi_json: JSON con i dati contributivi (output di estrai_dati_contributivi).
            Puo essere un oggetto o una lista.
        eta_attuale: Eta attuale del soggetto.
        eta_pensione: Eta prevista di pensionamento.
        dichiarazioni_json: JSON opzionale con le dichiarazioni redditi per calcolare il tasso di sostituzione.
    """
    from core.models import DatiContributivi, DatiDichiarazione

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


@mcp.tool()
def confronto_multi_anno(dati_bilancio_json: str, indice: str) -> str:
    """Confronta l'andamento di un singolo indice su piu anni.

    Args:
        dati_bilancio_json: JSON con i dati di bilancio multi-anno.
        indice: Nome dell'indice da confrontare (es. "ROE", "current_ratio", "debt_equity").
    """
    # Ricalcola tutti gli indici
    tutti = json.loads(calcola_indici_bilancio(dati_bilancio_json))
    filtrati = [i for i in tutti if i["nome"] == indice]

    if not filtrati:
        indici_disponibili = list(set(i["nome"] for i in tutti))
        return json.dumps({
            "errore": f"Indice '{indice}' non trovato",
            "indici_disponibili": indici_disponibili,
        }, ensure_ascii=False)

    return json.dumps({
        "indice": indice,
        "trend": filtrati,
        "variazione": filtrati[-1]["valore"] - filtrati[0]["valore"] if len(filtrati) > 1 and filtrati[0]["valore"] and filtrati[-1]["valore"] else None,
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def genera_report(analisi_json: str, tipo_analisi: str, formato: str = "excel") -> str:
    """Genera un report esportabile dall'analisi.

    Args:
        analisi_json: JSON con i risultati dell'analisi.
        tipo_analisi: "bilancio" o "previdenziale".
        formato: "excel" (per ora solo Excel supportato).
    """
    if formato != "excel":
        return json.dumps({"errore": "Solo il formato 'excel' e' supportato al momento."})

    raw = json.loads(analisi_json)

    if tipo_analisi == "bilancio":
        # Ricostruisci l'oggetto AnalisiCompleta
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
        from core.models import AnalisiPrevidenziale as AP, DatiContributivi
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
        "formato": formato,
    }, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
