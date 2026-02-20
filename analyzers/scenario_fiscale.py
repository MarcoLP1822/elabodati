"""Motore di generazione scenari di ottimizzazione fiscale.

Modulo di FUNZIONI PURE (nessun side effect). Riceve dati finanziari estratti
e restituisce scenari di ottimizzazione con calcoli fiscali italiani 2025.
"""

from config import FISCAL_CONSTANTS
from core.models import DatiBilancio, DatiDichiarazione, ScenarioFiscale

# ---------------------------------------------------------------------------
# Alias costanti fiscali (importate da config, mai hardcoded)
# ---------------------------------------------------------------------------
_FC = FISCAL_CONSTANTS
_IRPEF_BRACKETS = _FC["irpef_brackets"]
_ADDIZIONALE_REG = _FC["addizionale_regionale"]
_ADDIZIONALE_COM = _FC["addizionale_comunale"]
_IRES_RATE = _FC["ires_rate"]
_IRAP_RATE = _FC["irap_rate_base"]
_INPS_GS_RATE_NO_COP = _FC["inps_gs_rate_no_copertura"]
_INPS_GS_RATE_CON_COP = _FC["inps_gs_rate_con_copertura"]
_INPS_GS_MASSIMALE = _FC["inps_gs_massimale"]
_INPS_GS_SPLIT_ADMIN = _FC["inps_gs_split_admin"]
_INPS_GS_SPLIT_COMPANY = _FC["inps_gs_split_company"]
_DIVIDENDI_FLAT_TAX = _FC["dividendi_flat_tax_pf"]
_DIVIDENDI_HOLDING_RATE = _FC["dividendi_holding_effective_rate"]

# Step size for brute-force compenso optimization (EUR)
_COMPENSO_STEP = 1_000


# ---------------------------------------------------------------------------
# 2.1.1 — Tax calculation helpers
# ---------------------------------------------------------------------------


def calcola_irpef(reddito_imponibile: float) -> float:
    """Calculate IRPEF using 2025 3-bracket progressive rates + addizionali.

    Brackets: 0-28K at 23%, 28K-50K at 35%, 50K+ at 43%.
    Addizionali regionale (1.73%) and comunale (0.8%) applied on full reddito.
    """
    if reddito_imponibile <= 0:
        return 0.0

    irpef = 0.0
    prev_limit = 0.0
    for limit, rate in _IRPEF_BRACKETS:
        taxable_in_bracket = min(reddito_imponibile, limit) - prev_limit
        if taxable_in_bracket <= 0:
            break
        irpef += taxable_in_bracket * rate
        prev_limit = limit

    # Addizionali calcolate sull'intero reddito imponibile
    addizionali = reddito_imponibile * (_ADDIZIONALE_REG + _ADDIZIONALE_COM)

    return round(irpef + addizionali, 2)


def calcola_ires(imponibile: float) -> float:
    """Calculate IRES at 24% flat rate."""
    if imponibile <= 0:
        return 0.0
    return round(imponibile * _IRES_RATE, 2)


def calcola_irap(valore_produzione: float) -> float:
    """Calculate IRAP at base rate 3.9%."""
    if valore_produzione <= 0:
        return 0.0
    return round(valore_produzione * _IRAP_RATE, 2)


