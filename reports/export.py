"""Export report in Excel e PDF."""

from pathlib import Path
from io import BytesIO

import pandas as pd

from core.models import AnalisiCompleta, AnalisiPrevidenziale, IndiciResult
from core.utils import format_euro, format_percentuale
from config import OUTPUT_DIR


def indici_to_dataframe(indici: list[IndiciResult]) -> pd.DataFrame:
    """Converte una lista di indici in DataFrame."""
    rows = []
    for i in indici:
        rows.append({
            "Indice": i.nome,
            "Anno": i.anno,
            "Valore": i.valore,
            "Categoria": i.categoria,
            "Giudizio": i.giudizio,
            "Formula": i.nota,
        })
    return pd.DataFrame(rows)


def analisi_bilancio_to_excel(analisi: AnalisiCompleta) -> BytesIO:
    """Esporta l'analisi di bilancio in un file Excel in memoria."""
    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        # Foglio 1: Dati di bilancio
        rows = []
        for d in analisi.dati_bilancio:
            rows.append({
                "Anno": d.anno,
                "Ricavi": d.ricavi,
                "Valore Produzione": d.valore_produzione,
                "Costi Produzione": d.costo_produzione,
                "EBITDA": d.ebitda,
                "Utile/Perdita": d.utile_perdita,
                "Totale Attivo": d.totale_attivo,
                "Patrimonio Netto": d.patrimonio_netto,
                "Debiti": d.debiti,
                "Liquidita": d.liquidita,
                "PFN": d.posizione_finanziaria_netta,
            })
        df_bilancio = pd.DataFrame(rows)
        df_bilancio.to_excel(writer, sheet_name="Dati Bilancio", index=False)

        # Foglio 2: Indici per categoria
        for cat in ["redditivita", "liquidita", "indebitamento", "crisi"]:
            df_cat = indici_to_dataframe([i for i in analisi.indici if i.categoria == cat])
            if not df_cat.empty:
                # Pivot: righe = indice, colonne = anno
                pivot = df_cat.pivot_table(index="Indice", columns="Anno", values="Valore")
                pivot.to_excel(writer, sheet_name=cat.capitalize())

        # Foglio 3: Tutti gli indici
        df_tutti = indici_to_dataframe(analisi.indici)
        df_tutti.to_excel(writer, sheet_name="Tutti gli Indici", index=False)

    output.seek(0)
    return output


def analisi_previdenziale_to_excel(analisi: AnalisiPrevidenziale) -> BytesIO:
    """Esporta l'analisi previdenziale in Excel."""
    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        # Riepilogo
        riepilogo = pd.DataFrame([{
            "Nome": analisi.nome,
            "Eta attuale": analisi.eta_attuale,
            "Eta pensione": analisi.eta_pensione,
            "Anni mancanti": analisi.anni_mancanti,
            "Montante attuale": format_euro(analisi.montante_attuale),
            "Montante stimato a pensione": format_euro(analisi.montante_stimato_pensione),
            "Pensione annua stimata": format_euro(analisi.pensione_annua_stimata),
            "Pensione mensile stimata": format_euro(analisi.pensione_mensile_stimata),
            "Ultimo reddito annuo": format_euro(analisi.ultimo_reddito),
            "Tasso sostituzione": format_percentuale(analisi.tasso_sostituzione),
            "Gap mensile": format_euro(analisi.gap_previdenziale_mensile),
        }])
        riepilogo.T.to_excel(writer, sheet_name="Riepilogo", header=False)

        # Dettaglio per cassa
        for cassa in analisi.dettaglio_casse:
            if cassa.contributi_annuali:
                df = pd.DataFrame([
                    {"Anno": anno, "Contributi": importo}
                    for anno, importo in sorted(cassa.contributi_annuali.items())
                ])
                df.to_excel(writer, sheet_name=f"Cassa {cassa.cassa}"[:31], index=False)

    output.seek(0)
    return output


def save_excel(data: BytesIO, filename: str) -> Path:
    """Salva un BytesIO Excel su disco."""
    path = OUTPUT_DIR / filename
    with open(path, "wb") as f:
        f.write(data.getvalue())
    return path
