"""Import pipelines for standard knowledge bases (CVE, CWE, CAPEC, ATT&CK)."""

from __future__ import annotations

import csv
import json
import logging
import os
import re
import zipfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from regis.core.ids import new_id
from regis.db.models import (
    ConceptReference,
    ConceptRelationship,
    ConceptTerm,
    ConceptVersion,
    ConceptVersionCreatedByKind,
    ConceptVersionStatus,
    ConceptOrigin,
    ConceptStatus,
    Embedding,
    EmbeddingOwnerKind,
    EmbeddingStatus,
    KnowledgeConcept,
    KnowledgeFlag,
    KnowledgeFlagKind,
    KnowledgeFlagState,
    KnowledgeScope,
    KnowledgeSource,
    KnowledgeSourceKind,
    KnowledgeSourceReliability,
    KnowledgeSourceStatus,
    RelationshipType,
    RelationshipStatus,
    RelationshipConfidence,
    TermKind,
    TermLang,
)

logger = logging.getLogger(__name__)


@dataclass
class ImportResult:
    """Result of an import operation."""
    source_kind: str
    concepts_created: int = 0
    concepts_updated: int = 0
    terms_created: int = 0
    versions_created: int = 0
    relationships_created: int = 0
    sources_created: int = 0
    errors: list[str] = field(default_factory=list)


