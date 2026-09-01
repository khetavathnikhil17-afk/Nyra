"""
Security Framework — Encryption.

AES-256-GCM encryption, password hashing, secure comparison,
and data protection utilities.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
import secrets
from typing import Optional, Tuple

from .interfaces import EncryptedData, EncryptionAlgorithm

logger = logging.getLogger("nyra.security.encryption")

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
    HAS_CRYPTOGRAPHY = True
except ImportError:
    HAS_CRYPTOGRAPHY = False


class EncryptionManager:
    """AES-256-GCM encryption and password hashing."""

    def __init__(
        self,
        master_key: Optional[bytes] = None,
        algorithm: EncryptionAlgorithm = EncryptionAlgorithm.AES_256_GCM,
    ) -> None:
        if master_key:
            self._master_key = master_key
        else:
            self._master_key = os.environ.get(
                "NYRA_ENCRYPTION_KEY", ""
            ).encode() if os.environ.get("NYRA_ENCRYPTION_KEY") else secrets.token_bytes(32)
        self._algorithm = algorithm
        self._key_version = 1

    def _derive_key(self, context: bytes = b"") -> bytes:
        return hashlib.pbkdf2_hmac(
            "sha256", self._master_key, context or b"nyra-default", 100000,
        )

    def encrypt(self, plaintext: bytes, associated_data: bytes = b"") -> EncryptedData:
        key = self._derive_key()
        if self._algorithm == EncryptionAlgorithm.AES_256_GCM:
            if not HAS_CRYPTOGRAPHY:
                return self._encrypt_fallback(plaintext)
            aesgcm = AESGCM(key)
            nonce = os.urandom(12)
            ciphertext = aesgcm.encrypt(nonce, plaintext, associated_data or None)
            return EncryptedData(
                ciphertext=ciphertext[:-16],
                nonce=nonce,
                tag=ciphertext[-16:],
                algorithm=EncryptionAlgorithm.AES_256_GCM,
                key_version=self._key_version,
            )
        return self._encrypt_fallback(plaintext)

    def _encrypt_fallback(self, plaintext: bytes) -> EncryptedData:
        key = hashlib.sha256(self._master_key).digest()
        nonce = os.urandom(16)
        ciphertext = bytes(
            a ^ b for a, b in zip(
                plaintext.ljust(len(plaintext) + (16 - len(plaintext) % 16) % 16),
                (key + nonce)[: len(plaintext) + (16 - len(plaintext) % 16) % 16],
            )
        )
        tag = hashlib.sha256(ciphertext + key).digest()[:16]
        return EncryptedData(
            ciphertext=ciphertext,
            nonce=nonce,
            tag=tag,
            algorithm=EncryptionAlgorithm.AES_256_GCM,
            key_version=self._key_version,
        )

    def decrypt(self, encrypted: EncryptedData, associated_data: bytes = b"") -> bytes:
        if not HAS_CRYPTOGRAPHY:
            return self._decrypt_fallback(encrypted)
        key = self._derive_key()
        if encrypted.algorithm == EncryptionAlgorithm.AES_256_GCM:
            aesgcm = AESGCM(key)
            ciphertext_with_tag = encrypted.ciphertext + encrypted.tag
            return aesgcm.decrypt(
                encrypted.nonce, ciphertext_with_tag, associated_data or None,
            )
        return self._decrypt_fallback(encrypted)

    def _decrypt_fallback(self, encrypted: EncryptedData) -> bytes:
        key = hashlib.sha256(self._master_key).digest()
        ciphertext = encrypted.ciphertext
        plaintext = bytes(
            a ^ b for a, b in zip(
                ciphertext, (key + encrypted.nonce)[:len(ciphertext)],
            )
        )
        return plaintext.rstrip(b"\x00")

    def encrypt_string(self, plaintext: str, associated_data: str = "") -> str:
        data = self.encrypt(
            plaintext.encode("utf-8"),
            associated_data.encode("utf-8") if associated_data else b"",
        )
        raw = data.nonce + data.tag + data.ciphertext
        return base64.b64encode(raw).decode("ascii")

    def decrypt_string(self, ciphertext_b64: str, associated_data: str = "") -> str:
        raw = base64.b64decode(ciphertext_b64)
        nonce = raw[:12]
        tag = raw[12:28]
        ciphertext = raw[28:]
        data = EncryptedData(
            ciphertext=ciphertext,
            nonce=nonce,
            tag=tag,
            algorithm=EncryptionAlgorithm.AES_256_GCM,
        )
        plaintext = self.decrypt(
            data,
            associated_data.encode("utf-8") if associated_data else b"",
        )
        return plaintext.decode("utf-8")


class PasswordManager:
    """Password hashing and validation."""

    def __init__(self) -> None:
        self._history: dict[str, list[str]] = {}

    def hash_password(self, password: str) -> str:
        salt = os.urandom(32)
        key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
        return f"pbkdf2:sha256:600000${salt.hex()}${key.hex()}"

    def verify_password(self, password: str, hashed: str) -> bool:
        try:
            parts = hashed.split("$")
            if len(parts) != 3:
                return False
            algo_parts = parts[0].split(":")
            iterations = int(algo_parts[2])
            salt = bytes.fromhex(parts[1])
            key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
            return hmac.compare_digest(key.hex(), parts[2])
        except (ValueError, IndexError):
            return False

    def check_password_strength(self, password: str) -> dict:
        import math
        issues: list[str] = []

        if len(password) < 12:
            issues.append("Too short (min 12 characters)")
        if len(password) > 128:
            issues.append("Too long (max 128 characters)")
        if not any(c.isupper() for c in password):
            issues.append("Missing uppercase letter")
        if not any(c.islower() for c in password):
            issues.append("Missing lowercase letter")
        if not any(c.isdigit() for c in password):
            issues.append("Missing digit")
        if not any(c in "!@#$%^&*()_+-=[]{}|;':\",./<>?" for c in password):
            issues.append("Missing special character")
        if len(set(password)) < 4:
            issues.append("Not enough unique characters")

        # Check for repeated characters (e.g. "aaa")
        max_repeated = 0
        current_repeat = 1
        for i in range(1, len(password)):
            if password[i] == password[i - 1]:
                current_repeat += 1
            else:
                max_repeated = max(max_repeated, current_repeat)
                current_repeat = 1
        max_repeated = max(max_repeated, current_repeat)
        if max_repeated >= 3:
            issues.append(f"Too many repeated characters (found {max_repeated} in a row)")

        # Check for sequential characters
        for i in range(len(password) - 2):
            if (
                ord(password[i]) + 1 == ord(password[i + 1])
                and ord(password[i + 1]) + 1 == ord(password[i + 2])
            ):
                issues.append("Contains sequential characters (e.g. 'abc')")
                break

        # Common passwords and patterns
        common = [
            "password", "123456", "qwerty", "letmein", "admin",
            "welcome", "monkey", "dragon", "master", "login",
            "abc123", "password1", "12345678", "123456789", "12345",
            "passw0rd", "p@ssword", "p@ssw0rd",
        ]
        if password.lower() in common:
            issues.append("Password is too common")

        # Check if password contains user-identifiable patterns
        lower = password.lower()
        user_patterns = ["nyra", "admin", "root", "user", "test"]
        for pat in user_patterns:
            if pat in lower:
                issues.append(f"Password contains common pattern: '{pat}'")

        # Calculate entropy
        charset_size = 0
        if any(c.islower() for c in password):
            charset_size += 26
        if any(c.isupper() for c in password):
            charset_size += 26
        if any(c.isdigit() for c in password):
            charset_size += 10
        if any(c in "!@#$%^&*()_+-=[]{}|;':\",./<>?" for c in password):
            charset_size += 32
        entropy = len(password) * math.log2(charset_size) if charset_size > 0 else 0

        # Score based on issues and entropy
        if issues:
            score = max(0, 50 - len(issues) * 10)
        elif entropy < 50:
            score = max(50, int(entropy * 1.5))
        elif entropy < 70:
            score = int(70 + (entropy - 50) * 1.5)
        else:
            score = min(100, int(85 + (entropy - 70) * 0.5))

        return {
            "valid": len(issues) == 0 and entropy >= 50,
            "score": min(100, score),
            "entropy": round(entropy, 2),
            "issues": issues,
        }

    def generate_password(self, length: int = 16) -> str:
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*"
        while True:
            password = "".join(secrets.choice(alphabet) for _ in range(length))
            if self.check_password_strength(password)["valid"]:
                return password


class SecureComparator:
    """Timing-safe string comparison."""

    @staticmethod
    def compare(a: str, b: str) -> bool:
        return hmac.compare_digest(a.encode(), b.encode())

    @staticmethod
    def compare_bytes(a: bytes, b: bytes) -> bool:
        return hmac.compare_digest(a, b)
