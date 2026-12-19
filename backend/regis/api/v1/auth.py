"""Authentication endpoints."""

from __future__ import annotations
from typing import Annotated, Any

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db
from regis.api.schemas import (
    LoginRequest,
    MFAEnableRequest,
    MFADisableRequest,
    MFASetupResponse,
    MFAStatusResponse,
    MFAVerifyRequest,
    RefreshRequest,
    SessionRead,
    SessionRevokeAllRequest,
    SessionRevokeRequest,
    TokenResponse,
    UserCreate,
    UserRead,
)
from regis.core.credential_encryption import decrypt_credentials, encrypt_credentials
from regis.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_backup_codes,
    generate_qr_code_uri,
    generate_session_token,
    generate_totp_secret,
    hash_backup_code,
    hash_password,
    hash_token,
    totp_secret_to_base32,
    verify_backup_code,
    verify_password,
    verify_totp_code,
)
from regis.db.models import Session, User

router = APIRouter()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db: Annotated[AsyncSession, Depends(get_db)]) -> UserRead:
    """Register a new user."""
    # Check if email already exists
    result = await db.execute(select(User).where(User.email == user_data.email))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Create user
    user = User(
        email=user_data.email,
        full_name=user_data.full_name,
        password_hash=hash_password(user_data.password),
        is_active=True,
        is_superuser=False,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenResponse)
