import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

_password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)


def _derive_qr_seal_keys() -> tuple[bytes, bytes]:
    secret = get_settings().JWT_SECRET_KEY.encode("utf-8")
    enc_key = hashlib.sha256(b"ssnsnuc-qr-enc:" + secret).digest()
    mac_key = hashlib.sha256(b"ssnsnuc-qr-mac:" + secret).digest()
    return enc_key, mac_key


def seal_qr_token(token: str) -> str:
    """Authenticate and encrypt an opaque QR token for owner retrieval (DB stores hash separately)."""
    enc_key, mac_key = _derive_qr_seal_keys()
    nonce = secrets.token_bytes(16)
    pt = token.encode("utf-8")
    keystream = b""
    counter = 0
    while len(keystream) < len(pt):
        keystream += hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        counter += 1
    ct = bytes(a ^ b for a, b in zip(pt, keystream))
    tag = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ct).decode("ascii")


def unseal_qr_token(sealed: str) -> str:
    """Decrypt and verify a sealed opaque QR token."""
    enc_key, mac_key = _derive_qr_seal_keys()
    raw = base64.urlsafe_b64decode(sealed.encode("ascii"))
    nonce, tag, ct = raw[:16], raw[16:48], raw[48:]
    expected_tag = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid sealed QR token integrity tag.")
    keystream = b""
    counter = 0
    while len(keystream) < len(ct):
        keystream += hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        counter += 1
    pt = bytes(a ^ b for a, b in zip(ct, keystream))
    return pt.decode("utf-8")


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


def sha256_hex(value: str) -> str:
    """Deterministic SHA-256 hex digest for opaque tokens and OTPs."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def generate_otp_code(length: int = 6) -> str:
    """Generate a numeric OTP using secrets."""
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def verify_sha256_match(plain_value: str, stored_hash: str) -> bool:
    return hmac.compare_digest(sha256_hex(plain_value), stored_hash)


def _otp_hmac_key() -> bytes:
    settings = get_settings()
    secret = (settings.OTP_HMAC_SECRET or settings.JWT_SECRET_KEY).encode("utf-8")
    return hashlib.sha256(b"ssnsnuc-otp-hmac:" + secret).digest()


def hmac_otp_hex(email: str, purpose: str, otp: str) -> str:
    """Compute keyed HMAC-SHA256 for an OTP scoped to normalized email and purpose."""
    msg = f"{email.strip().lower()}:{purpose.strip().upper()}:{otp}".encode("utf-8")
    return hmac.new(_otp_hmac_key(), msg, hashlib.sha256).hexdigest()


def verify_hmac_otp(email: str, purpose: str, otp: str, stored_hmac: str) -> bool:
    """Constant-time verification of a keyed OTP HMAC."""
    expected = hmac_otp_hex(email, purpose, otp)
    return hmac.compare_digest(expected, stored_hmac)


def create_access_token(user_id: UUID, session_family_id: Optional[UUID] = None, extra: Optional[Dict[str, Any]] = None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "jti": str(uuid4()),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if session_family_id:
        payload["fam"] = str(session_family_id)
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
