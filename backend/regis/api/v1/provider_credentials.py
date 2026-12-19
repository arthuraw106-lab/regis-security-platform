"""Provider credentials API endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db
from regis.db.models import Project, ProjectMember, User, ProviderCredential
from regis.services.provider_credentials import ProviderCredentialService, get_credential_service


router = APIRouter(prefix="/projects/{project_id}/providers", tags=["provider-credentials"])


class ProviderCredentialCreate(BaseModel):
    """Request to create a provider credential."""

    provider_id: str = Field(..., description="Provider identifier (e.g., 'anthropic', 'openai', 'gemini')")
    api_key: str = Field(..., description="API key to encrypt and store")
    label: str | None = Field(None, description="Optional label for multiple credentials per provider")


class ProviderCredentialUpdate(BaseModel):
    """Request to update a provider credential."""

    api_key: str = Field(..., description="New API key to encrypt and store")


class ProviderCredentialRead(BaseModel):
    """Provider credential response (without API key)."""

    id: UUID
    provider_id: str
    label: str | None
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


@router.post(
    "/credentials",
    response_model=ProviderCredentialRead,
    status_code=status.HTTP_201_CREATED,
    summary="Store encrypted provider credential",
)
async def create_provider_credential(
    project_id: UUID,
    data: ProviderCredentialCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    credential_service: ProviderCredentialService = Depends(get_credential_service),
):
    """Store an encrypted provider API key for the project."""
    # Verify project access
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check membership
    from sqlalchemy import select
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    
    # Only owners can manage credentials
    if member.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage provider credentials")
    
    try:
        credential = await credential_service.store_credential(
            db, project_id, data.provider_id, data.api_key, data.label
        )
        return ProviderCredentialRead(
            id=credential.id,
            provider_id=credential.provider_id,
            label=credential.label,
            created_at=credential.created_at.isoformat(),
            updated_at=credential.updated_at.isoformat(),
        )
    except Exception as e:
        if "uq_provider_credential" in str(e):
            raise HTTPException(
                status_code=409,
                detail=f"Credential for provider '{data.provider_id}' with label '{data.label}' already exists",
            )
        raise


@router.get(
    "/credentials",
    response_model=list[ProviderCredentialRead],
    summary="List provider credentials",
)
async def list_provider_credentials(
    project_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    credential_service: ProviderCredentialService = Depends(get_credential_service),
):
    """List all provider credentials for the project (without API keys)."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    
    credentials = await credential_service.list_credentials(db, project_id)
    return [
        ProviderCredentialRead(
            id=c.id,
            provider_id=c.provider_id,
            label=c.label,
            created_at=c.created_at.isoformat(),
            updated_at=c.updated_at.isoformat(),
        )
        for c in credentials
    ]


@router.get(
    "/credentials/{provider_id}",
    response_model=ProviderCredentialRead,
    summary="Get provider credential",
)
async def get_provider_credential(
    project_id: UUID,
    provider_id: str,
    label: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    credential_service: ProviderCredentialService = Depends(get_credential_service),
):
    """Get a provider credential (without API key)."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    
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
    if not credential:
        raise HTTPException(status_code=404, detail="Credential not found")
    
    return ProviderCredentialRead(
        id=credential.id,
        provider_id=credential.provider_id,
        label=credential.label,
        created_at=credential.created_at.isoformat(),
        updated_at=credential.updated_at.isoformat(),
    )


@router.patch(
    "/credentials/{provider_id}",
    response_model=ProviderCredentialRead,
    summary="Update provider credential",
)
async def update_provider_credential(
    project_id: UUID,
    provider_id: str,
    data: ProviderCredentialUpdate,
    label: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    credential_service: ProviderCredentialService = Depends(get_credential_service),
):
    """Update a provider credential (replaces the API key)."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    
    if member.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage provider credentials")
    
    credential = await credential_service.update_credential(
        db, project_id, provider_id, data.api_key, label
    )
    return ProviderCredentialRead(
        id=credential.id,
        provider_id=credential.provider_id,
        label=credential.label,
        created_at=credential.created_at.isoformat(),
        updated_at=credential.updated_at.isoformat(),
    )


@router.delete(
    "/credentials/{provider_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete provider credential",
)
async def delete_provider_credential(
    project_id: UUID,
    provider_id: str,
    label: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    credential_service: ProviderCredentialService = Depends(get_credential_service),
):
    """Delete a provider credential."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    
    if member.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage provider credentials")
    
    deleted = await credential_service.delete_credential(db, project_id, provider_id, label)
    if not deleted:
        raise HTTPException(status_code=404, detail="Credential not found")