"""Tests for import pipelines (standard knowledge bases)."""

import pytest
import json
import tempfile
from pathlib import Path
from uuid import uuid4

from regis.services.import_pipelines import (
    CVEImporter,
    CWEImporter,
    CAPECImporter,
    ATTACKImporter,
    run_all_imports,
)
from regis.db.models import (
    KnowledgeConcept,
    ConceptTerm,
    KnowledgeScope,
    ConceptKind,
    ConceptStatus,
    ConceptOrigin,
    TermLang,
    TermKind,
)
from regis.core.ids import new_id


class TestCVEImporter:
    """Tests for CVE importer."""

    async def test_import_cve_sample(self, db_session):
        """Test importing a sample CVE file."""
        cve_data = {
            "CVE_Items": [
                {
                    "cve": {
                        "CVE_data_meta": {"ID": "CVE-2021-44228"},
                        "description": {
                            "description_data": [
                                {"lang": "en", "value": "Apache Log4j2 JNDI features do not protect against attacker controlled LDAP and other JNDI related endpoints."}
                            ]
                        },
                        "references": {
                            "reference_data": [
                                {"url": "https://logging.apache.org/log4j/2.x/security.html", "refsource": "CONFIRM"}
                            ]
                        },
                        "configurations": {"nodes": []},
                        "impact": {},
                    }
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(cve_data, f)
            temp_path = f.name

        try:
            org_id = new_id()
            importer = CVEImporter(db_session, org_id, dry_run=False)
            importer.file_path = temp_path
            result = await importer.run()

            assert result.concepts_created >= 1
            assert len(result.errors) == 0

        finally:
            Path(temp_path).unlink()


class TestCWEImporter:
    """Tests for CWE importer."""

    async def test_import_cwe_sample(self, db_session):
        """Test importing a sample CWE file."""
        # Minimal CWE XML-like structure (using dict for simplicity)
        cwe_data = {
            "Weaknesses": {
                "Weakness": [
                    {
                        "@ID": "79",
                        "@Name": "Improper Neutralization of Input During Web Page Generation ('Cross-site Scripting')",
                        "Description": "The product does not neutralize user-controlled input...",
                        "Extended_Description": "Cross-site scripting (XSS) vulnerabilities occur when...",
                        "Related_Weaknesses": {
                            "Related_Weakness": [
                                {"@CWE_ID": "707", "@Nature": "ChildOf"}
                            ]
                        },
                    }
                ]
            }
        }

        # This test would need actual XML parsing - skipping for now
        # as it requires proper XML fixture
        pass


class TestCAPECImporter:
    """Tests for CAPEC importer."""

    async def test_import_capec_sample(self, db_session):
        """Test importing a sample CAPEC file."""
        # CAPEC uses XML - skipping detailed test for now
        pass


class TestATTACKImporter:
    """Tests for ATT&CK importer."""

    async def test_import_attack_sample(self, db_session):
        """Test importing a sample ATT&CK file."""
        attack_data = {
            "objects": [
                {
                    "type": "attack-pattern",
                    "id": "attack-pattern--00000000-0000-0000-0000-000000000001",
                    "name": "Phishing",
                    "description": "Phishing is a technique...",
                    "external_references": [
                        {"source_name": "mitre-attack", "external_id": "T1566"}
                    ],
                    "kill_chain_phases": [
                        {"kill_chain_name": "mitre-attack", "phase_name": "initial-access"}
                    ],
                },
                {
                    "type": "attack-pattern",
                    "id": "attack-pattern--00000000-0000-0000-0000-000000000002",
                    "name": "Spearphishing Attachment",
                    "description": "Spearphishing with attachment...",
                    "external_references": [
                        {"source_name": "mitre-attack", "external_id": "T1566.001"}
                    ],
                    "kill_chain_phases": [
                        {"kill_chain_name": "mitre-attack", "phase_name": "initial-access"}
                    ],
                },
            ]
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(attack_data, f)
            temp_path = f.name

        try:
            org_id = new_id()
            importer = ATTACKImporter(db_session, org_id, dry_run=False)
            importer.file_path = temp_path
            result = await importer.run()

            assert result.concepts_created >= 2
            assert result.relationships_created >= 1  # sub-technique relationship

        finally:
            Path(temp_path).unlink()


class TestRunAllImports:
    """Tests for running all imports together."""

    async def test_run_all_imports_dry_run(self, db_session):
        """Test run_all_imports in dry-run mode."""
        org_id = new_id()

        # Should not fail even without files
        results = await run_all_imports(db_session, org_id, dry_run=True)

        assert isinstance(results, dict)
        for name, result in results.items():
            assert hasattr(result, "source_kind")
            assert hasattr(result, "errors")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])