"""Generazione grafici con Plotly."""

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core.models import AnalisiCompleta, IndiciResult, AnalisiPrevidenziale
from core.utils import format_percentuale


COLORI_GIUDIZIO = {
    "positivo": "#2ecc71",
    "neutro": "#f39c12",
    "negativo": "#e74c3c",
    "critico": "#8b0000",
    "n/d": "#95a5a6",
}

COLORI_CATEGORIA = {
    "redditivita": "#3498db",
    "liquidita": "#2ecc71",
    "indebitamento": "#e74c3c",
    "crisi": "#8b0000",
}


def grafico_indice_trend(indici: list[IndiciResult], titolo: str = "") -> go.Figure:
    """Grafico a linee dell'andamento di un indice nel tempo."""
    if not indici:
        return go.Figure()

    anni = [i.anno for i in indici]
    valori = [i.valore for i in indici]
    colori = [COLORI_GIUDIZIO.get(i.giudizio, "#95a5a6") for i in indici]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=anni, y=valori, mode="lines+markers",
        marker=dict(color=colori, size=12),
        line=dict(color="#3498db", width=2),
        text=[format_percentuale(v) if abs(v or 0) < 100 else f"{v:,.0f}" for v in valori],
        textposition="top center",
        hovertemplate="Anno: %{x}<br>Valore: %{text}<extra></extra>",
    ))

    fig.update_layout(
        title=titolo or indici[0].nome,
        xaxis_title="Anno", yaxis_title="Valore",
        template="plotly_white",
        height=350,
    )
    return fig


def grafico_dashboard_indici(analisi: AnalisiCompleta) -> go.Figure:
    """Dashboard con 4 grafici: uno per ogni categoria di indici."""
    categorie = ["redditivita", "liquidita", "indebitamento", "crisi"]
    nomi_cat = ["Redditivita", "Liquidita", "Indebitamento", "Crisi"]

    fig = make_subplots(rows=2, cols=2, subplot_titles=nomi_cat)

    for idx, cat in enumerate(categorie):
        row = idx // 2 + 1
        col = idx % 2 + 1

        indici_cat = [i for i in analisi.indici if i.categoria == cat]
        nomi_unici = list(dict.fromkeys(i.nome for i in indici_cat))

        for nome in nomi_unici:
            serie = [i for i in indici_cat if i.nome == nome]
            fig.add_trace(
                go.Scatter(
                    x=[i.anno for i in serie],
                    y=[i.valore for i in serie],
                    name=nome,
                    mode="lines+markers",
                    showlegend=True,
                ),
                row=row, col=col,
            )

    fig.update_layout(height=700, template="plotly_white", title="Dashboard Indici di Bilancio")
    return fig


def grafico_composizione_patrimoniale(analisi: AnalisiCompleta) -> go.Figure:
    """Grafico a barre impilate della composizione patrimoniale."""
    anni = analisi.anni
    attivo_circ = [d.attivo_circolante for d in analisi.dati_bilancio]
    immob = [d.immobilizzazioni for d in analisi.dati_bilancio]
    pn = [d.patrimonio_netto for d in analisi.dati_bilancio]
    debiti = [d.debiti for d in analisi.dati_bilancio]

    fig = make_subplots(rows=1, cols=2, subplot_titles=["Attivo", "Passivo"])

    fig.add_trace(go.Bar(name="Immobilizzazioni", x=anni, y=immob, marker_color="#3498db"), row=1, col=1)
    fig.add_trace(go.Bar(name="Attivo Circolante", x=anni, y=attivo_circ, marker_color="#2ecc71"), row=1, col=1)
    fig.add_trace(go.Bar(name="Patrimonio Netto", x=anni, y=pn, marker_color="#27ae60"), row=1, col=2)
    fig.add_trace(go.Bar(name="Debiti", x=anni, y=debiti, marker_color="#e74c3c"), row=1, col=2)

    fig.update_layout(barmode="stack", height=400, template="plotly_white")
    return fig


def grafico_conto_economico(analisi: AnalisiCompleta) -> go.Figure:
    """Grafico andamento ricavi, costi, utile."""
    anni = analisi.anni
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Ricavi", x=anni, y=[d.ricavi for d in analisi.dati_bilancio], marker_color="#3498db"))
    fig.add_trace(go.Bar(name="Costi Produzione", x=anni, y=[d.costo_produzione for d in analisi.dati_bilancio], marker_color="#e74c3c"))
    fig.add_trace(go.Scatter(name="Utile/Perdita", x=anni, y=[d.utile_perdita for d in analisi.dati_bilancio], mode="lines+markers", line=dict(color="#2ecc71", width=3)))

    fig.update_layout(barmode="group", height=400, template="plotly_white", title="Conto Economico")
    return fig


def grafico_gap_previdenziale(analisi: AnalisiPrevidenziale) -> go.Figure:
    """Grafico del gap previdenziale."""
    fig = go.Figure()

    fig.add_trace(go.Bar(
        name="Ultimo reddito mensile",
        x=["Reddito vs Pensione"],
        y=[analisi.ultimo_reddito / 12],
        marker_color="#3498db",
    ))
    fig.add_trace(go.Bar(
        name="Pensione stimata mensile",
        x=["Reddito vs Pensione"],
        y=[analisi.pensione_mensile_stimata],
        marker_color="#2ecc71",
    ))
    fig.add_trace(go.Bar(
        name="Gap mensile",
        x=["Reddito vs Pensione"],
        y=[analisi.gap_previdenziale_mensile],
        marker_color="#e74c3c",
    ))

    fig.update_layout(
        barmode="group", height=400, template="plotly_white",
        title=f"Gap Previdenziale - Tasso sostituzione: {format_percentuale(analisi.tasso_sostituzione)}",
    )
    return fig
