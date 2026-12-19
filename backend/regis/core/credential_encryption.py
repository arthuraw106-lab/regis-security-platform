"""Credential envelope encryption (DEK + KEK wrapping).

Implements envelope encryption for provider credentials:
- Data Encryption Key (DEK) generated per credential
- DEK wrapped by Key Encryption Key (KEK) from KMS/config
- Supports AES-256-GCM and ChaCha20-Poly1305
- Key rotation support
- AAD for integrity
"""

from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass
from enum import Enum
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from regis.core.config import get_settings


class CredentialEncryptionAlgorithm(str, Enum):
    """Supported encryption algorithms."""

    AES256_GCM = "aes256_gcm"
    CHACHA20_POLY1305 = "chacha20_poly1305"

    @property
    def key_size(self) -> int:
        return 32  # 256 bits for both

    @property
    def nonce_size(self) -> int:
        return 12  # 96 bits for both

    @property
    def tag_size(self) -> int:
        return 16  # 128-bit tag for both


@dataclass
class EnvelopeEncryptedCredential:
    """Encrypted credential envelope matching the database schema."""

    wrapped_dek: bytes
    kek_key_id: str
    algorithm: CredentialEncryptionAlgorithm
    encrypted_payload: bytes
    aad: bytes | None
    nonce: bytes


class CredentialEncryptionError(Exception):
    """Credential encryption/decryption error."""

    pass


