"""Public surface tests for PF3 and IRPEF sheet filler modules."""

import sys

sys.path.insert(0, r"c:\Users\Youcanprint1\Desktop\AI\elabodati")

import pytest
from openpyxl import load_workbook

from config import TEMPLATE_BETA_PATH, FISCAL_CONSTANTS
from core.models import DatiBilancio, DatiEntita, ScenarioFiscale
from reports._pf3_filler import PF3_SHEET_NAME, compila_pf3
from reports._irpef_filler import IRPEF_SHEET_NAMES, compila_calcolo_irpef


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def template_wb():
    """Load the Beta template workbook (fresh copy per test)."""
    return load_workbook(TEMPLATE_BETA_PATH)


@pytest.fixture()
def sample_entita():
    """Build a minimal DatiEntita with one scenario for testing."""
    sample_scenario = ScenarioFiscale(
        nome="Test",
        descrizione="Test scenario",
        compenso_amministratore=30000,
        dividendi=50000,
        carico_fiscale_totale=25000,
    )
    sample_bilancio = DatiBilancio(anno=2023, ricavi=500000)
    return DatiEntita(
        nome="Test Srl",
        tipo="SRL",
        dati_bilancio=[sample_bilancio],
        scenari=[sample_scenario],
    )


# ---------------------------------------------------------------------------
# PF3 filler tests
# ---------------------------------------------------------------------------

class TestPF3Filler:
    """Tests for reports._pf3_filler public surface."""

    def test_pf3_sheet_name_has_trailing_space(self):
        """PF3_SHEET_NAME must end with a trailing space (matches Beta template)."""
        assert PF3_SHEET_NAME == "PF3_Pianificazione Fiscale "
        assert PF3_SHEET_NAME.endswith(" "), "Expected trailing space in sheet name"

    def test_compila_pf3_runs_without_error(self, template_wb, sample_entita):
        """compila_pf3 should execute without raising on valid inputs."""
        sheet = template_wb[PF3_SHEET_NAME]
        compila_pf3(sheet, sample_entita, sample_entita.scenari)

    def test_compila_pf3_writes_column_i(self, template_wb, sample_entita):
        """compila_pf3 should write at least one cell in column I (compenso)."""
        sheet = template_wb[PF3_SHEET_NAME]
        compila_pf3(sheet, sample_entita, sample_entita.scenari)

        # Column I = column index 9. Scan the rows where compenso blocks live.
        col_i_values = [
            sheet.cell(row=r, column=9).value
            for r in range(76, 120)
            if sheet.cell(row=r, column=9).value is not None
        ]
        print(f"Column I non-None values in rows 76-119: {col_i_values}")
        assert len(col_i_values) > 0, (
            "Expected at least one non-None cell in column I after compila_pf3"
        )


# ---------------------------------------------------------------------------
# IRPEF filler tests
# ---------------------------------------------------------------------------

class TestIRPEFFiller:
    """Tests for reports._irpef_filler public surface."""

    def test_irpef_sheet_names_is_nonempty_list_of_strings(self):
        """IRPEF_SHEET_NAMES must be a non-empty list of strings."""
        assert isinstance(IRPEF_SHEET_NAMES, list)
        assert len(IRPEF_SHEET_NAMES) > 0, "IRPEF_SHEET_NAMES should not be empty"
        for name in IRPEF_SHEET_NAMES:
            assert isinstance(name, str), f"Expected str, got {type(name)}: {name!r}"

    def test_compila_calcolo_irpef_runs_without_error(self, template_wb):
        """compila_calcolo_irpef should execute without raising on a real template."""
        compila_calcolo_irpef(template_wb, fiscal_constants=FISCAL_CONSTANTS)
