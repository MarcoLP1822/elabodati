"""Analisi di bilancio: calcolo indici e indicatori di crisi."""

from core.models import DatiBilancio, IndiciResult, AnalisiCompleta
from core.utils import safe_divide
from analyzers.base import BaseAnalyzer


def _giudizio_indice(nome: str, valore: float | None) -> str:
    """Determina il giudizio qualitativo per un indice."""
    if valore is None:
        return "n/d"

    soglie = {
        "ROE": [(0.15, "positivo"), (0.05, "neutro"), (0, "negativo"), (float("-inf"), "critico")],
        "ROI": [(0.10, "positivo"), (0.03, "neutro"), (0, "negativo"), (float("-inf"), "critico")],
        "ROS": [(0.10, "positivo"), (0.03, "neutro"), (0, "negativo"), (float("-inf"), "critico")],
        "EBITDA_margin": [(0.15, "positivo"), (0.08, "neutro"), (0, "negativo"), (float("-inf"), "critico")],
        "current_ratio": [(2.0, "positivo"), (1.0, "neutro"), (0.5, "negativo"), (float("-inf"), "critico")],
        "quick_ratio": [(1.0, "positivo"), (0.5, "neutro"), (0.3, "negativo"), (float("-inf"), "critico")],
        "debt_equity": [(float("-inf"), "positivo"), (1.0, "positivo"), (3.0, "neutro"), (5.0, "negativo")],
        "interest_coverage": [(3.0, "positivo"), (1.5, "neutro"), (1.0, "negativo"), (float("-inf"), "critico")],
    }

    if nome in soglie:
        # Per debt_equity e pfn_ebitda: piu' basso e' meglio
        if nome in ("debt_equity", "pfn_ebitda"):
            for soglia, giudizio in [
                (1.0, "positivo"), (3.0, "neutro"), (5.0, "negativo"), (float("inf"), "critico")
            ]:
                if valore <= soglia:
                    return giudizio
        else:
            for soglia, giudizio in soglie[nome]:
                if valore >= soglia:
                    return giudizio

    return "neutro"


