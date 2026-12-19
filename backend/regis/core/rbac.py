"""Role-Based Access Control (RBAC) system.

Provides permission definitions and dependency injection for FastAPI endpoints.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

# Permission constants - organized by resource
class Permissions:
    # Organization permissions
    ORG_CREATE = "org:create"
    ORG_READ = "org:read"
    ORG_UPDATE = "org:update"
    ORG_DELETE = "org:delete"
    ORG_MANAGE_MEMBERS = "org:manage_members"
    ORG_MANAGE_ROLES = "org:manage_roles"

    # Project permissions
    PROJECT_CREATE = "project:create"
    PROJECT_READ = "project:read"
    PROJECT_UPDATE = "project:update"
    PROJECT_DELETE = "project:delete"
    PROJECT_MANAGE_MEMBERS = "project:manage_members"
    PROJECT_MANAGE_API_KEYS = "project:manage_api_keys"

    # Scope permissions
    SCOPE_CREATE = "scope:create"
    SCOPE_READ = "scope:read"
    SCOPE_UPDATE = "scope:update"
    SCOPE_DELETE = "scope:delete"
    SCOPE_APPROVE = "scope:approve"

    # Approval permissions
    APPROVAL_REQUEST = "approval:request"
    APPROVAL_DECIDE = "approval:decide"
    APPROVAL_READ = "approval:read"

    # Asset permissions
    ASSET_CREATE = "asset:create"
    ASSET_READ = "asset:read"
    ASSET_UPDATE = "asset:update"
    ASSET_DELETE = "asset:delete"

    # Scan/Execution permissions
    SCAN_CREATE = "scan:create"
    SCAN_READ = "scan:read"
    EXECUTION_CREATE = "execution:create"
    EXECUTION_READ = "execution:read"

    # Assessment permissions
    ASSESSMENT_CREATE = "assessment:create"
    ASSESSMENT_READ = "assessment:read"
    ASSESSMENT_UPDATE = "assessment:update"
    ASSESSMENT_DELETE = "assessment:delete"
    ASSESSMENT_APPROVE_SCOPE = "assessment:approve_scope"
    ASSESSMENT_APPROVE_PLAN = "assessment:approve_plan"
    ASSESSMENT_TEMPLATE_CREATE = "assessment:template_create"
    ASSESSMENT_TEMPLATE_READ = "assessment:template_read"
    ASSESSMENT_TEMPLATE_UPDATE = "assessment:template_update"
    ASSESSMENT_TEMPLATE_DELETE = "assessment:template_delete"

    # Finding permissions
    FINDING_CREATE = "finding:create"
    FINDING_READ = "finding:read"
    FINDING_UPDATE = "finding:update"
    FINDING_DELETE = "finding:delete"
    FINDING_VERIFY = "finding:verify"
    FINDING_TRIAGE = "finding:triage"

    # Evidence permissions
    EVIDENCE_CREATE = "evidence:create"
    EVIDENCE_READ = "evidence:read"
    EVIDENCE_UPDATE = "evidence:update"
    EVIDENCE_DELETE = "evidence:delete"

    # Report permissions
    REPORT_CREATE = "report:create"
    REPORT_READ = "report:read"
    REPORT_UPDATE = "report:update"
    REPORT_DELETE = "report:delete"
    REPORT_APPROVE = "report:approve"
    REPORT_RELEASE = "report:release"

    # Analyzer permissions
    ANALYZER_CREATE = "analyzer:create"
    ANALYZER_READ = "analyzer:read"
    ANALYZER_UPDATE = "analyzer:update"
    ANALYZER_DELETE = "analyzer:delete"

    # User/Session permissions
    USER_READ_SELF = "user:read_self"
    USER_UPDATE_SELF = "user:update_self"
    USER_MANAGE_MFA = "user:manage_mfa"
    USER_MANAGE_SESSIONS = "user:manage_sessions"

    # Admin permissions
    ADMIN_ALL = "admin:*"


# Default role-to-permission mapping (seeded in DB via migration)
DEFAULT_ROLE_PERMISSIONS: dict[str, list[str]] = {
    "superadmin": [
        Permissions.ADMIN_ALL,
    ],
    "org_admin": [
        Permissions.ORG_READ,
        Permissions.ORG_UPDATE,
        Permissions.ORG_MANAGE_MEMBERS,
        Permissions.ORG_MANAGE_ROLES,
        Permissions.PROJECT_CREATE,
        Permissions.PROJECT_READ,
        Permissions.PROJECT_UPDATE,
        Permissions.PROJECT_DELETE,
        Permissions.PROJECT_MANAGE_MEMBERS,
        Permissions.PROJECT_MANAGE_API_KEYS,
        Permissions.SCOPE_CREATE,
        Permissions.SCOPE_READ,
        Permissions.SCOPE_UPDATE,
        Permissions.SCOPE_DELETE,
        Permissions.SCOPE_APPROVE,
        Permissions.APPROVAL_REQUEST,
        Permissions.APPROVAL_DECIDE,
        Permissions.APPROVAL_READ,
        Permissions.ASSET_CREATE,
        Permissions.ASSET_READ,
        Permissions.ASSET_UPDATE,
        Permissions.ASSET_DELETE,
        Permissions.SCAN_CREATE,
        Permissions.SCAN_READ,
        Permissions.EXECUTION_CREATE,
        Permissions.EXECUTION_READ,
        Permissions.ASSESSMENT_CREATE,
        Permissions.ASSESSMENT_READ,
        Permissions.ASSESSMENT_UPDATE,
        Permissions.ASSESSMENT_DELETE,
        Permissions.ASSESSMENT_APPROVE_SCOPE,
        Permissions.ASSESSMENT_APPROVE_PLAN,
        Permissions.ASSESSMENT_TEMPLATE_CREATE,
        Permissions.ASSESSMENT_TEMPLATE_READ,
        Permissions.ASSESSMENT_TEMPLATE_UPDATE,
        Permissions.ASSESSMENT_TEMPLATE_DELETE,
        Permissions.FINDING_CREATE,
        Permissions.FINDING_READ,
        Permissions.FINDING_UPDATE,
        Permissions.FINDING_DELETE,
        Permissions.FINDING_VERIFY,
        Permissions.FINDING_TRIAGE,
        Permissions.EVIDENCE_CREATE,
        Permissions.EVIDENCE_READ,
        Permissions.EVIDENCE_UPDATE,
        Permissions.EVIDENCE_DELETE,
        Permissions.REPORT_CREATE,
        Permissions.REPORT_READ,
        Permissions.REPORT_UPDATE,
        Permissions.REPORT_DELETE,
        Permissions.REPORT_APPROVE,
        Permissions.REPORT_RELEASE,
        Permissions.ANALYZER_CREATE,
        Permissions.ANALYZER_READ,
        Permissions.ANALYZER_UPDATE,
        Permissions.ANALYZER_DELETE,
        Permissions.USER_READ_SELF,
        Permissions.USER_UPDATE_SELF,
        Permissions.USER_MANAGE_MFA,
        Permissions.USER_MANAGE_SESSIONS,
    ],
    "org_member": [
        Permissions.ORG_READ,
        Permissions.PROJECT_READ,
        Permissions.PROJECT_CREATE,
        Permissions.SCOPE_READ,
        Permissions.SCOPE_CREATE,
        Permissions.APPROVAL_REQUEST,
        Permissions.APPROVAL_READ,
        Permissions.ASSET_READ,
        Permissions.ASSET_CREATE,
        Permissions.SCAN_CREATE,
        Permissions.SCAN_READ,
        Permissions.EXECUTION_READ,
        Permissions.ASSESSMENT_READ,
        Permissions.ASSESSMENT_CREATE,
        Permissions.ASSESSMENT_TEMPLATE_READ,
        Permissions.FINDING_READ,
        Permissions.FINDING_CREATE,
        Permissions.EVIDENCE_READ,
        Permissions.EVIDENCE_CREATE,
        Permissions.REPORT_READ,
        Permissions.REPORT_CREATE,
        Permissions.ANALYZER_READ,
        Permissions.USER_READ_SELF,
        Permissions.USER_UPDATE_SELF,
        Permissions.USER_MANAGE_MFA,
        Permissions.USER_MANAGE_SESSIONS,
    ],
    "project_admin": [
        Permissions.PROJECT_READ,
        Permissions.PROJECT_UPDATE,
        Permissions.PROJECT_DELETE,
        Permissions.PROJECT_MANAGE_MEMBERS,
        Permissions.PROJECT_MANAGE_API_KEYS,
        Permissions.SCOPE_CREATE,
        Permissions.SCOPE_READ,
        Permissions.SCOPE_UPDATE,
        Permissions.SCOPE_DELETE,
        Permissions.SCOPE_APPROVE,
        Permissions.APPROVAL_REQUEST,
        Permissions.APPROVAL_DECIDE,
        Permissions.APPROVAL_READ,
        Permissions.ASSET_CREATE,
        Permissions.ASSET_READ,
        Permissions.ASSET_UPDATE,
        Permissions.ASSET_DELETE,
        Permissions.SCAN_CREATE,
        Permissions.SCAN_READ,
        Permissions.EXECUTION_CREATE,
        Permissions.EXECUTION_READ,
        Permissions.ASSESSMENT_CREATE,
        Permissions.ASSESSMENT_READ,
        Permissions.ASSESSMENT_UPDATE,
        Permissions.ASSESSMENT_DELETE,
        Permissions.ASSESSMENT_APPROVE_SCOPE,
        Permissions.ASSESSMENT_APPROVE_PLAN,
        Permissions.ASSESSMENT_TEMPLATE_READ,
        Permissions.ASSESSMENT_TEMPLATE_CREATE,
        Permissions.FINDING_CREATE,
        Permissions.FINDING_READ,
        Permissions.FINDING_UPDATE,
        Permissions.FINDING_DELETE,
        Permissions.FINDING_VERIFY,
        Permissions.FINDING_TRIAGE,
        Permissions.EVIDENCE_CREATE,
        Permissions.EVIDENCE_READ,
        Permissions.EVIDENCE_UPDATE,
        Permissions.EVIDENCE_DELETE,
        Permissions.REPORT_CREATE,
        Permissions.REPORT_READ,
        Permissions.REPORT_UPDATE,
        Permissions.REPORT_DELETE,
        Permissions.REPORT_APPROVE,
        Permissions.REPORT_RELEASE,
        Permissions.ANALYZER_READ,
        Permissions.USER_READ_SELF,
        Permissions.USER_UPDATE_SELF,
        Permissions.USER_MANAGE_MFA,
        Permissions.USER_MANAGE_SESSIONS,
    ],
    "project_member": [
        Permissions.PROJECT_READ,
        Permissions.SCOPE_READ,
        Permissions.SCOPE_CREATE,
        Permissions.APPROVAL_REQUEST,
        Permissions.APPROVAL_READ,
        Permissions.ASSET_READ,
        Permissions.ASSET_CREATE,
        Permissions.SCAN_CREATE,
        Permissions.SCAN_READ,
        Permissions.EXECUTION_READ,
        Permissions.ASSESSMENT_READ,
        Permissions.ASSESSMENT_CREATE,
        Permissions.ASSESSMENT_TEMPLATE_READ,
        Permissions.FINDING_READ,
        Permissions.FINDING_CREATE,
        Permissions.EVIDENCE_READ,
        Permissions.EVIDENCE_CREATE,
        Permissions.REPORT_READ,
        Permissions.REPORT_CREATE,
        Permissions.ANALYZER_READ,
        Permissions.USER_READ_SELF,
        Permissions.USER_UPDATE_SELF,
        Permissions.USER_MANAGE_MFA,
        Permissions.USER_MANAGE_SESSIONS,
    ],
    "viewer": [
        Permissions.ORG_READ,
        Permissions.PROJECT_READ,
        Permissions.SCOPE_READ,
        Permissions.APPROVAL_READ,
        Permissions.ASSET_READ,
        Permissions.SCAN_READ,
        Permissions.EXECUTION_READ,
        Permissions.ASSESSMENT_READ,
        Permissions.ASSESSMENT_TEMPLATE_READ,
        Permissions.FINDING_READ,
        Permissions.EVIDENCE_READ,
        Permissions.REPORT_READ,
        Permissions.ANALYZER_READ,
        Permissions.USER_READ_SELF,
    ],
}


@lru_cache(maxsize=128)
def get_permissions_for_role(role: str) -> set[str]:
    """Get permissions for a role (from defaults - DB overrides checked at runtime)."""
    return set(DEFAULT_ROLE_PERMISSIONS.get(role, []))


async def get_user_permissions(
    db: AsyncSession,
    user_id: str,
    org_id: str | None = None,
    project_id: str | None = None,
) -> set[str]:
    """Get all permissions for a user across org/project contexts."""
    from sqlalchemy import select

    from regis.db.models import Membership, ProjectMember, RolePermission, User

    permissions: set[str] = set()

    # Check superuser first
    result = await db.execute(select(User.is_superuser).where(User.id == user_id))
    is_superuser = result.scalar_one_or_none()
    if is_superuser:
        permissions.add(Permissions.ADMIN_ALL)
        return permissions

    # Always include self-management permissions
    permissions.update({
        Permissions.USER_READ_SELF,
        Permissions.USER_UPDATE_SELF,
        Permissions.USER_MANAGE_MFA,
        Permissions.USER_MANAGE_SESSIONS,
    })

    # Superuser check (would be on User model)
    # For now, check org memberships
    if org_id:
        result = await db.execute(
            select(Membership.role).where(
                Membership.org_id == org_id,
                Membership.user_id == user_id,
            )
        )
        role = result.scalar_one_or_none()
        if role:
            permissions.update(get_permissions_for_role(role))
            # Check DB for overrides
            result = await db.execute(
                select(RolePermission.permission).where(RolePermission.role == role)
            )
            permissions.update(r[0] for r in result.all())

    if project_id:
        result = await db.execute(
            select(ProjectMember.role).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
            )
        )
        role = result.scalar_one_or_none()
        if role:
            permissions.update(get_permissions_for_role(role))
            # Check DB for overrides
            result = await db.execute(
                select(RolePermission.permission).where(RolePermission.role == role)
            )
            permissions.update(r[0] for r in result.all())

    return permissions


def require_permission(permission: str):
    """FastAPI dependency factory - user must have the given permission.
    
    Returns a dependency that yields the current user after verifying the permission.
    
    Usage:
        @router.get("/resource")
        async def get_resource(
            current_user: Annotated[UserRead, Depends(require_permission(Permissions.PROJECT_READ))],
        ):
            ...
    """
    from fastapi import Depends, HTTPException, status
    from typing import Annotated

    from regis.api.deps import get_current_user, get_db
    from regis.api.schemas import UserRead

    async def _check_permission(
        current_user: UserRead = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> UserRead:
        permissions = await get_user_permissions(
            db,
            str(current_user.id),
        )
        # Admin wildcard
        if Permissions.ADMIN_ALL in permissions:
            return current_user
        if permission not in permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {permission} required",
            )
        return current_user

    return _check_permission


def require_any_permission(*permissions: str):
    """FastAPI dependency factory - user must have AT LEAST ONE of the permissions."""
    from fastapi import Depends, HTTPException, status

    from regis.api.deps import CurrentUser, get_db

    async def _check_permission(
        current_user: CurrentUser,
        db: AsyncSession = Depends(get_db),
    ) -> None:
        user_perms = await get_user_permissions(
            db,
            str(current_user.id),
        )
        if Permissions.ADMIN_ALL in user_perms:
            return
        if not any(p in user_perms for p in permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: one of {', '.join(permissions)} required",
            )

    return _check_permission


def require_org_permission(permission: str):
    """Factory for org-scoped permission (requires org_id from path/body)."""
    from fastapi import Depends, HTTPException, status

    from regis.api.deps import CurrentUser, get_db

    async def _check_org_permission(
        org_id: str,
        current_user: CurrentUser,
        db: AsyncSession = Depends(get_db),
    ) -> None:
        permissions = await get_user_permissions(
            db,
            str(current_user.id),
            org_id=org_id,
        )
        if Permissions.ADMIN_ALL in permissions:
            return
        if permission not in permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Organization permission denied: {permission} required",
            )

    return _check_org_permission


def require_project_permission(permission: str):
    """Factory for project-scoped permission (requires project_id from path/body).
    
    Returns a dependency that yields the current user after verifying the permission.
    
    Usage:
        @router.get("/{project_id}")
        async def get_project(
            project_id: str,
            current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_READ))],
        ):
            ...
    """
    from fastapi import Depends, HTTPException, status

    from regis.api.deps import get_current_user, get_db
    from regis.api.schemas import UserRead

    async def _check_project_permission(
        project_id: str,
        current_user: UserRead = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> UserRead:
        permissions = await get_user_permissions(
            db,
            str(current_user.id),
            project_id=project_id,
        )
        if Permissions.ADMIN_ALL in permissions:
            return current_user
        if permission not in permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Project permission denied: {permission} required",
            )
        return current_user

    return _check_project_permission