class BaseImporter(ABC):
    """Base class for knowledge base importers."""

    def __init__(
        self,
        db: AsyncSession,
        org_id: UUID,
        source_id: UUID | None = None,
        dry_run: bool = False,
    ):
        self.db = db
        self.org_id = org_id
        self.source_id = source_id
        self.dry_run = dry_run
        self.result = ImportResult(source_kind=self.kind)
        self._source = None

    @property
    @abstractmethod
    def kind(self) -> KnowledgeSourceKind:
        """Source kind identifier."""
        pass

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Human-readable source name."""
        pass

    @property
    @abstractmethod
    def source_url(self) -> str:
        """Official source URL."""
        pass

    async def get_or_create_source(self, version: str | None = None) -> KnowledgeSource:
        """Get or create the knowledge source record."""
        if self._source:
            return self._source

        stmt = select(KnowledgeSource).where(
            KnowledgeSource.org_id == self.org_id,
            KnowledgeSource.kind == self.kind,
        )
        result = await self.db.execute(stmt)
        source = result.scalar_one_or_none()

        if not source:
            source = KnowledgeSource(
                id=new_id(),
                org_id=self.org_id,
                kind=self.kind,
                title=self.source_name,
                publisher=self.source_name,
                url=self.source_url,
                identifier=version,
                reliability=KnowledgeSourceReliability.AUTHORITATIVE,
                status=KnowledgeSourceStatus.ACTIVE,
            )
            self.db.add(source)
            self.result.sources_created += 1
        else:
            source.snapshot_ref = f"version:{version}"
            source.last_verified_at = datetime.utcnow()

        await self.db.flush()
        self._source = source
        return source

    async def get_or_create_concept(
        self,
        identifier: str,
        slug: str,
        concept_kind: str,
        category: str | None = None,
    ) -> tuple[KnowledgeConcept, bool]:
        """Get existing concept or create new one. Returns (concept, is_new)."""
        stmt = select(KnowledgeConcept).where(
            KnowledgeConcept.org_id == self.org_id,
            KnowledgeConcept.slug == slug,
        )
        result = await self.db.execute(stmt)
        concept = result.scalar_one_or_none()

        if concept:
            return concept, False

        concept = KnowledgeConcept(
            id=new_id(),
            org_id=self.org_id,
            slug=slug,
            concept_kind=concept_kind,
            category=category,
            scope=KnowledgeScope.GLOBAL_CURATED,
            status=ConceptStatus.PUBLISHED,
            current_version_id=None,
            canonical_key=slug,
        )
        self.db.add(concept)
        self.result.concepts_created += 1
        return concept, True

    async def create_term(
        self,
        concept_id: UUID,
        lang: TermLang,
        kind: TermKind,
        text: str,
    ) -> ConceptTerm:
        """Create a term for a concept."""
        # Check for exact duplicate
        stmt = select(ConceptTerm).where(
            ConceptTerm.concept_id == concept_id,
            ConceptTerm.lang == lang,
            ConceptTerm.kind == kind,
            ConceptTerm.text == text,
        )
        result = await self.db.execute(stmt)
        if result.scalar_one_or_none():
            return None

        # Check for existing term with same concept_id + lang (SQLite constraint)
        stmt = select(ConceptTerm).where(
            ConceptTerm.concept_id == concept_id,
            ConceptTerm.lang == lang,
        )
        result = await self.db.execute(stmt)
        existing_term = result.scalar_one_or_none()

        if existing_term:
            # Priority: PREFERRED > ABBREVIATION > ALTERNATIVE > others
            kind_priority = {
                TermKind.PREFERRED: 4,
                TermKind.ABBREVIATION: 3,
                TermKind.ALTERNATIVE: 2,
            }
            existing_priority = kind_priority.get(existing_term.kind, 1)
            new_priority = kind_priority.get(kind, 1)

            if new_priority <= existing_priority:
                # Existing term has equal or higher priority, skip new term
                return None
            else:
                # New term has higher priority, replace existing
                await self.db.delete(existing_term)
                self.result.terms_created -= 1

        # Normalize text for text_normalized field
        text_normalized = text.lower().strip()

        term = ConceptTerm(
            concept_id=concept_id,
            lang=lang,
            kind=kind,
            text=text,
            text_normalized=text_normalized,
        )
        self.db.add(term)
        self.result.terms_created += 1
        return term

    async def create_version(
        self,
        concept_id: UUID,
        explanation_en: str | None = None,
        explanation_fa: str | None = None,
        technical_explanation: str | None = None,
        practical_context: str | None = None,
        original_definition: str | None = None,
        examples: dict | None = None,
        change_summary: str | None = None,
    ) -> ConceptVersion:
        """Create a new version for a concept."""
        # Get next version number
        stmt = select(func.max(ConceptVersion.version_no)).where(
            ConceptVersion.concept_id == concept_id
        )
        result = await self.db.execute(stmt)
        max_version = result.scalar() or 0

        version = ConceptVersion(
            id=new_id(),
            concept_id=concept_id,
            version_no=max_version + 1,
            explanation_en=explanation_en,
            explanation_fa=explanation_fa,
            technical_explanation=technical_explanation,
            practical_context=practical_context,
            original_definition=original_definition,
            examples=examples or {},
            change_summary=change_summary,
            created_by_kind=ConceptVersionCreatedByKind.IMPORT,
            status=ConceptVersionStatus.APPROVED,
            approved_at=datetime.utcnow(),
        )
        self.db.add(version)
        self.result.versions_created += 1
        return version

    async def create_reference(
        self,
        version_id: UUID,
        source_id: UUID,
        locator: str | None = None,
        support: str = "definition",
    ) -> ConceptReference:
        """Create a reference from version to source."""
        ref = ConceptReference(
            concept_version_id=version_id,
            source_id=source_id,
            locator=locator,
            support=support,
        )
        self.db.add(ref)
        return ref

    async def create_relationship(
        self,
        from_concept_id: UUID,
        to_concept_id: UUID,
        rel_type: RelationshipType,
        confidence: RelationshipConfidence = RelationshipConfidence.AUTHORITATIVE,
    ) -> ConceptRelationship | None:
        """Create a relationship between concepts."""
        # Check for duplicate
        stmt = select(ConceptRelationship).where(
            ConceptRelationship.from_concept_id == from_concept_id,
            ConceptRelationship.to_concept_id == to_concept_id,
            ConceptRelationship.rel_type == rel_type,
        )
        result = await self.db.execute(stmt)
        if result.scalar_one_or_none():
            return None

        rel = ConceptRelationship(
            id=new_id(),
            from_concept_id=from_concept_id,
            to_concept_id=to_concept_id,
            rel_type=rel_type,
            confidence=confidence,
            status=RelationshipStatus.APPROVED,
            created_by_kind=ConceptVersionCreatedByKind.IMPORT,
        )
        self.db.add(rel)
        self.result.relationships_created += 1
        return rel

    @abstractmethod
    async def fetch_data(self) -> Any:
        """Fetch raw data from source."""
        pass

    @abstractmethod
    async def process(self, data: Any) -> ImportResult:
        """Process fetched data into knowledge base."""
        pass

    async def run(self) -> ImportResult:
        """Run the full import pipeline."""
        logger.info(f"Starting import for {self.kind.value}")

        source = await self.get_or_create_source()
        data = await self.fetch_data()
        result = await self.process(data)

        if not self.dry_run:
            await self.db.commit()
            logger.info(f"Import completed: {result}")
        else:
            await self.db.rollback()
            logger.info(f"Dry run completed: {result}")

        return result


class CVEImporter(BaseImporter):
    """Import CVE data from NVD JSON feeds."""

    @property
    def kind(self) -> KnowledgeSourceKind:
        return KnowledgeSourceKind.CVE

    @property
    def source_name(self) -> str:
        return "National Vulnerability Database (NVD)"

    @property
    def source_url(self) -> str:
        return "https://nvd.nist.gov/vuln"

    async def fetch_data(self) -> list[dict]:
        """Fetch CVE data from NVD API or local file."""
        # Check for local file first
        feed_path = Path(os.getenv("CVE_FEED_PATH", "data/nvd/cve-1.1-recent.json"))
        if feed_path.exists():
            with open(feed_path) as f:
                data = json.load(f)
            return data.get("CVE_Items", [])

        # Otherwise fetch from NVD API (requires API key for bulk)
        api_key = os.getenv("NVD_API_KEY")
        if not api_key:
            logger.warning("NVD_API_KEY not set, skipping CVE import")
            return []

        async with httpx.AsyncClient(timeout=60.0) as client:
            params = {"apiKey": api_key, "resultsPerPage": 2000}
            resp = await client.get("https://services.nvd.nist.gov/rest/json/cves/2.0", params=params)
            resp.raise_for_status()
            return resp.json().get("vulnerabilities", [])

    async def process(self, data: list[dict]) -> ImportResult:
        """Process CVE items."""
        for item in data:
            try:
                cve_data = item.get("cve", item)  # Handle both NVD API formats

                cve_id = cve_data.get("id", cve_data.get("CVE_data_meta", {}).get("ID"))
                if not cve_id:
                    continue

                # Create concept
                slug = cve_id.lower().replace("-", "-")
                concept, is_new = await self.get_or_create_concept(
                    identifier=cve_id,
                    slug=slug,
                    concept_kind="vulnerability",
                    category="vulnerability",
                )

                if not is_new:
                    self.result.concepts_updated += 1

                # Add terms
                await self.create_term(concept.id, TermLang.EN, TermKind.PREFERRED, cve_id)
                await self.create_term(concept.id, TermLang.EN, TermKind.ALTERNATIVE, cve_id.replace("CVE-", ""))

                # Extract description
                descriptions = cve_data.get("descriptions", cve_data.get("description", {}).get("description_data", []))
                en_desc = next((d["value"] for d in descriptions if d.get("lang") == "en"), "")

                # Extract CVSS info
                metrics = cve_data.get("metrics", {})
                cvss_vector = ""
                if "cvssMetricV31" in metrics:
                    cvss_vector = metrics["cvssMetricV31"][0]["cvssData"]["vectorString"]
                elif "cvssMetricV30" in metrics:
                    cvss_vector = metrics["cvssMetricV30"][0]["cvssData"]["vectorString"]
                elif "cvssMetricV2" in metrics:
                    cvss_vector = metrics["cvssMetricV2"][0]["cvssData"]["vectorString"]

                # Create version
                version = await self.create_version(
                    concept_id=concept.id,
                    explanation_en=en_desc,
                    technical_explanation=f"CVSS Vector: {cvss_vector}" if cvss_vector else None,
                    original_definition=json.dumps(cve_data, ensure_ascii=False),
                    change_summary=f"{cve_id}: {en_desc[:100]}. Imported from NVD {datetime.utcnow().date()}",
                )

                # Reference
                await self.create_reference(version.id, self._source.id, locator=cve_id)

                # Update concept current_version
                concept.current_version_id = version.id

            except Exception as e:
                self.result.errors.append(f"CVE {cve_id}: {e}")
                logger.error(f"Failed to process CVE {cve_id}: {e}")

        return self.result


class CWEImporter(BaseImporter):
    """Import CWE data from MITRE XML/CSV."""

    @property
    def kind(self) -> KnowledgeSourceKind:
        return KnowledgeSourceKind.CWE

    @property
    def source_name(self) -> str:
        return "MITRE Common Weakness Enumeration"

    @property
    def source_url(self) -> str:
        return "https://cwe.mitre.org"

    async def fetch_data(self) -> list[dict]:
        """Fetch CWE data from MITRE CSV."""
        feed_path = Path(os.getenv("CWE_FEED_PATH", "data/mitre/cwe_catalog.csv"))
        if not feed_path.exists():
            logger.warning(f"CWE feed not found at {feed_path}")
            return []

        items = []
        with open(feed_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                items.append(row)
        return items

    async def process(self, data: list[dict]) -> ImportResult:
        """Process CWE entries."""
        cwe_map = {}  # ID -> concept_id

        # First pass: create all concepts
        for row in data:
            try:
                cwe_id = row.get("CWE-ID", "").strip()
                if not cwe_id or not cwe_id.startswith("CWE-"):
                    continue

                name = row.get("Name", "").strip()
                description = row.get("Description", "").strip()

                slug = f"cwe-{cwe_id[4:].lower()}"
                concept, is_new = await self.get_or_create_concept(
                    identifier=cwe_id,
                    slug=slug,
                    concept_kind="weakness",
                    category="weakness",
                )

                if not is_new:
                    self.result.concepts_updated += 1

                cwe_map[cwe_id] = concept.id

                # Terms
                await self.create_term(concept.id, TermLang.EN, TermKind.PREFERRED, cwe_id)
                await self.create_term(concept.id, TermLang.EN, TermKind.ALTERNATIVE, name)

                # Version
                version = await self.create_version(
                    concept_id=concept.id,
                    explanation_en=description,
                    original_definition=json.dumps(row, ensure_ascii=False),
                    change_summary=f"{cwe_id}: {name}. Imported from MITRE CWE {datetime.utcnow().date()}",
                )

                await self.create_reference(version.id, self._source.id, locator=cwe_id)
                concept.current_version_id = version.id

            except Exception as e:
                self.result.errors.append(f"CWE {cwe_id}: {e}")

        # Second pass: relationships (Related Weaknesses, etc.)
        for row in data:
            cwe_id = row.get("CWE-ID", "").strip()
            if cwe_id not in cwe_map:
                continue

            from_id = cwe_map[cwe_id]

            # Related weaknesses
            related = row.get("Related Weaknesses", "").strip()
            for rel_cwe in re.findall(r"CWE-\d+", related):
                if rel_cwe in cwe_map:
                    await self.create_relationship(
                        from_concept_id=from_id,
                        to_concept_id=cwe_map[rel_cwe],
                        rel_type=RelationshipType.RELATED_TO,
                    )

        return self.result


class CAPECImporter(BaseImporter):
    """Import CAPEC data from MITRE."""

    @property
    def kind(self) -> KnowledgeSourceKind:
        return KnowledgeSourceKind.CAPEC

    @property
    def source_name(self) -> str:
        return "MITRE Common Attack Pattern Enumeration and Classification"

    @property
    def source_url(self) -> str:
        return "https://capec.mitre.org"

    async def fetch_data(self) -> list[dict]:
        """Fetch CAPEC data from MITRE JSON."""
        feed_path = Path(os.getenv("CAPEC_FEED_PATH", "data/capec/capec_catalog.json"))
        if not feed_path.exists():
            logger.warning(f"CAPEC feed not found at {feed_path}")
            return []

        with open(feed_path, encoding="utf-8") as f:
            data = json.load(f)
        return data.get("capec_catalog", [])

    async def process(self, data: list[dict]) -> ImportResult:
        """Process CAPEC entries."""
        capec_map = {}

        for row in data:
            try:
                capec_id = row.get("id", "").strip()
                if not capec_id or not capec_id.startswith("CAPEC-"):
                    continue

                name = row.get("name", "").strip()
                description = row.get("description", "").strip()

                slug = f"capec-{capec_id[6:].lower()}"
                concept, is_new = await self.get_or_create_concept(
                    identifier=capec_id,
                    slug=slug,
                    concept_kind="attack_pattern",
                    category="attack_pattern",
                )

                if not is_new:
                    self.result.concepts_updated += 1

                capec_map[capec_id] = concept.id

                await self.create_term(concept.id, TermLang.EN, TermKind.PREFERRED, capec_id)
                await self.create_term(concept.id, TermLang.EN, TermKind.ALTERNATIVE, name)

                version = await self.create_version(
                    concept_id=concept.id,
                    explanation_en=description,
                    original_definition=json.dumps(row, ensure_ascii=False),
                    change_summary=f"{capec_id}: {name}. Imported from MITRE CAPEC {datetime.utcnow().date()}",
                )

                await self.create_reference(version.id, self._source.id, locator=capec_id)
                concept.current_version_id = version.id

            except Exception as e:
                self.result.errors.append(f"CAPEC {capec_id}: {e}")

        # Relationships - related_weaknesses contains CWE IDs
        for row in data:
            capec_id = row.get("id", "").strip()
            if capec_id not in capec_map:
                continue

            from_id = capec_map[capec_id]

            # Related weaknesses (CWE IDs)
            related = row.get("related_weaknesses", [])
            for cwe_id in related:
                if cwe_id.startswith("CWE-"):
                    # Note: CWE concepts would need to be imported separately
                    # For now, we skip creating relationships to CWEs that may not exist yet
                    pass

        return self.result


class ATTACKImporter(BaseImporter):
    """Import MITRE ATT&CK data (Enterprise matrix)."""

    @property
    def kind(self) -> KnowledgeSourceKind:
        return KnowledgeSourceKind.ATTACK

    @property
    def source_name(self) -> str:
        return "MITRE ATT&CK Enterprise Matrix"

    @property
    def source_url(self) -> str:
        return "https://attack.mitre.org"

    async def fetch_data(self) -> dict:
        """Fetch ATT&CK data from MITRE STIX bundle or local JSON."""
        feed_path = Path(os.getenv("ATTACK_FEED_PATH", "data/mitre/enterprise-attack.json"))
        if feed_path.exists():
            with open(feed_path) as f:
                return json.load(f)

        # Fetch from MITRE ATT&CK STIX
        url = "https://raw.githubusercontent.com/mitre/cti/master/enterprise-attack/enterprise-attack.json"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()

    async def process(self, data: dict) -> ImportResult:
        """Process ATT&CK STIX bundle."""
        objects = data.get("objects", [])
        technique_map = {}  # technique_id -> concept_id
        tactic_map = {}  # tactic name -> concept_id

        # First pass: create tactics
        for obj in objects:
            if obj.get("type") == "x-mitre-tactic":
                tactic_name = obj.get("name", "").strip()
                short_name = obj.get("x_mitre_shortname", "").strip()
                external_id = next((r["external_id"] for r in obj.get("external_references", []) if r.get("source_name") == "mitre-attack"), None)

                if not external_id:
                    continue

                slug = f"attack-tactic-{short_name.lower()}"
                concept, is_new = await self.get_or_create_concept(
                    identifier=external_id,
                    slug=slug,
                    concept_kind="technique",
                    category="tactic",
                )

                if not is_new:
                    self.result.concepts_updated += 1

                tactic_map[short_name] = concept.id

                await self.create_term(concept.id, TermLang.EN, TermKind.PREFERRED, tactic_name)
                await self.create_term(concept.id, TermLang.EN, TermKind.ABBREVIATION, external_id)

                version = await self.create_version(
                    concept_id=concept.id,
                    explanation_en=obj.get("description", ""),
                    original_definition=json.dumps(obj, ensure_ascii=False),
                    change_summary=f"{external_id}: {tactic_name}. Imported from MITRE ATT&CK {datetime.utcnow().date()}",
                )

                await self.create_reference(version.id, self._source.id, locator=external_id)
                concept.current_version_id = version.id

        # Flush tactics before creating techniques that reference them
        await self.db.flush()

        # Second pass: create techniques
        for obj in objects:
            if obj.get("type") != "attack-pattern":
                continue

            external_id = next((r["external_id"] for r in obj.get("external_references", []) if r.get("source_name") == "mitre-attack"), None)
            if not external_id or not external_id.startswith("T"):
                continue

            name = obj.get("name", "").strip()
            description = obj.get("description", "").strip()
            tactics = obj.get("kill_chain_phases", [])

            slug = f"attack-technique-{external_id[1:].lower()}"
            concept, is_new = await self.get_or_create_concept(
                identifier=external_id,
                slug=slug,
                concept_kind="technique",
                category="technique",
            )

            if not is_new:
                self.result.concepts_updated += 1

            technique_map[external_id] = concept.id

            await self.create_term(concept.id, TermLang.EN, TermKind.PREFERRED, external_id)
            await self.create_term(concept.id, TermLang.EN, TermKind.ALTERNATIVE, name)

            version = await self.create_version(
                concept_id=concept.id,
                explanation_en=description,
                original_definition=json.dumps(obj, ensure_ascii=False),
                change_summary=f"{external_id}: {name}. Imported from MITRE ATT&CK {datetime.utcnow().date()}",
            )

            await self.create_reference(version.id, self._source.id, locator=external_id)
            concept.current_version_id = version.id

        # Flush techniques before creating relationships
        await self.db.flush()

        # Technique -> Tactic relationships (moved to third pass)
        for obj in objects:
            if obj.get("type") != "attack-pattern":
                continue

            external_id = next((r["external_id"] for r in obj.get("external_references", []) if r.get("source_name") == "mitre-attack"), None)
            if not external_id or not external_id.startswith("T"):
                continue

            concept_id = technique_map.get(external_id)
            if not concept_id:
                continue

            tactics = obj.get("kill_chain_phases", [])
            for phase in tactics:
                tactic_name = phase.get("phase_name", "")
                if tactic_name in tactic_map:
                    await self.create_relationship(
                        from_concept_id=concept_id,
                        to_concept_id=tactic_map[tactic_name],
                        rel_type=RelationshipType.INSTANCE_OF,
                    )

        # Fourth pass: sub-techniques and relationships
        for obj in objects:
            if obj.get("type") != "attack-pattern":
                continue

            external_id = next((r["external_id"] for r in obj.get("external_references", []) if r.get("source_name") == "mitre-attack"), None)
            if not external_id or external_id not in technique_map:
                continue

            from_id = technique_map[external_id]

            # Sub-techniques
            for ext_ref in obj.get("external_references", []):
                if ext_ref.get("source_name") == "mitre-attack":
                    sub_id = ext_ref.get("external_id", "")
                    if "." in sub_id and sub_id in technique_map:
                        await self.create_relationship(
                            from_concept_id=technique_map[sub_id],
                            to_concept_id=from_id,
                            rel_type=RelationshipType.INSTANCE_OF,
                        )

        return self.result


async def run_all_imports(
    db: AsyncSession,
    org_id: UUID,
    sources: list[str] | None = None,
    dry_run: bool = False,
) -> dict[str, ImportResult]:
    """Run all configured imports."""
    all_importers = {
        "cve": CVEImporter,
        "cwe": CWEImporter,
        "capec": CAPECImporter,
        "attack": ATTACKImporter,
    }

    if sources:
        importers = {k: v for k, v in all_importers.items() if k in sources}
    else:
        importers = all_importers

    results = {}
    for name, importer_class in importers.items():
        try:
            importer = importer_class(db, org_id, dry_run=dry_run)
            results[name] = await importer.run()
        except Exception as e:
            logger.error(f"Import {name} failed: {e}")
            results[name] = ImportResult(source_kind=name, errors=[str(e)])

    return results