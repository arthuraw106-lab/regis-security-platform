"""Embedding generation pipeline for concept versions."""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import (
    ConceptVersion,
    Embedding,
    EmbeddingOwnerKind,
    EmbeddingStatus,
    KnowledgeConcept,
)

logger = logging.getLogger(__name__)


@dataclass
class EmbeddingConfig:
    """Configuration for embedding generation."""
    model: str = "text-embedding-3-large"
    dimension: int = 3072
    batch_size: int = 10
    max_retries: int = 3
    retry_delay: float = 2.0


class EmbeddingGenerator:
    """Generate embeddings using configured provider."""

    def __init__(self, config: EmbeddingConfig | None = None):
        self.config = config or EmbeddingConfig()
        self._provider = None

    async def initialize(self) -> None:
        """Initialize the embedding provider."""
        import os
        # Disable tqdm progress bars to avoid broken pipe in subprocesses
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        os.environ.setdefault("TRANSFORMERS_NO_PROGRESS_BAR", "1")
        
        provider_type = os.getenv("EMBEDDING_PROVIDER", "openai").lower()

        if provider_type == "openai":
            from openai import AsyncOpenAI
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY not set for OpenAI embedding provider")
            self._provider = AsyncOpenAI(api_key=api_key)
            self.config.model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large")
            self.config.dimension = 3072 if "3-large" in self.config.model else 1536
        elif provider_type == "local":
            # Local model using sentence-transformers
            from sentence_transformers import SentenceTransformer
            model_name = os.getenv("LOCAL_EMBEDDING_MODEL", "all-MiniLM-L6-v2")
            self._provider = SentenceTransformer(model_name, device="cpu")
            self.config.model = model_name
            self.config.dimension = self._provider.get_embedding_dimension()
        else:
            raise ValueError(f"Unknown embedding provider: {provider_type}")

    async def generate(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        if self._provider is None:
            await self.initialize()

        if hasattr(self._provider, "embeddings"):
            # OpenAI client
            response = await self._provider.embeddings.create(
                model=self.config.model,
                input=text,
                dimensions=self.config.dimension,
            )
            return response.data[0].embedding
        elif hasattr(self._provider, "encode"):
            # sentence-transformers
            return self._provider.encode(text, convert_to_tensor=False, show_progress_bar=False).tolist()
        else:
            raise NotImplementedError("Provider does not support embeddings")

    async def generate_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        if self._provider is None:
            await self.initialize()

        if hasattr(self._provider, "embeddings"):
            response = await self._provider.embeddings.create(
                model=self.config.model,
                input=texts,
                dimensions=self.config.dimension,
            )
            return [d.embedding for d in response.data]
        elif hasattr(self._provider, "encode"):
            # sentence-transformers
            return self._provider.encode(texts, convert_to_tensor=False, show_progress_bar=False).tolist()
        else:
            raise NotImplementedError("Provider does not support batch embeddings")


class EmbeddingPipeline:
    """Pipeline to generate and store embeddings for approved concept versions."""

    def __init__(
        self,
        db: AsyncSession,
        generator: EmbeddingGenerator | None = None,
        config: EmbeddingConfig | None = None,
    ):
        self.db = db
        self.generator = generator or EmbeddingGenerator(config)
        self.config = config or EmbeddingConfig()

    async def process_approved_versions(self, org_id: UUID | None = None, limit: int = 100) -> dict[str, Any]:
        """Find approved versions without embeddings and generate them."""
        await self.generator.initialize()

        stmt = (
            select(ConceptVersion)
            .options(selectinload(ConceptVersion.concept))
            .join(KnowledgeConcept, ConceptVersion.concept_id == KnowledgeConcept.id)
            .where(
                ConceptVersion.status == "approved",
                ~ConceptVersion.id.in_(
                    select(Embedding.owner_id).where(
                        Embedding.owner_kind == EmbeddingOwnerKind.CONCEPT_VERSION,
                        Embedding.status == EmbeddingStatus.CURRENT,
                    )
                ),
            )
            .order_by(ConceptVersion.approved_at.desc().nullslast())
        )

        if org_id:
            stmt = stmt.where(KnowledgeConcept.org_id == org_id)

        stmt = stmt.limit(limit)

        result = await self.db.execute(stmt)
        versions = result.scalars().all()

        if not versions:
            return {"processed": 0, "failed": 0, "skipped": 0, "message": "No versions need embeddings"}

        # Prepare texts for batch generation
        texts = []
        version_map = {}
        version_org_map = {}  # version_id -> org_id
        for v in versions:
            text = self._build_version_text(v)
            if text.strip():
                texts.append(text)
                version_map[len(texts) - 1] = v.id
                version_org_map[v.id] = v.concept.org_id

        if not texts:
            return {"processed": 0, "failed": 0, "skipped": len(versions), "message": "No text content to embed"}

        # Generate embeddings in batches
        processed = 0
        failed = 0
        errors = []

        for i in range(0, len(texts), self.config.batch_size):
            batch_texts = texts[i:i + self.config.batch_size]
            batch_indices = list(range(i, min(i + self.config.batch_size, len(texts))))

            try:
                embeddings = await self.generator.generate_batch(batch_texts)
                await self._store_embeddings(batch_indices, embeddings, version_map, version_org_map)
                processed += len(batch_texts)
            except Exception as e:
                logger.error(f"Batch embedding failed: {e}")
                failed += len(batch_texts)
                errors.append(str(e))

        await self.db.commit()

        return {
            "processed": processed,
            "failed": failed,
            "skipped": len(versions) - processed - failed,
            "errors": errors[:10],  # Limit error list
        }

    def _build_version_text(self, version: ConceptVersion) -> str:
        """Build combined text representation of a version for embedding."""
        parts = []

        if version.explanation_en:
            parts.append(f"Definition (EN): {version.explanation_en}")
        if version.explanation_fa:
            parts.append(f"تعریف (FA): {version.explanation_fa}")
        if version.technical_explanation:
            parts.append(f"Technical: {version.technical_explanation}")
        if version.practical_context:
            parts.append(f"Context: {version.practical_context}")
        if version.original_definition:
            parts.append(f"Original: {version.original_definition}")

        # Add examples
        if version.examples:
            for k, v in version.examples.items():
                if isinstance(v, str):
                    parts.append(f"Example ({k}): {v}")

        return "\n\n".join(parts)

    async def _store_embeddings(
        self,
        batch_indices: list[int],
        embeddings: list[list[float]],
        version_map: dict[int, UUID],
        version_org_map: dict[UUID, UUID],
    ) -> None:
        """Store generated embeddings in database."""
        import hashlib
        for idx, embedding in zip(batch_indices, embeddings):
            version_id = version_map[idx]
            org_id = version_org_map.get(version_id)

            # Build text again to compute hash
            result = await self.db.execute(
                select(ConceptVersion).where(ConceptVersion.id == version_id)
            )
            version = result.scalar_one()
            text = self._build_version_text(version)
            content_hash = hashlib.sha256(text.encode()).digest()

            # Mark any existing embeddings as stale
            stmt = select(Embedding).where(
                Embedding.owner_kind == EmbeddingOwnerKind.CONCEPT_VERSION,
                Embedding.owner_id == version_id,
                Embedding.status == EmbeddingStatus.CURRENT,
            )
            result = await self.db.execute(stmt)
            for old_emb in result.scalars().all():
                old_emb.status = EmbeddingStatus.STALE

            # Create new embedding
            new_emb = Embedding(
                org_id=org_id,
                owner_kind=EmbeddingOwnerKind.CONCEPT_VERSION,
                owner_id=version_id,
                chunk_no=0,
                content_hash=content_hash,
                embedding_model=self.generator.config.model,
                dimension=len(embedding),
                vector=embedding,
                lang="en",
                status=EmbeddingStatus.CURRENT,
            )
            self.db.add(new_emb)

    async def regenerate_for_version(self, version_id: UUID) -> bool:
        """Regenerate embedding for a specific version."""
        await self.generator.initialize()

        result = await self.db.execute(
            select(ConceptVersion).where(ConceptVersion.id == version_id)
        )
        version = result.scalar_one_or_none()
        if not version:
            return False

        text = self._build_version_text(version)
        if not text.strip():
            return False

        try:
            embedding = await self.generator.generate(text)

            # Mark old as stale
            stmt = select(Embedding).where(
                Embedding.owner_kind == EmbeddingOwnerKind.CONCEPT_VERSION,
                Embedding.owner_id == version_id,
                Embedding.status == EmbeddingStatus.CURRENT,
            )
            result = await self.db.execute(stmt)
            for old_emb in result.scalars().all():
                old_emb.status = EmbeddingStatus.STALE

            # Create new
            new_emb = Embedding(
                org_id=None,
                owner_kind=EmbeddingOwnerKind.CONCEPT_VERSION,
                owner_id=version_id,
                chunk_no=0,
                embedding_model=self.generator.config.model,
                dimension=len(embedding),
                lang="en",
                status=EmbeddingStatus.CURRENT,
            )
            new_emb.embedding = embedding
            self.db.add(new_emb)
            await self.db.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to regenerate embedding for {version_id}: {e}")
            await self.db.rollback()
            return False


async def run_embedding_pipeline(db: AsyncSession, org_id: UUID | None = None) -> dict[str, Any]:
    """Convenience function to run the embedding pipeline."""
    pipeline = EmbeddingPipeline(db)
    return await pipeline.process_approved_versions(org_id=org_id)