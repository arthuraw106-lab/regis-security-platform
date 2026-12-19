"""Provider credentials management service."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.core.credential_encryption import (
    CredentialEnvelope,
    EncryptedCredential,
    get_credential_envelope,
)
from regis.db.models import ProviderCredential


class ProviderCredentialService:
    """Service for managing encrypted provider credentials."""

    def __init__(self, envelope: CredentialEnvelope | None = None):
        self.envelope = envelope or get_credential_envelope()

    async def store_credential(
        self,
        db: AsyncSession,
        project_id: UUID | str,
        provider_id: str,
        api_key: str,
        label: str | None = None,
    ) -> ProviderCredential:
        """Encrypt and store a provider credential."""
        encrypted = await self.envelope.encrypt(api_key)
        encrypted_dict = CredentialEnvelope.to_dict(encrypted)

        credential = ProviderCredential(
            project_id=str(project_id),
            provider_id=provider_id,
            encrypted_credential=encrypted_dict,
            label=label,
        )
        db.add(credential)
        await db.commit()
        await db.refresh(credential)
        return credential

    async def get_credential(
        self,
        db: AsyncSession,
        project_id: UUID | str,
        provider_id: str,
        label: str | None = None,
    ) -> str | None:
        """Retrieve and decrypt a provider credential."""
        query = select(ProviderCredential).where(
            ProviderCredential.project_id == str(project_id),
            ProviderCredential.provider_id == provider_id,
        )
        if label is not None:
            query = query.where(ProviderCredential.label == label)
        else:
            query = query.where(ProviderCredential.label.is_(None))
        
        result = await db.execute(query)
        credential = result.scalar_one_or_none()
        
        if credential is None:
            return None
        
        encrypted = CredentialEnvelope.from_dict(credential.encrypted_credential)
        return await self.envelope.decrypt(encrypted)

    async def list_credentials(
        self,
        db: AsyncSession,
        project_id: UUID | str,
    ) -> list[ProviderCredential]:
        """List all credentials for a project (without decrypting)."""
        query = select(ProviderCredential).where(
            ProviderCredential.project_id == str(project_id)
        ).order_by(ProviderCredential.provider_id, ProviderCredential.label)
        result = await db.execute(query)
        return list(result.scalars().all())

    async def delete_credential(
        self,
        db: AsyncSession,
        project_id: UUID | str,
        provider_id: str,
        label: str | None = None,
    ) -> bool:
        """Delete a provider credential."""
        query = select(ProviderCredential).where(
            ProviderCredential.project_id == str(project_id),
            ProviderCredential.provider_id == provider_id,
        )
        if label is not None:
            query = query.where(ProviderCredential.label == label)
        else:
            query = query.where(ProviderCredential.label.is_(None))
        
        result = await db.execute(query)
        credential = result.scalar_one_or_none()
        
        if credential is None:
            return False
        
        await db.delete(credential)
        await db.commit()
        return True

    async def update_credential(
        self,
        db: AsyncSession,
        project_id: UUID | str,
        provider_id: str,
        api_key: str,
        label: str | None = None,
    ) -> ProviderCredential:
        """Update an existing credential (delete and re-create)."""
        await self.delete_credential(db, project_id, provider_id, label)
        return await self.store_credential(db, project_id, provider_id, api_key, label)


# Global service instance
_credential_service: ProviderCredentialService | None = None


def get_credential_service() -> ProviderCredentialService:
    """Get the global credential service."""
    global _credential_service
    if _credential_service is None:
        _credential_service = ProviderCredentialService()
    return _credential_service


def set_credential_service(service: ProviderCredentialService) -> None:
    """Set the global credential service (for testing)."""
    global _credential_service
    _credential_service = service