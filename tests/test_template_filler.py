"""Behavioral tests for reports.template_filler module."""

import sys

sys.path.insert(0, r"C:\Users\Youcanprint1\Desktop\AI\elabodati")

from io import BytesIO

import pytest
from openpyxl import load_workbook

from core.models import DatiBilancio, DatiEntita
from reports.template_filler import (
    SHEET_PF1,
    SHEET_PF2,
    _aggrega_bilanci,
    compila_template_beta,
    compila_template_consolidato,
)
from config import TEMPLATE_BETA_PATH

# ------------------------------------------------------------------ #
# Shared fixtures
# ------------------------------------------------------------------ #

@pytest.fixture
def sample_bilancio():
    return DatiBilancio(
        anno=2023,
        denominazione="Test Srl",
        ricavi=500_000,
        immobilizzazioni=100_000,
        patrimonio_netto=200_000,
        totale_attivo=400_000,
    )


@pytest.fixture
def sample_entita(sample_bilancio):
    return DatiEntita(
        nome="Test Srl",
        tipo="SRL",
        settore_cndcec="G",
        dati_bilancio=[sample_bilancio],
    )


# Skip the whole module if the Beta template file is missing
pytestmark = pytest.mark.skipif(
    not TEMPLATE_BETA_PATH.exists(),
    reason=f"Beta template not found at {TEMPLATE_BETA_PATH}",
)


# ------------------------------------------------------------------ #
# 1. compila_template_beta produces non-empty output
# ------------------------------------------------------------------ #

class TestCompilaTemplateBeta:

    def test_produces_non_empty_bytesio(self, sample_entita):
        result = compila_template_beta(sample_entita)
        assert isinstance(result, BytesIO)
        content = result.getvalue()
        assert len(content) > 0, "compila_template_beta returned empty BytesIO"


# ------------------------------------------------------------------ #
# 2. PF1 cell mapping: company name, year, SP value
# ------------------------------------------------------------------ #

class TestPF1CellMapping:

    def _get_pf1_sheet(self, sample_entita):
        buf = compila_template_beta(sample_entita)
        wb = load_workbook(buf)
        return wb[SHEET_PF1]

    def test_company_name_in_B1(self, sample_entita):
        ws = self._get_pf1_sheet(sample_entita)
        assert ws["B1"].value == "Test Srl", (
            f"B1 should be 'Test Srl', got '{ws['B1'].value}'"
        )

    def test_year_in_C2(self, sample_entita):
        ws = self._get_pf1_sheet(sample_entita)
        assert ws["C2"].value == 2023, (
            f"C2 should be 2023, got '{ws['C2'].value}'"
        )

    def test_immobilizzazioni_in_C3(self, sample_entita):
        """Row 3 col C = immobilizzazioni for the first (and only) year."""
        ws = self._get_pf1_sheet(sample_entita)
        assert ws["C3"].value == 100_000, (
            f"C3 (immobilizzazioni) should be 100000, got '{ws['C3'].value}'"
        )


# ------------------------------------------------------------------ #
# 3. PF2 sector letter in B22
# ------------------------------------------------------------------ #

class TestPF2Sector:

    def test_sector_letter_in_B22(self, sample_entita):
        buf = compila_template_beta(sample_entita)
        wb = load_workbook(buf)
        ws = wb[SHEET_PF2]
        assert ws["B22"].value == "G", (
            f"B22 should be 'G', got '{ws['B22'].value}'"
        )


# ------------------------------------------------------------------ #
# 4. _aggrega_bilanci sums numeric fields per year
# ------------------------------------------------------------------ #

class TestAggregaBilanci:

    def test_sums_same_year_across_entities(self):
        b1 = DatiBilancio(anno=2023, denominazione="A", ricavi=300_000, immobilizzazioni=50_000)
        b2 = DatiBilancio(anno=2023, denominazione="B", ricavi=200_000, immobilizzazioni=80_000)

        e1 = DatiEntita(nome="A Srl", tipo="SRL", dati_bilancio=[b1])
        e2 = DatiEntita(nome="B Srl", tipo="SRL", dati_bilancio=[b2])

        result = _aggrega_bilanci([e1, e2])
        assert len(result) == 1
        consolidated = result[0]
        assert consolidated.anno == 2023
        assert consolidated.ricavi == 500_000, (
            f"Expected aggregated ricavi=500000, got {consolidated.ricavi}"
        )
        assert consolidated.immobilizzazioni == 130_000, (
            f"Expected aggregated immobilizzazioni=130000, got {consolidated.immobilizzazioni}"
        )
        assert consolidated.denominazione == "Gruppo Ciardiello"


# ------------------------------------------------------------------ #
# 5. compila_template_consolidato produces BytesIO
# ------------------------------------------------------------------ #

class TestCompilaTemplateConsolidato:

    def test_produces_non_empty_bytesio(self):
        b1 = DatiBilancio(anno=2023, denominazione="A", ricavi=300_000)
        b2 = DatiBilancio(anno=2023, denominazione="B", ricavi=200_000)

        e1 = DatiEntita(nome="A Srl", tipo="SRL", dati_bilancio=[b1])
        e2 = DatiEntita(nome="B Srl", tipo="SRL", dati_bilancio=[b2])

        result = compila_template_consolidato([e1, e2])
        assert isinstance(result, BytesIO)
        content = result.getvalue()
        assert len(content) > 0, "compila_template_consolidato returned empty BytesIO"
