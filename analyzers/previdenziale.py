"""Analisi previdenziale: gap, proiezioni, confronto casse."""

from core.models import DatiContributivi, DatiDichiarazione, AnalisiPrevidenziale
from core.utils import safe_divide
from config import PREVIDENZIALE_DEFAULTS
from analyzers.base import BaseAnalyzer


def stima_montante_futuro(
    montante_attuale: float,
    contributo_medio_annuo: float,
    anni_mancanti: int,
    tasso_rendimento: float = 0.02,
) -> float:
    """Proietta il montante contributivo alla data di pensionamento."""
    montante = montante_attuale
    for _ in range(anni_mancanti):
        montante = (montante + contributo_medio_annuo) * (1 + tasso_rendimento)
    return montante


def stima_pensione(
    montante: float,
    coefficiente_trasformazione: float = 0.05575,
) -> float:
    """Calcola la pensione annua dal montante."""
    return montante * coefficiente_trasformazione


class AnalizzatorePrevidenziale(BaseAnalyzer):
    """Analisi previdenziale completa."""

    def get_nome_analisi(self) -> str:
        return "Analisi Previdenziale"

    def get_descrizione(self) -> str:
        return "Gap previdenziale, proiezione pensionistica, confronto casse"

    def analizza(
        self,
        dati_contributivi: list[DatiContributivi],
        dichiarazioni: list[DatiDichiarazione] | None = None,
        eta_attuale: int = 50,
        eta_pensione: int | None = None,
    ) -> AnalisiPrevidenziale:
        """Esegue l'analisi previdenziale completa."""
        if eta_pensione is None:
            eta_pensione = PREVIDENZIALE_DEFAULTS["eta_pensione"]

        anni_mancanti = max(0, eta_pensione - eta_attuale)

        # Somma montante da tutte le casse
        montante_totale = sum(c.montante_maturato for c in dati_contributivi)

        # Calcola contributo medio annuo
        tutti_contributi = {}
        for c in dati_contributivi:
            for anno, importo in c.contributi_annuali.items():
                tutti_contributi[anno] = tutti_contributi.get(anno, 0) + importo

        contributo_medio = 0.0
        if tutti_contributi:
            contributo_medio = sum(tutti_contributi.values()) / len(tutti_contributi)

        # Proiezione montante
        montante_stimato = stima_montante_futuro(
            montante_totale,
            contributo_medio,
            anni_mancanti,
            PREVIDENZIALE_DEFAULTS["tasso_rendimento_montante"],
        )

        # Stima pensione
        pensione_annua = stima_pensione(
            montante_stimato,
            PREVIDENZIALE_DEFAULTS["coefficiente_trasformazione_67"],
        )
        pensione_mensile = pensione_annua / 13  # 13 mensilita

        # Ultimo reddito (da dichiarazioni)
        ultimo_reddito = 0.0
        if dichiarazioni:
            dichiarazioni_ordinate = sorted(dichiarazioni, key=lambda d: d.anno_reddito, reverse=True)
            ultimo_reddito = dichiarazioni_ordinate[0].reddito_complessivo

        # Tasso sostituzione e gap
        tasso_sostituzione = safe_divide(pensione_annua, ultimo_reddito) or 0.0
        reddito_mensile = ultimo_reddito / 13 if ultimo_reddito > 0 else 0
        gap_mensile = max(0, reddito_mensile - pensione_mensile)

        # Nome dal primo contributo
        nome = ""
        for c in dati_contributivi:
            if c.nome:
                nome = c.nome
                break

        return AnalisiPrevidenziale(
            nome=nome,
            eta_attuale=eta_attuale,
            eta_pensione=eta_pensione,
            anni_mancanti=anni_mancanti,
            montante_attuale=montante_totale,
            montante_stimato_pensione=montante_stimato,
            pensione_annua_stimata=pensione_annua,
            pensione_mensile_stimata=pensione_mensile,
            ultimo_reddito=ultimo_reddito,
            tasso_sostituzione=tasso_sostituzione,
            gap_previdenziale_mensile=gap_mensile,
            dettaglio_casse=dati_contributivi,
        )
