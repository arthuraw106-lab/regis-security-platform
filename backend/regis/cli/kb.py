"""CLI commands for knowledge base management."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from uuid import UUID

import click
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from regis.db.session import get_session_factory
from regis.db.models import (
    Organization,
    KnowledgeConcept,
    ConceptTerm,
    ConceptVersion,
    ConceptRelationship,
    ConceptReference,
    KnowledgeSource,
)
from regis.services.embedding_pipeline import run_embedding_pipeline
from regis.services.import_pipelines import run_all_imports


async def get_org(session: AsyncSession, org_id: str | None) -> Organization:
    """Get organization by ID or first available."""
    if org_id:
        org = await session.get(Organization, UUID(org_id))
        if not org:
            raise click.ClickException(f"Organization {org_id} not found")
        return org

    # Get first org
    result = await session.execute(select(Organization).limit(1))
    org = result.scalar_one_or_none()
    if not org:
        raise click.ClickException("No organizations found. Create one first.")
    return org


@click.group()
def kb():
    """Knowledge base management commands."""
    pass


@kb.command()
@click.option("--org-id", help="Organization ID (defaults to first org)")
@click.option("--source", "sources", multiple=True, help="Sources to import (cve, cwe, capec, attack)")
@click.option("--dry-run", is_flag=True, help="Run without committing changes")
def import_kb(org_id: str | None, sources: tuple[str], dry_run: bool):
    """Import standard knowledge bases (CVE, CWE, CAPEC, ATT&CK)."""

    async def _run() -> None:
        session_factory = get_session_factory()
        async with session_factory() as session:
            org = await get_org(session, org_id)
            click.echo(f"Importing into organization: {org.name} ({org.id})")

            source_list = list(sources) if sources else None
            results = await run_all_imports(session, org.id, sources=source_list, dry_run=dry_run)

            for name, result in results.items():
                click.echo(f"\n{name.upper()}:")
                click.echo(f"  Concepts created: {result.concepts_created}")
                click.echo(f"  Concepts updated: {result.concepts_updated}")
                click.echo(f"  Terms created: {result.terms_created}")
                click.echo(f"  Versions created: {result.versions_created}")
                click.echo(f"  Relationships created: {result.relationships_created}")
                click.echo(f"  Sources created: {result.sources_created}")
                if result.errors:
                    click.echo(f"  Errors: {len(result.errors)}")
                    for err in result.errors[:5]:
                        click.echo(f"    - {err}")
                    if len(result.errors) > 5:
                        click.echo(f"    ... and {len(result.errors) - 5} more")

            if dry_run:
                click.echo("\nDry run completed - no changes committed.")

    asyncio.run(_run())


@kb.command()
@click.option("--org-id", help="Organization ID (defaults to first org)")
@click.option("--limit", default=100, help="Max versions to process")
def embed(org_id: str | None, limit: int):
    """Generate embeddings for approved concept versions."""

    async def _run() -> None:
        session_factory = get_session_factory()
        async with session_factory() as session:
            org = await get_org(session, org_id)
            click.echo(f"Generating embeddings for organization: {org.name} ({org.id})")

            result = await run_embedding_pipeline(session, org_id=org.id)

            click.echo(f"Processed: {result['processed']}")
            click.echo(f"Failed: {result['failed']}")
            click.echo(f"Skipped: {result['skipped']}")
            if result.get("errors"):
                click.echo(f"Errors: {len(result['errors'])}")
                for err in result["errors"][:5]:
                    click.echo(f"  - {err}")

    asyncio.run(_run())


@kb.command()
@click.option("--org-id", help="Organization ID (defaults to first org)")
@click.option("--status", default="published", help="Concept status to validate")
def validate_citations(org_id: str | None, status: str):
    """Validate citations for all concepts in organization."""

    async def _run() -> None:
        from regis.services.search_service import CitationValidator

        session_factory = get_session_factory()
        async with session_factory() as session:
            org = await get_org(session, org_id)
            click.echo(f"Validating citations for organization: {org.name} ({org.id})")

            validator = CitationValidator(session)
            results = await validator.validate_org_concepts(org.id, status=status)

            total_citations = sum(r.total_citations for r in results)
            total_valid = sum(r.valid_citations for r in results)
            total_invalid = sum(r.invalid_citations for r in results)

            click.echo(f"\nValidated {len(results)} concept versions")
            click.echo(f"Total citations: {total_citations}")
            click.echo(f"Valid: {total_valid}")
            click.echo(f"Invalid: {total_invalid}")

            # Show issues
            issues_found = [r for r in results if r.issues]
            if issues_found:
                click.echo(f"\nVersions with issues: {len(issues_found)}")
                for r in issues_found[:10]:
                    click.echo(f"  {r.version_id}: {len(r.issues)} issues")
                    for issue in r.issues[:3]:
                        click.echo(f"    - {issue}")
                    if len(r.issues) > 3:
                        click.echo(f"    ... and {len(r.issues) - 3} more")

    asyncio.run(_run())


@kb.command()
@click.argument("concept_id")
def show_concept(concept_id: str):
    """Show concept details with terms, versions, relationships."""

    async def _run() -> None:
        session_factory = get_session_factory()
        async with session_factory() as session:
            result = await session.execute(
                select(KnowledgeConcept)
                .options(
                    selectinload(KnowledgeConcept.terms),
                    selectinload(KnowledgeConcept.current_version),
                )
                .where(KnowledgeConcept.id == UUID(concept_id))
            )
            concept = result.scalar_one_or_none()

            if not concept:
                click.echo(f"Concept {concept_id} not found")
                return

            click.echo(f"Concept: {concept.slug} ({concept.id})")
            click.echo(f"  Kind: {concept.concept_kind}")
            click.echo(f"  Category: {concept.category}")
            click.echo(f"  Scope: {concept.scope}")
            click.echo(f"  Status: {concept.status}")

            click.echo("\nTerms:")
            for term in concept.terms:
                click.echo(f"  [{term.lang.value}] {term.kind.value}: {term.text}")

            if concept.current_version:
                v = concept.current_version
                click.echo(f"\nCurrent Version: v{v.version_no} ({v.id})")
                click.echo(f"  Status: {v.status}")
                click.echo(f"  Title: {v.title}")
                if v.explanation_en:
                    click.echo(f"  Explanation (EN): {v.explanation_en[:200]}...")
                if v.explanation_fa:
                    click.echo(f"  Explanation (FA): {v.explanation_fa[:200]}...")

                # References
                ref_result = await session.execute(
                    select(ConceptReference, KnowledgeSource)
                    .join(KnowledgeSource, ConceptReference.source_id == KnowledgeSource.id)
                    .where(ConceptReference.concept_version_id == v.id)
                )
                for ref, source in ref_result.all():
                    click.echo(f"  Reference: {source.title} ({source.kind.value}) - {ref.locator or 'N/A'}")

            # Relationships
            rel_result = await session.execute(
                select(ConceptRelationship, KnowledgeConcept)
                .join(KnowledgeConcept, ConceptRelationship.to_concept_id == KnowledgeConcept.id)
                .where(ConceptRelationship.from_concept_id == concept.id)
            )
            click.echo("\nOutgoing Relationships:")
            for rel, target in rel_result.all():
                click.echo(f"  {rel.rel_type.value} -> {target.slug} ({target.id}) [{rel.confidence.value}]")

            rel_result = await session.execute(
                select(ConceptRelationship, KnowledgeConcept)
                .join(KnowledgeConcept, ConceptRelationship.from_concept_id == KnowledgeConcept.id)
                .where(ConceptRelationship.to_concept_id == concept.id)
            )
            click.echo("\nIncoming Relationships:")
            for rel, source in rel_result.all():
                click.echo(f"  {rel.rel_type.value} <- {source.slug} ({source.id}) [{rel.confidence.value}]")

    asyncio.run(_run())


if __name__ == "__main__":
    kb()