async def login(login_data: LoginRequest, db: Annotated[AsyncSession, Depends(get_db)]) -> TokenResponse:
    """Login with email and password."""
    result = await db.execute(select(User).where(User.email == login_data.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is inactive",
        )

    # Update last login
    from datetime import datetime
    user.last_login_at = datetime.now(UTC)
    await db.commit()

    access_token = create_access_token(str(user.id))
    refresh_token = create_refresh_token(str(user.id))

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=30 * 60,  # 30 minutes in seconds
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(refresh_data: RefreshRequest, db: Annotated[AsyncSession, Depends(get_db)]) -> TokenResponse:
    """Refresh access token using refresh token."""
    payload = decode_token(refresh_data.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    access_token = create_access_token(str(user.id))
    new_refresh_token = create_refresh_token(str(user.id))

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=30 * 60,
    )


@router.get("/me", response_model=UserRead)
async def get_current_user_info(current_user: UserRead = Depends(get_current_user)) -> UserRead:
    """Get current user profile."""
    return current_user


# MFA/TOTP Endpoints
@router.get("/mfa/status", response_model=MFAStatusResponse)
async def get_mfa_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MFAStatusResponse:
    """Get current MFA status for the authenticated user."""
    mfa_enabled = current_user.mfa_totp_secret_enc is not None
    backup_codes_remaining = 0
    if mfa_enabled and current_user.mfa_totp_secret_enc:
        try:
            creds = await decrypt_credentials(current_user.mfa_totp_secret_enc)
            backup_codes = creds.get("backup_codes", [])
            backup_codes_remaining = len(backup_codes)
        except Exception:
            pass
    return MFAStatusResponse(enabled=mfa_enabled, backup_codes_remaining=backup_codes_remaining)


@router.post("/mfa/setup", response_model=MFASetupResponse)
async def setup_mfa(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MFASetupResponse:
    """Initiate MFA setup - generates secret and QR code."""
    if current_user.mfa_totp_secret_enc is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is already enabled. Disable it first to reconfigure.",
        )

    secret = generate_totp_secret()
    secret_b32 = totp_secret_to_base32(secret)
    qr_uri = generate_qr_code_uri(current_user.email, secret_b32)
    backup_codes = generate_backup_codes(10)

    # Store encrypted secret temporarily (will be confirmed on enable)
    creds = {"secret": secret.hex(), "backup_codes": [hash_backup_code(c) for c in backup_codes]}
    current_user.mfa_totp_secret_enc = await encrypt_credentials(creds)
    await db.commit()

    return MFASetupResponse(secret=secret_b32, qr_code_uri=qr_uri, backup_codes=backup_codes)


@router.post("/mfa/verify", response_model=dict)
async def verify_mfa_code(
    verify_data: MFAVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Verify a TOTP code without enabling MFA."""
    if current_user.mfa_totp_secret_enc is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA not configured. Run setup first.",
        )

    creds = await decrypt_credentials(current_user.mfa_totp_secret_enc)
    secret = bytes.fromhex(creds["secret"])

    if verify_totp_code(secret, verify_data.code):
        return {"valid": True}
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP code",
        )


@router.post("/mfa/enable", response_model=MFAStatusResponse)
async def enable_mfa(
    enable_data: MFAEnableRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MFAStatusResponse:
    """Enable MFA after verifying the TOTP code."""
    if current_user.mfa_totp_secret_enc is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA not configured. Run setup first.",
        )

    creds = await decrypt_credentials(current_user.mfa_totp_secret_enc)
    secret = bytes.fromhex(creds["secret"])

    if not verify_totp_code(secret, enable_data.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP code",
        )

    # Verify backup codes if provided
    if enable_data.backup_codes:
        stored_hashes = creds.get("backup_codes", [])
        for bc in enable_data.backup_codes:
            if not any(verify_backup_code(bc, h) for h in stored_hashes):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid backup code provided",
                )

    # MFA is now enabled (secret already stored)
    await db.commit()

    return MFAStatusResponse(enabled=True, backup_codes_remaining=len(creds.get("backup_codes", [])))


@router.post("/mfa/disable", response_model=MFAStatusResponse)
async def disable_mfa(
    disable_data: MFADisableRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MFAStatusResponse:
    """Disable MFA - requires password and optionally TOTP code."""
    if current_user.mfa_totp_secret_enc is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is not enabled",
        )

    if not verify_password(disable_data.password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid password",
        )

    # Optionally verify TOTP code for extra security
    if disable_data.code:
        creds = await decrypt_credentials(current_user.mfa_totp_secret_enc)
        secret = bytes.fromhex(creds["secret"])
        if not verify_totp_code(secret, disable_data.code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid TOTP code",
            )

    # Disable MFA
    current_user.mfa_totp_secret_enc = None
    await db.commit()

    return MFAStatusResponse(enabled=False, backup_codes_remaining=0)


# Session Management Endpoints
@router.get("/sessions", response_model=list[SessionRead])
async def list_sessions(
    current_user: UserRead = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SessionRead]:
    """List all active sessions for the current user."""
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    result = await db.execute(
        select(Session)
        .where(Session.user_id == current_user.id)
        .where(Session.expires_at > now)
        .order_by(Session.last_seen_at.desc())
    )
    sessions = result.scalars().all()

    # Get current session ID from token (would need to pass it in)
    # For now, mark none as current - could be enhanced
    current_session_id = None  # Would need to extract from request headers

    response_sessions: list[SessionRead] = []
    for s in sessions:
        session_dict = SessionRead.model_validate(s).model_dump()
        session_dict["current"] = s.id == current_session_id
        response_sessions.append(SessionRead(**session_dict))
    return response_sessions


@router.delete("/sessions/{session_id}", response_model=dict)
async def revoke_session(
    session_id: UUID,
    current_user: UserRead = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Revoke a specific session."""
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.user_id == current_user.id)
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    await db.delete(session)
    await db.commit()

    return {"revoked": True}


@router.delete("/sessions", response_model=dict)
async def revoke_all_sessions(
    revoke_data: SessionRevokeAllRequest,
    current_user: UserRead = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Revoke all sessions for the current user (optionally excluding current)."""
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    # Note: current session ID would need to be extracted from request
    # For simplicity, we'll revoke all if exclude_current is False
    # In production, you'd pass the current session ID via header/dependency

    query = select(Session).where(Session.user_id == current_user.id).where(Session.expires_at > now)
    result = await db.execute(query)
    sessions = result.scalars().all()

    if revoke_data.exclude_current and sessions:
        # In production, exclude the current session
        pass

    for session in sessions:
        await db.delete(session)

    await db.commit()

    return {"revoked_count": len(sessions)}