"""Behavioral tests for parsers.classifier module."""

import sys
import re

sys.path.insert(0, r"C:\Users\Youcanprint1\Desktop\AI\elabodati")

from parsers.classifier import (
    FILENAME_PATTERNS,
    classifica_per_entita,
    rileva_tipo_entita,
    rileva_settore_cndcec,
)


# ------------------------------------------------------------------ #
# 1-3. FILENAME_PATTERNS regex fix tests
# ------------------------------------------------------------------ #

class TestFilenamePatterns:
    """Verify FILENAME_PATTERNS regexes match real-world filenames."""

    def test_rpf_pattern_matches_rpf_with_name(self):
        """rpf pattern must match 'rpf_2020_ciardiello_gianluca' (case insensitive)."""
        filename = "rpf_2020_ciardiello_gianluca"
        matched = any(
            re.search(p, filename, re.IGNORECASE)
            for p in FILENAME_PATTERNS["rpf"]
        )
        assert matched, (
            f"No rpf pattern matched '{filename}'. "
            f"Patterns: {FILENAME_PATTERNS['rpf']}"
        )

    def test_rsc_pattern_matches_rsc_with_isa(self):
        """rsc pattern must match 'rsc_2020___isa_2020_afg_farma_srl'."""
        filename = "rsc_2020___isa_2020_afg_farma_srl"
        matched = any(
            re.search(p, filename, re.IGNORECASE)
            for p in FILENAME_PATTERNS["rsc"]
        )
        assert matched, (
            f"No rsc pattern matched '{filename}'. "
            f"Patterns: {FILENAME_PATTERNS['rsc']}"
        )

    def test_irap_pattern_matches_simple(self):
        """irap pattern must match 'irap_2021'."""
        filename = "irap_2021"
        matched = any(
            re.search(p, filename, re.IGNORECASE)
            for p in FILENAME_PATTERNS["irap"]
        )
        assert matched, (
            f"No irap pattern matched '{filename}'. "
            f"Patterns: {FILENAME_PATTERNS['irap']}"
        )

    def test_irap_pattern_matches_da_cassetto(self):
        """irap pattern must match 'irap_da_cassetto_2023__redd__2022'."""
        filename = "irap_da_cassetto_2023__redd__2022"
        matched = any(
            re.search(p, filename, re.IGNORECASE)
            for p in FILENAME_PATTERNS["irap"]
        )
        assert matched, (
            f"No irap pattern matched '{filename}'. "
            f"Patterns: {FILENAME_PATTERNS['irap']}"
        )


# ------------------------------------------------------------------ #
# 4. classifica_per_entita
# ------------------------------------------------------------------ #

class TestClassificaPerEntita:
    """Verify entity grouping from classification dicts."""

    SAMPLE = [
        {
            "file": "Bilancio_depositato_2023.pdf",
            "tipo": "bilancio",
            "anno": 2023,
            "confidenza": 0.8,
        },
        {
            "file": "RPF_2020_Ciardiello_Gianluca.pdf",
            "tipo": "rpf",
            "anno": 2020,
            "confidenza": 0.8,
        },
        {
            "file": "RSC_2020___ISA_2020_AFG_FARMA_SRL.pdf",
            "tipo": "rsc",
            "anno": 2020,
            "confidenza": 0.8,
        },
        {
            "file": "20250620_VISURA_AFG_Farma_Srl.pdf",
            "tipo": "visura",
            "anno": None,
            "confidenza": 0.8,
        },
    ]

    def test_groups_into_correct_entities(self):
        result = classifica_per_entita(self.SAMPLE)

        # RPF with "Ciardiello_Gianluca" -> "Gianluca Ciardiello (PF)"
        assert "Gianluca Ciardiello (PF)" in result, (
            f"Expected 'Gianluca Ciardiello (PF)' in result keys: {list(result.keys())}"
        )
        pf_files = [d["file"] for d in result["Gianluca Ciardiello (PF)"]]
        assert "RPF_2020_Ciardiello_Gianluca.pdf" in pf_files

        # RSC and Visura with "AFG" -> "AFG Farma Srl"
        assert "AFG Farma Srl" in result, (
            f"Expected 'AFG Farma Srl' in result keys: {list(result.keys())}"
        )
        afg_files = [d["file"] for d in result["AFG Farma Srl"]]
        assert "RSC_2020___ISA_2020_AFG_FARMA_SRL.pdf" in afg_files
        assert "20250620_VISURA_AFG_Farma_Srl.pdf" in afg_files

    def test_no_documents_lost(self):
        """All input documents must appear in exactly one bucket."""
        result = classifica_per_entita(self.SAMPLE)
        all_files = [
            d["file"] for docs in result.values() for d in docs
        ]
        assert len(all_files) == len(self.SAMPLE)


# ------------------------------------------------------------------ #
# 5. rileva_tipo_entita
# ------------------------------------------------------------------ #

class TestRilevaTipoEntita:
    """Verify entity type detection from name strings."""

    def test_srl(self):
        assert rileva_tipo_entita("Ciardiello Holding Srl") == "SRL"

    def test_sas(self):
        assert rileva_tipo_entita("CG Rappresentanze SAS") == "SAS"

    def test_pf(self):
        assert rileva_tipo_entita("Gianluca Ciardiello (PF)") == "PF"


# ------------------------------------------------------------------ #
# 6. rileva_settore_cndcec
# ------------------------------------------------------------------ #

class TestRilevaSettoreCndcec:
    """Verify CNDCEC sector mapping from entity name."""

    def test_farma_is_G(self):
        assert rileva_settore_cndcec("AFG Farma Srl") == "G"

    def test_holding_is_K(self):
        assert rileva_settore_cndcec("Ciardiello Holding Srl") == "K"

    def test_building_is_F(self):
        assert rileva_settore_cndcec("Ciardiello Building SAS") == "F"