def calcola_indici(dati: DatiBilancio) -> list[IndiciResult]:
    """Calcola tutti gli indici di bilancio per un singolo esercizio."""
    indici = []

    # --- REDDITIVITA ---
    roe = safe_divide(dati.utile_perdita, dati.patrimonio_netto)
    indici.append(IndiciResult(
        nome="ROE", valore=roe, categoria="redditivita", anno=dati.anno,
        giudizio=_giudizio_indice("ROE", roe),
        nota="Utile / Patrimonio Netto",
    ))

    roi = safe_divide(dati.differenza_ab, dati.totale_attivo)
    indici.append(IndiciResult(
        nome="ROI", valore=roi, categoria="redditivita", anno=dati.anno,
        giudizio=_giudizio_indice("ROI", roi),
        nota="Risultato Operativo / Totale Attivo",
    ))

    ros = safe_divide(dati.differenza_ab, dati.ricavi)
    indici.append(IndiciResult(
        nome="ROS", valore=ros, categoria="redditivita", anno=dati.anno,
        giudizio=_giudizio_indice("ROS", ros),
        nota="Risultato Operativo / Ricavi",
    ))

    ebitda_m = safe_divide(dati.ebitda, dati.ricavi)
    indici.append(IndiciResult(
        nome="EBITDA_margin", valore=ebitda_m, categoria="redditivita", anno=dati.anno,
        giudizio=_giudizio_indice("EBITDA_margin", ebitda_m),
        nota="EBITDA / Ricavi",
    ))

    # --- LIQUIDITA ---
    cr = safe_divide(dati.attivo_circolante, dati.debiti_breve)
    indici.append(IndiciResult(
        nome="current_ratio", valore=cr, categoria="liquidita", anno=dati.anno,
        giudizio=_giudizio_indice("current_ratio", cr),
        nota="Attivo Circolante / Debiti a Breve",
    ))

    qr = safe_divide(dati.attivo_circolante - dati.rimanenze, dati.debiti_breve)
    indici.append(IndiciResult(
        nome="quick_ratio", valore=qr, categoria="liquidita", anno=dati.anno,
        giudizio=_giudizio_indice("quick_ratio", qr),
        nota="(Attivo Circolante - Rimanenze) / Debiti a Breve",
    ))

    ccn = dati.attivo_circolante - dati.debiti_breve
    indici.append(IndiciResult(
        nome="ccn", valore=ccn, categoria="liquidita", anno=dati.anno,
        giudizio="positivo" if ccn > 0 else "negativo",
        nota="Attivo Circolante - Debiti a Breve",
    ))

    # --- INDEBITAMENTO ---
    de = safe_divide(dati.debiti, dati.patrimonio_netto)
    indici.append(IndiciResult(
        nome="debt_equity", valore=de, categoria="indebitamento", anno=dati.anno,
        giudizio=_giudizio_indice("debt_equity", de),
        nota="Debiti Totali / Patrimonio Netto",
    ))

    pfn_ebitda = safe_divide(dati.posizione_finanziaria_netta, dati.ebitda)
    indici.append(IndiciResult(
        nome="pfn_ebitda", valore=pfn_ebitda, categoria="indebitamento", anno=dati.anno,
        giudizio=_giudizio_indice("pfn_ebitda", pfn_ebitda),
        nota="PFN / EBITDA",
    ))

    ic = safe_divide(dati.ebitda, dati.oneri_finanziari)
    indici.append(IndiciResult(
        nome="interest_coverage", valore=ic, categoria="indebitamento", anno=dati.anno,
        giudizio=_giudizio_indice("interest_coverage", ic),
        nota="EBITDA / Oneri Finanziari",
    ))

    # --- INDICATORI DI CRISI ---
    pn_positivo = dati.patrimonio_netto > 0
    indici.append(IndiciResult(
        nome="patrimonio_netto_positivo", valore=1.0 if pn_positivo else 0.0,
        categoria="crisi", anno=dati.anno,
        giudizio="positivo" if pn_positivo else "critico",
        nota="Patrimonio Netto > 0",
    ))

    dscr = safe_divide(dati.ebitda - dati.imposte, dati.debiti_breve + dati.oneri_finanziari)
    indici.append(IndiciResult(
        nome="dscr", valore=dscr, categoria="crisi", anno=dati.anno,
        giudizio="positivo" if dscr and dscr > 1.1 else ("neutro" if dscr and dscr > 1 else "critico"),
        nota="(EBITDA - Imposte) / (Debiti Breve + Oneri Finanziari)",
    ))

    return indici


class AnalizzatoreBilancio(BaseAnalyzer):
    """Analisi completa di bilancio multi-anno."""

    def get_nome_analisi(self) -> str:
        return "Analisi di Bilancio"

    def get_descrizione(self) -> str:
        return "Calcolo indici di redditivita, liquidita, indebitamento e indicatori di crisi"

    def analizza(self, dati_multi_anno: list[DatiBilancio]) -> AnalisiCompleta:
        """Analizza una lista di bilanci multi-anno."""
        if not dati_multi_anno:
            return AnalisiCompleta(denominazione="")

        # Ordina per anno
        dati_multi_anno.sort(key=lambda d: d.anno)

        tutti_indici = []
        for dati in dati_multi_anno:
            tutti_indici.extend(calcola_indici(dati))

        # Prendi la denominazione dal bilancio più recente (più accurata)
        denominazione = ""
        for dati in reversed(dati_multi_anno):
            if dati.denominazione:
                denominazione = dati.denominazione
                break

        return AnalisiCompleta(
            denominazione=denominazione,
            anni=[d.anno for d in dati_multi_anno],
            dati_bilancio=dati_multi_anno,
            indici=tutti_indici,
        )

    def confronta(self, analisi: AnalisiCompleta, nome_indice: str) -> list[IndiciResult]:
        """Estrae l'andamento di un singolo indice su tutti gli anni."""
        return [i for i in analisi.indici if i.nome == nome_indice]
