"""Hash de senha com scrypt (stdlib) e emissão/validação de JWT HS256."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt

from fastapi_clean_arch.application.errors import InvalidToken
from fastapi_clean_arch.application.ports import Clock, IssuedToken, TokenClaims

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64
_SCRYPT_MAX_N = 2**15
_SALT_BYTES = 16
_SCOPE_LIMIT = 20
_MAX_TOKEN_CHARS = 4096


class ScryptPasswordHasher:
    """Formato autodescritivo: ``scrypt$n$r$p$salt_b64$hash_b64``."""

    def __init__(self, *, n: int = _SCRYPT_N) -> None:
        self._n = n

    def hash(self, password: str) -> str:
        salt = secrets.token_bytes(_SALT_BYTES)
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=self._n,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
            dklen=_SCRYPT_DKLEN,
        )
        return "$".join(
            [
                "scrypt",
                str(self._n),
                str(_SCRYPT_R),
                str(_SCRYPT_P),
                base64.b64encode(salt).decode("ascii"),
                base64.b64encode(digest).decode("ascii"),
            ]
        )

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            scheme, n_raw, r_raw, p_raw, salt_b64, hash_b64 = password_hash.split("$")
            if scheme != "scrypt":
                return False
            n, r, p = int(n_raw), int(r_raw), int(p_raw)
            if not 2**12 <= n <= _SCRYPT_MAX_N or r * p > 64:
                return False
            salt = base64.b64decode(salt_b64, validate=True)
            expected = base64.b64decode(hash_b64, validate=True)
            candidate = hashlib.scrypt(
                password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=len(expected)
            )
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(candidate, expected)


class JwtTokenIssuer:
    """JWT de acesso com algoritmo fixo, ``exp``, ``aud``, ``iss`` e ``jti``."""

    def __init__(
        self,
        *,
        secret: str,
        issuer: str,
        audience: str,
        ttl_seconds: int,
        clock: Clock,
    ) -> None:
        self._secret = secret
        self._issuer = issuer
        self._audience = audience
        self._ttl_seconds = ttl_seconds
        self._clock = clock

    def issue(self, *, subject: UUID, scopes: frozenset[str]) -> IssuedToken:
        now = self._clock.now().astimezone(UTC)
        expires_at = now + timedelta(seconds=self._ttl_seconds)
        payload: dict[str, Any] = {
            "sub": str(subject),
            "scope": " ".join(sorted(scopes)),
            "jti": uuid4().hex,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "aud": self._audience,
            "iss": self._issuer,
            "typ": "access",
        }
        token = jwt.encode(payload, self._secret, algorithm="HS256")
        return IssuedToken(value=token, expires_in=self._ttl_seconds, scopes=scopes)

    def verify(self, token: str) -> TokenClaims:
        if not token or len(token) > _MAX_TOKEN_CHARS:
            raise InvalidToken("token inválido")
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                audience=self._audience,
                issuer=self._issuer,
                options={
                    "require": ["exp", "iat", "aud", "iss", "sub", "jti", "scope"],
                    "verify_aud": True,
                    "verify_iss": True,
                    "verify_exp": True,
                    "verify_signature": True,
                },
            )
        except jwt.PyJWTError as exc:
            raise InvalidToken("token inválido") from exc

        try:
            if payload.get("typ") != "access":
                raise InvalidToken("token inválido")
            subject = UUID(str(payload["sub"]))
            jti = str(payload["jti"])
            scopes = frozenset(str(payload["scope"]).split())
            expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=UTC)
            issued_at = int(payload["iat"])
        except (KeyError, ValueError, TypeError) as exc:
            raise InvalidToken("token inválido") from exc

        if not jti or len(scopes) > _SCOPE_LIMIT:
            raise InvalidToken("token inválido")
        now = self._clock.now().astimezone(UTC)
        if issued_at > int(now.timestamp()) + 60:
            raise InvalidToken("token inválido")
        if expires_at <= now:
            raise InvalidToken("token expirado")
        return TokenClaims(subject=subject, scopes=scopes, jti=jti, expires_at=expires_at)


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