def calcola_inps_gestione_separata(
    compenso: float,
    ha_altra_copertura: bool = False,
) -> dict:
    """Calculate INPS Gestione Separata contributions.

    Returns dict with: quota_admin (1/3), quota_azienda (2/3), totale.
    Apply massimale (120,607 EUR cap).
    """
    if compenso <= 0:
        return {"quota_admin": 0.0, "quota_azienda": 0.0, "totale": 0.0}

    base = min(compenso, _INPS_GS_MASSIMALE)
    rate = _INPS_GS_RATE_CON_COP if ha_altra_copertura else _INPS_GS_RATE_NO_COP
    totale = round(base * rate, 2)

    return {
        "quota_admin": round(totale * _INPS_GS_SPLIT_ADMIN, 2),
        "quota_azienda": round(totale * _INPS_GS_SPLIT_COMPANY, 2),
        "totale": totale,
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _ultimo_anno_bilancio(dati_bilancio: list[DatiBilancio]) -> DatiBilancio | None:
    """Return the most recent year's DatiBilancio, or None if empty."""
    if not dati_bilancio:
        return None
    return max(dati_bilancio, key=lambda d: d.anno)


def _ultimo_anno_dichiarazione(
    dati_dichiarazioni: list[DatiDichiarazione],
    tipo: str | None = None,
) -> DatiDichiarazione | None:
    """Return the most recent DatiDichiarazione, optionally filtered by tipo."""
    filtered = dati_dichiarazioni
    if tipo:
        filtered = [d for d in dati_dichiarazioni if d.tipo == tipo]
    if not filtered:
        return None
    return max(filtered, key=lambda d: d.anno_reddito)


def _calcola_carico_totale_srl(
    compenso: float,
    utile_ante_imposte: float,
    tfm: float = 0.0,
    dividendi_rate: float = _DIVIDENDI_FLAT_TAX,
    valore_produzione: float = 0.0,
) -> dict:
    """Calculate total tax burden for an SRL administrator scenario.

    Returns dict with all tax components and total.
    The logic:
    - compenso + INPS azienda (2/3) + TFM are deductible for the company
    - remaining profit is taxed at IRES + IRAP
    - after-tax profit distributed as dividendi, taxed at dividendi_rate
    - admin pays IRPEF + INPS (1/3) on compenso
    - TFM taxed at tassazione separata (approx half marginal IRPEF rate)
    """
    inps = calcola_inps_gestione_separata(compenso)

    # Company perspective: deductions reduce taxable base
    costi_deducibili = compenso + inps["quota_azienda"] + tfm
    imponibile_societa = max(utile_ante_imposte - costi_deducibili, 0.0)

    ires = calcola_ires(imponibile_societa)
    # IRAP base is valore della produzione (A-B in CE), fall back to utile
    irap_base = valore_produzione if valore_produzione > 0 else utile_ante_imposte
    irap = calcola_irap(irap_base)

    utile_netto_societa = max(imponibile_societa - ires, 0.0)
    tassa_dividendi = round(utile_netto_societa * dividendi_rate, 2)
    dividendi_netti = utile_netto_societa - tassa_dividendi

    # Admin perspective
    irpef = calcola_irpef(compenso)

    # TFM: tassazione separata — use average IRPEF rate (roughly half marginal)
    tfm_tax = 0.0
    if tfm > 0 and compenso > 0:
        aliquota_media = calcola_irpef(compenso) / compenso if compenso > 0 else _IRPEF_BRACKETS[0][1]
        # Tassazione separata uses average rate, capped to be lower than marginal
        tfm_tax = round(tfm * aliquota_media * 0.5, 2)

    carico_totale = (
        ires + irap + irpef + inps["totale"] + tassa_dividendi + tfm_tax
    )

    return {
        "compenso": compenso,
        "dividendi_lordi": utile_netto_societa,
        "dividendi_netti": dividendi_netti,
        "tfm": tfm,
        "irpef": round(irpef, 2),
        "ires": round(ires, 2),
        "irap": round(irap, 2),
        "inps_totale": inps["totale"],
        "inps_admin": inps["quota_admin"],
        "inps_azienda": inps["quota_azienda"],
        "tassa_dividendi": tassa_dividendi,
        "tfm_tax": tfm_tax,
        "carico_totale": round(carico_totale, 2),
    }


# ---------------------------------------------------------------------------
# 2.1.2 — Scenario Base
# ---------------------------------------------------------------------------


def genera_scenario_base(
    dati_bilancio: list[DatiBilancio],
    dati_dichiarazioni: list[DatiDichiarazione],
) -> ScenarioFiscale:
    """Create baseline scenario from actual extracted data (last available year)."""
    ultimo_bil = _ultimo_anno_bilancio(dati_bilancio)
    rpf = _ultimo_anno_dichiarazione(dati_dichiarazioni, "RPF")
    rsc = _ultimo_anno_dichiarazione(dati_dichiarazioni, "RSC")
    irap_dich = _ultimo_anno_dichiarazione(dati_dichiarazioni, "IRAP")

    # Extract actual compenso from RPF
    compenso = 0.0
    irpef_reale = 0.0
    if rpf:
        compenso = rpf.reddito_complessivo or rpf.reddito_lavoro_autonomo or rpf.reddito_impresa or 0.0
        irpef_reale = rpf.imposta_netta

    ires_reale = rsc.imposta_netta if rsc else 0.0

    # IRAP from declaration or estimate from bilancio
    irap_reale = 0.0
    if irap_dich:
        irap_reale = irap_dich.imposta_netta
    elif ultimo_bil and ultimo_bil.valore_produzione > 0:
        irap_reale = calcola_irap(ultimo_bil.valore_produzione)

    # INPS estimate from compenso
    inps_reale = calcola_inps_gestione_separata(compenso)["totale"]

    carico_totale = irpef_reale + ires_reale + irap_reale + inps_reale

    return ScenarioFiscale(
        nome="Scenario Base",
        descrizione="Situazione fiscale reale dall'ultimo anno disponibile, senza ottimizzazioni.",
        compenso_amministratore=compenso,
        dividendi=0.0,
        tfm_annuale=0.0,
        costi_deducibili_extra=0.0,
        irpef_stimata=irpef_reale,
        ires_stimata=ires_reale,
        irap_stimata=irap_reale,
        inps_stimata=inps_reale,
        carico_fiscale_totale=round(carico_totale, 2),
        risparmio_vs_base=0.0,
    )


# ---------------------------------------------------------------------------
# 2.1.3 — Scenario Compenso Ottimale
# ---------------------------------------------------------------------------


def genera_scenario_compenso_ottimale(
    utile_ante_imposte: float,
    scenario_base: ScenarioFiscale,
    valore_produzione: float = 0.0,
) -> ScenarioFiscale:
    """Find optimal administrator compensation by brute-force search.

    Tests compenso levels from 0 to utile_ante_imposte in 1000 EUR steps.
    For each level: company saves IRES+IRAP on compenso deduction, admin pays
    IRPEF+INPS on compenso, remaining profit taxed as IRES+IRAP then dividendi at 26%.
    Picks the level with minimum total combined tax burden.
    """
    if utile_ante_imposte <= 0:
        return ScenarioFiscale(
            nome="Ottimizzazione Compenso",
            descrizione="Non applicabile: utile ante imposte non positivo.",
            carico_fiscale_totale=scenario_base.carico_fiscale_totale,
            risparmio_vs_base=0.0,
        )

    best = None
    best_compenso = 0.0

    max_compenso = int(utile_ante_imposte)
    for compenso in range(0, max_compenso + 1, _COMPENSO_STEP):
        result = _calcola_carico_totale_srl(
            compenso=float(compenso),
            utile_ante_imposte=utile_ante_imposte,
            valore_produzione=valore_produzione,
        )
        if best is None or result["carico_totale"] < best["carico_totale"]:
            best = result
            best_compenso = float(compenso)

    if best is None:
        best = _calcola_carico_totale_srl(0.0, utile_ante_imposte, valore_produzione=valore_produzione)

    risparmio = scenario_base.carico_fiscale_totale - best["carico_totale"]

    return ScenarioFiscale(
        nome="Ottimizzazione Compenso",
        descrizione=(
            f"Compenso amministratore ottimale a {best_compenso:,.0f} EUR "
            f"per minimizzare il carico fiscale complessivo."
        ),
        compenso_amministratore=best_compenso,
        dividendi=best["dividendi_lordi"],
        tfm_annuale=0.0,
        costi_deducibili_extra=0.0,
        irpef_stimata=best["irpef"],
        ires_stimata=best["ires"],
        irap_stimata=best["irap"],
        inps_stimata=best["inps_totale"],
        carico_fiscale_totale=best["carico_totale"],
        risparmio_vs_base=round(risparmio, 2),
    )


# ---------------------------------------------------------------------------
# 2.1.4 — Scenario Compenso + TFM
# ---------------------------------------------------------------------------


def genera_scenario_compenso_tfm(
    utile_ante_imposte: float,
    scenario_compenso: ScenarioFiscale,
    valore_produzione: float = 0.0,
) -> ScenarioFiscale:
    """Add TFM accrual on top of optimal compenso.

    TFM accrual at 15% of compenso (middle of 10-20% range).
    TFM is deductible for company (reduces IRES base).
    TFM taxed at tassazione separata for admin (average IRPEF rate, ~half marginal).
    """
    compenso = scenario_compenso.compenso_amministratore

    if utile_ante_imposte <= 0 or compenso <= 0:
        return ScenarioFiscale(
            nome="Compenso + TFM",
            descrizione="Non applicabile: utile o compenso non positivo.",
            carico_fiscale_totale=scenario_compenso.carico_fiscale_totale,
            risparmio_vs_base=scenario_compenso.risparmio_vs_base,
        )

    # TFM at 15% of optimal compenso
    tfm = round(compenso * 0.15, 2)

    result = _calcola_carico_totale_srl(
        compenso=compenso,
        utile_ante_imposte=utile_ante_imposte,
        tfm=tfm,
        valore_produzione=valore_produzione,
    )

    # risparmio is always vs the base scenario (scenario_compenso already has
    # its own risparmio_vs_base, but we need the base's carico for delta)
    # We compute risparmio by adding the extra savings from TFM to the
    # compenso scenario's savings
    risparmio_extra = scenario_compenso.carico_fiscale_totale - result["carico_totale"]
    risparmio_totale = scenario_compenso.risparmio_vs_base + risparmio_extra

    return ScenarioFiscale(
        nome="Compenso + TFM",
        descrizione=(
            f"Compenso ottimale {compenso:,.0f} EUR + TFM annuo {tfm:,.0f} EUR. "
            f"Il TFM e deducibile per la societa e tassato a separata per l'amministratore."
        ),
        compenso_amministratore=compenso,
        dividendi=result["dividendi_lordi"],
        tfm_annuale=tfm,
        costi_deducibili_extra=tfm,
        irpef_stimata=result["irpef"],
        ires_stimata=result["ires"],
        irap_stimata=result["irap"],
        inps_stimata=result["inps_totale"],
        carico_fiscale_totale=result["carico_totale"],
        risparmio_vs_base=round(risparmio_totale, 2),
    )


# ---------------------------------------------------------------------------
# 2.1.5 — Scenario Mix Dividendi via Holding
# ---------------------------------------------------------------------------


def genera_scenario_dividendi_mix(
    utile_ante_imposte: float,
    scenario_base: ScenarioFiscale,
    has_holding: bool = True,
    valore_produzione: float = 0.0,
) -> ScenarioFiscale:
    """Minimal compenso + route all profit as dividendi.

    If has_holding: apply 1.2% effective rate (PEX 95% exemption).
    If no holding: apply 26% flat tax on dividendi.
    """
    if utile_ante_imposte <= 0:
        return ScenarioFiscale(
            nome="Mix Dividendi via Holding",
            descrizione="Non applicabile: utile ante imposte non positivo.",
            carico_fiscale_totale=scenario_base.carico_fiscale_totale,
            risparmio_vs_base=0.0,
        )

    # Minimal compenso: 0 (no INPS obligation if no compenso)
    compenso = 0.0
    dividendi_rate = _DIVIDENDI_HOLDING_RATE if has_holding else _DIVIDENDI_FLAT_TAX

    result = _calcola_carico_totale_srl(
        compenso=compenso,
        utile_ante_imposte=utile_ante_imposte,
        dividendi_rate=dividendi_rate,
        valore_produzione=valore_produzione,
    )

    risparmio = scenario_base.carico_fiscale_totale - result["carico_totale"]

    holding_label = "via Holding (PEX 1.2%)" if has_holding else "diretto (26%)"

    return ScenarioFiscale(
        nome="Mix Dividendi via Holding",
        descrizione=(
            f"Compenso zero, distribuzione integrale utili {holding_label}. "
            f"Aliquota effettiva dividendi: {dividendi_rate * 100:.1f}%."
        ),
        compenso_amministratore=compenso,
        dividendi=result["dividendi_lordi"],
        tfm_annuale=0.0,
        costi_deducibili_extra=0.0,
        irpef_stimata=result["irpef"],
        ires_stimata=result["ires"],
        irap_stimata=result["irap"],
        inps_stimata=result["inps_totale"],
        carico_fiscale_totale=result["carico_totale"],
        risparmio_vs_base=round(risparmio, 2),
    )


# ---------------------------------------------------------------------------
# 2.1.6 — Top-level genera_scenari()
# ---------------------------------------------------------------------------


def genera_scenari(
    dati_bilancio: list[DatiBilancio],
    dati_dichiarazioni: list[DatiDichiarazione],
    tipo_entita: str,
) -> list[ScenarioFiscale]:
    """Generate optimization scenarios based on entity type.

    - SRL: 4 scenarios (base, compenso, compenso+TFM, dividendi mix)
    - SAS: 2 scenarios (base, compenso only)
    - PF: 1 scenario (base only)
    """
    scenario_base = genera_scenario_base(dati_bilancio, dati_dichiarazioni)
    scenari = [scenario_base]

    if tipo_entita == "PF":
        return scenari

    # Get utile_ante_imposte and valore_produzione from most recent bilancio
    ultimo_bil = _ultimo_anno_bilancio(dati_bilancio)
    utile_ante_imposte = ultimo_bil.risultato_ante_imposte if ultimo_bil else 0.0
    valore_produzione = ultimo_bil.valore_produzione if ultimo_bil else 0.0

    # SAS and SRL both get compenso optimization
    scenario_compenso = genera_scenario_compenso_ottimale(
        utile_ante_imposte, scenario_base, valore_produzione=valore_produzione
    )
    scenari.append(scenario_compenso)

    if tipo_entita == "SAS":
        return scenari

    # SRL gets TFM and dividendi mix scenarios too
    scenario_tfm = genera_scenario_compenso_tfm(
        utile_ante_imposte, scenario_compenso, valore_produzione=valore_produzione
    )
    scenari.append(scenario_tfm)

    scenario_div = genera_scenario_dividendi_mix(
        utile_ante_imposte, scenario_base, has_holding=True,
        valore_produzione=valore_produzione,
    )
    scenari.append(scenario_div)

    return scenari
