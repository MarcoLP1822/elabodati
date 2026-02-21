"""Behavioral tests for core.validation module."""

import sys

sys.path.insert(0, r"C:\Users\Youcanprint1\Desktop\AI\elabodati")

from core.models import DatiBilancio
from core.validation import valida_dati_bilancio


class TestSPQuadratura:
    """Stato Patrimoniale balance checks (attivo vs passivo)."""

    def test_sp_mismatch_produces_warning(self):
        """totale_attivo=100000 vs totale_passivo=100005 (diff=5 > 1) -> warning."""
        dati = DatiBilancio(
            anno=2023,
            totale_attivo=100_000,
            totale_passivo=100_005,
        )
        warnings = valida_dati_bilancio(dati)
        sp_warnings = [w for w in warnings if "Attivo" in w and "Passivo" in w]
        assert len(sp_warnings) >= 1, (
            f"Expected SP quadratura warning, got: {warnings}"
        )

    def test_sp_balanced_no_warning(self):
        """totale_attivo == totale_passivo -> no SP quadratura warning."""
        dati = DatiBilancio(
            anno=2023,
            totale_attivo=100_000,
            totale_passivo=100_000,
            ricavi=50_000,
            valore_produzione=50_000,
            utile_perdita=5_000,
        )
        warnings = valida_dati_bilancio(dati)
        sp_warnings = [w for w in warnings if "Attivo" in w and "Passivo" in w]
        assert len(sp_warnings) == 0, (
            f"Expected no SP quadratura warning, got: {sp_warnings}"
        )


class TestCECoerenza:
    """Conto Economico consistency checks."""

    def test_ricavi_present_but_utile_and_imposte_zero(self):
        """ricavi=500000 but utile_perdita=0 and imposte=0 -> warning."""
        dati = DatiBilancio(
            anno=2023,
            ricavi=500_000,
            utile_perdita=0,
            imposte=0,
        )
        warnings = valida_dati_bilancio(dati)
        ce_warnings = [w for w in warnings if "Ricavi presenti" in w]
        assert len(ce_warnings) >= 1, (
            f"Expected CE inconsistency warning, got: {warnings}"
        )

    def test_negative_ricavi_produces_warning(self):
        """ricavi=-1000 -> warning about negative revenues."""
        dati = DatiBilancio(
            anno=2023,
            ricavi=-1000,
        )
        warnings = valida_dati_bilancio(dati)
        neg_warnings = [w for w in warnings if "negativi" in w.lower()]
        assert len(neg_warnings) >= 1, (
            f"Expected negative ricavi warning, got: {warnings}"
        )


class TestMissingData:
    """Completeness / missing data checks."""

    def test_totale_attivo_zero_warns_missing_sp(self):
        """totale_attivo=0 -> warning about missing Stato Patrimoniale."""
        dati = DatiBilancio(
            anno=2023,
            totale_attivo=0,
        )
        warnings = valida_dati_bilancio(dati)
        sp_missing = [w for w in warnings if "Stato Patrimoniale" in w]
        assert len(sp_missing) >= 1, (
            f"Expected missing SP warning, got: {warnings}"
        )