class KEKManager:
    """Key Encryption Key manager.

    In production, this should integrate with a proper KMS (AWS KMS, GCP KMS, HashiCorp Vault, etc.).
    For development, derives KEK from a master key in settings.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._master_key: bytes | None = None
        self._kek_cache: dict[str, bytes] = {}

    def _get_master_key(self) -> bytes:
        """Get or derive master key from settings."""
        if self._master_key is not None:
            return self._master_key

        master_key_b64 = getattr(self._settings, "CREDENTIAL_MASTER_KEY", None)
        if master_key_b64:
            import base64

            self._master_key = base64.b64decode(master_key_b64)
            if len(self._master_key) != 32:
                raise CredentialEncryptionError("Master key must be 32 bytes (base64 encoded)")
            return self._master_key

        # Derive from secret key as fallback (not for production)
        secret = self._settings.security.secret_key.encode()
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"regis-credential-kek-v1",
            info=b"master-key-derivation",
        )
        self._master_key = hkdf.derive(secret)
        return self._master_key

    def get_kek(self, key_id: str) -> bytes:
        """Get KEK by key ID. Supports key rotation via key_id."""
        if key_id in self._kek_cache:
            return self._kek_cache[key_id]

        master_key = self._get_master_key()

        # Derive KEK from master key + key_id
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=key_id.encode(),
            info=b"regis-kek-derivation",
        )
        kek = hkdf.derive(master_key)

        self._kek_cache[key_id] = kek
        return kek

    def rotate_key(self, old_key_id: str, new_key_id: str) -> None:
        """Rotate KEK (called during credential rotation)."""
        # Invalidate cache for old key
        self._kek_cache.pop(old_key_id, None)
        # New key will be derived on next get_kek call


class CredentialEnvelopeEncryption:
    """Envelope encryption for provider credentials."""

    def __init__(self, kek_manager: KEKManager | None = None) -> None:
        self._kek_manager = kek_manager or KEKManager()
        self._default_algorithm = CredentialEncryptionAlgorithm.AES256_GCM

    def encrypt(
        self,
        credential: dict[str, Any],
        key_id: str | None = None,
        algorithm: CredentialEncryptionAlgorithm | None = None,
        aad: bytes | None = None,
    ) -> EnvelopeEncryptedCredential:
        """Encrypt a credential dict using envelope encryption."""
        algo = algorithm or self._default_algorithm
        key_id = key_id or "default"

        # Generate DEK
        dek = secrets.token_bytes(algo.key_size)

        # Wrap DEK with KEK
        kek = self._kek_manager.get_kek(key_id)
        wrapped_dek = self._wrap_dek(dek, kek, algo)

        # Encrypt credential payload with DEK
        payload = json.dumps(credential, separators=(",", ":")).encode()
        nonce = secrets.token_bytes(algo.nonce_size)
        encrypted_payload = self._encrypt_payload(payload, dek, nonce, algo, aad)

        return EnvelopeEncryptedCredential(
            wrapped_dek=wrapped_dek,
            kek_key_id=key_id,
            algorithm=algo,
            encrypted_payload=encrypted_payload,
            aad=aad,
            nonce=nonce,
        )

    def decrypt(self, envelope: EnvelopeEncryptedCredential) -> dict[str, Any]:
        """Decrypt an envelope-encrypted credential."""
        # Unwrap DEK
        kek = self._kek_manager.get_kek(envelope.kek_key_id)
        dek = self._unwrap_dek(envelope.wrapped_dek, kek, envelope.algorithm)

        # Decrypt payload
        payload = self._decrypt_payload(
            envelope.encrypted_payload, dek, envelope.nonce, envelope.algorithm, envelope.aad
        )

        return json.loads(payload)

    def _wrap_dek(self, dek: bytes, kek: bytes, algo: CredentialEncryptionAlgorithm) -> bytes:
        """Wrap DEK with KEK using the same algorithm."""
        if algo == CredentialEncryptionAlgorithm.AES256_GCM:
            cipher = AESGCM(kek)
        else:
            cipher = ChaCha20Poly1305(kek)

        nonce = secrets.token_bytes(algo.nonce_size)
        # Encrypt DEK with KEK (no AAD for key wrapping)
        wrapped = cipher.encrypt(nonce, dek, None)
        return nonce + wrapped  # Prepend nonce for unwrapping

    def _unwrap_dek(self, wrapped_dek: bytes, kek: bytes, algo: CredentialEncryptionAlgorithm) -> bytes:
        """Unwrap DEK with KEK."""
        nonce_size = algo.nonce_size
        nonce = wrapped_dek[:nonce_size]
        ciphertext = wrapped_dek[nonce_size:]

        if algo == CredentialEncryptionAlgorithm.AES256_GCM:
            cipher = AESGCM(kek)
        else:
            cipher = ChaCha20Poly1305(kek)

        return cipher.decrypt(nonce, ciphertext, None)

    def _encrypt_payload(
        self,
        payload: bytes,
        dek: bytes,
        nonce: bytes,
        algo: CredentialEncryptionAlgorithm,
        aad: bytes | None,
    ) -> bytes:
        """Encrypt credential payload with DEK."""
        if algo == CredentialEncryptionAlgorithm.AES256_GCM:
            cipher = AESGCM(dek)
        else:
            cipher = ChaCha20Poly1305(dek)

        return cipher.encrypt(nonce, payload, aad)

    def _decrypt_payload(
        self,
        ciphertext: bytes,
        dek: bytes,
        nonce: bytes,
        algo: CredentialEncryptionAlgorithm,
        aad: bytes | None,
    ) -> bytes:
        """Decrypt credential payload with DEK."""
        if algo == CredentialEncryptionAlgorithm.AES256_GCM:
            cipher = AESGCM(dek)
        else:
            cipher = ChaCha20Poly1305(dek)

        return cipher.decrypt(nonce, ciphertext, aad)

    def re_encrypt(
        self, envelope: EnvelopeEncryptedCredential, new_key_id: str
    ) -> EnvelopeEncryptedCredential:
        """Re-encrypt envelope with a new KEK (key rotation)."""
        # Decrypt with old KEK
        credential = self.decrypt(envelope)

        # Encrypt with new KEK (generate new DEK)
        new_envelope = self.encrypt(
            credential,
            key_id=new_key_id,
            algorithm=envelope.algorithm,
            aad=envelope.aad,
        )

        return new_envelope


# Backward compatibility classes
@dataclass(frozen=True, slots=True)
class EncryptedCredential:
    """Legacy encrypted credential envelope."""

    ciphertext: bytes
    nonce: bytes
    dek_ciphertext: bytes  # Data encryption key encrypted with master key
    dek_nonce: bytes
    algorithm: str = "AES-256-GCM"
    kdf: str = "scrypt"


class MasterKeyProvider:
    """Abstract master key provider (legacy)."""

    async def get_master_key(self) -> bytes:
        """Return the 32-byte master key."""
        raise NotImplementedError

    async def encrypt_dek(self, dek: bytes) -> tuple[bytes, bytes]:
        """Encrypt a DEK with the master key. Returns (ciphertext, nonce)."""
        raise NotImplementedError

    async def decrypt_dek(self, ciphertext: bytes, nonce: bytes) -> bytes:
        """Decrypt a DEK with the master key."""
        raise NotImplementedError


class EnvMasterKeyProvider(MasterKeyProvider):
    """Master key from environment variable (development/testing only)."""

    def __init__(self, env_var: str = "REGIS_MASTER_KEY") -> None:
        self.env_var = env_var
        self._key: bytes | None = None

    def _derive_key(self, passphrase: str) -> bytes:
        """Derive a 32-byte key from passphrase using scrypt."""
        salt = b"regis-credential-salt"  # Static salt for deterministic derivation
        kdf = Scrypt(salt=salt, length=32, n=2**14, r=8, p=1)
        return kdf.derive(passphrase.encode())

    async def get_master_key(self) -> bytes:
        if self._key is None:
            passphrase = os.getenv(self.env_var)
            if not passphrase:
                # Generate a random key for development (not persistent across restarts)
                self._key = os.urandom(32)
                import logging

                logging.getLogger(__name__).warning(
                    f"{self.env_var} not set, using ephemeral master key. "
                    "Credentials will not be decryptable after restart!"
                )
            else:
                self._key = self._derive_key(passphrase)
        return self._key

    async def encrypt_dek(self, dek: bytes) -> tuple[bytes, bytes]:
        master_key = await self.get_master_key()
        aesgcm = AESGCM(master_key)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, dek, None)
        return ciphertext, nonce

    async def decrypt_dek(self, ciphertext: bytes, nonce: bytes) -> bytes:
        master_key = await self.get_master_key()
        aesgcm = AESGCM(master_key)
        return aesgcm.decrypt(nonce, ciphertext, None)


class CredentialEnvelope:
    """Legacy high-level credential encryption/decryption."""

    def __init__(self, master_provider: MasterKeyProvider) -> None:
        self.master_provider = master_provider

    async def encrypt(self, plaintext: str) -> EncryptedCredential:
        """Encrypt a credential string."""
        # Generate a fresh DEK for this credential
        dek = os.urandom(32)
        aesgcm = AESGCM(dek)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, plaintext.encode(), None)

        # Encrypt the DEK with master key
        dek_ciphertext, dek_nonce = await self.master_provider.encrypt_dek(dek)

        return EncryptedCredential(
            ciphertext=ciphertext,
            nonce=nonce,
            dek_ciphertext=dek_ciphertext,
            dek_nonce=dek_nonce,
        )

    async def decrypt(self, encrypted: EncryptedCredential) -> str:
        """Decrypt a credential."""
        # Decrypt the DEK
        dek = await self.master_provider.decrypt_dek(
            encrypted.dek_ciphertext, encrypted.dek_nonce
        )

        # Decrypt the credential with DEK
        aesgcm = AESGCM(dek)
        plaintext = aesgcm.decrypt(encrypted.nonce, encrypted.ciphertext, None)
        return plaintext.decode()

    @staticmethod
    def to_dict(encrypted: EncryptedCredential) -> dict[str, str]:
        """Serialize for database storage."""
        import base64

        return {
            "ciphertext": base64.b64encode(encrypted.ciphertext).decode(),
            "nonce": base64.b64encode(encrypted.nonce).decode(),
            "dek_ciphertext": base64.b64encode(encrypted.dek_ciphertext).decode(),
            "dek_nonce": base64.b64encode(encrypted.dek_nonce).decode(),
            "algorithm": encrypted.algorithm,
            "kdf": encrypted.kdf,
        }

    @staticmethod
    def from_dict(data: dict[str, str]) -> EncryptedCredential:
        """Deserialize from database storage."""
        import base64

        return EncryptedCredential(
            ciphertext=base64.b64decode(data["ciphertext"]),
            nonce=base64.b64decode(data["nonce"]),
            dek_ciphertext=base64.b64decode(data["dek_ciphertext"]),
            dek_nonce=base64.b64decode(data["dek_nonce"]),
            algorithm=data.get("algorithm", "AES-256-GCM"),
            kdf=data.get("kdf", "scrypt"),
        )


# Global instances
_encryption: CredentialEnvelopeEncryption | None = None
_legacy_envelope: CredentialEnvelope | None = None


def get_credential_encryption() -> CredentialEnvelopeEncryption:
    """Get global credential encryption instance (new envelope format)."""
    global _encryption
    if _encryption is None:
        _encryption = CredentialEnvelopeEncryption()
    return _encryption


def get_credential_envelope() -> CredentialEnvelope:
    """Get the global legacy credential envelope (for backward compatibility)."""
    global _legacy_envelope
    if _legacy_envelope is None:
        _legacy_envelope = CredentialEnvelope(EnvMasterKeyProvider())
    return _legacy_envelope


def set_credential_envelope(envelope: CredentialEnvelope) -> None:
    """Set the global legacy credential envelope (for testing or KMS config)."""
    global _legacy_envelope
    _legacy_envelope = envelope


async def encrypt_credentials(data: dict[str, Any]) -> dict[str, str]:
    """Encrypt a credentials dictionary for JSONB storage (legacy format)."""
    envelope = get_credential_envelope()
    encrypted = await envelope.encrypt(json.dumps(data))
    return CredentialEnvelope.to_dict(encrypted)


async def decrypt_credentials(encrypted_data: dict[str, str]) -> dict[str, Any]:
    """Decrypt a credentials dictionary from JSONB storage (legacy format)."""
    envelope = get_credential_envelope()
    encrypted = CredentialEnvelope.from_dict(encrypted_data)
    plaintext = await envelope.decrypt(encrypted)
    return json.loads(plaintext)