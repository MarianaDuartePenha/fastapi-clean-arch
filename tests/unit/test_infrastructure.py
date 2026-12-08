from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from fastapi_clean_arch.application.errors import InvalidToken
from fastapi_clean_arch.infrastructure.logging import (
    JsonFormatter,
    hash_identifier,
    mask_card,
    mask_document,
    mask_email,
)
from fastapi_clean_arch.infrastructure.rate_limit import InMemoryTokenBucketRateLimiter
from fastapi_clean_arch.infrastructure.security import JwtTokenIssuer, ScryptPasswordHasher
from tests.unit.fakes import FakeClock

SECRET = "segredo-de-teste-com-mais-de-32-caracteres"
ISSUER = "https://auth.loja01.example"
AUDIENCE = "loja01-api"


class TestScryptHasher:
    def test_hash_e_verify(self) -> None:
        hasher = ScryptPasswordHasher(n=2**12)
        digest = hasher.hash("S3nh4-super-segura")
        assert digest.startswith("scrypt$4096$8$1$")
        assert "S3nh4" not in digest
        assert hasher.verify("S3nh4-super-segura", digest) is True
        assert hasher.verify("errada", digest) is False

    @pytest.mark.parametrize(
        "malformed",
        ["", "bcrypt$10$abc", "scrypt$1$8$1$aa$bb", "scrypt$4096$8$1$***$***", "x$y$z"],
    )
    def test_hash_malformado_nao_explode(self, malformed: str) -> None:
        assert ScryptPasswordHasher(n=2**12).verify("qualquer", malformed) is False


class TestJwt:
    def current_clock(self) -> FakeClock:
        return FakeClock(datetime.now(UTC))

    def make_issuer(self, clock: FakeClock, *, ttl: int = 900) -> JwtTokenIssuer:
        return JwtTokenIssuer(
            secret=SECRET,
            issuer=ISSUER,
            audience=AUDIENCE,
            ttl_seconds=ttl,
            clock=clock,
        )

    def test_issue_e_verify(self) -> None:
        clock = self.current_clock()
        issuer = self.make_issuer(clock)
        subject = uuid4()
        issued = issuer.issue(subject=subject, scopes=frozenset({"orders:read"}))
        claims = issuer.verify(issued.value)
        assert claims.subject == subject
        assert claims.scopes == frozenset({"orders:read"})
        assert claims.jti
        assert claims.expires_at > clock.now()
        assert issued.expires_in == 900

    def test_token_expirado(self) -> None:
        clock = self.current_clock()
        issuer = self.make_issuer(clock, ttl=-10)
        token = issuer.issue(subject=uuid4(), scopes=frozenset()).value
        with pytest.raises(InvalidToken):
            issuer.verify(token)

    def test_audience_errada(self) -> None:
        clock = self.current_clock()
        token = self.make_issuer(clock).issue(subject=uuid4(), scopes=frozenset()).value
        other = JwtTokenIssuer(
            secret=SECRET,
            issuer=ISSUER,
            audience="outra-api",
            ttl_seconds=900,
            clock=clock,
        )
        with pytest.raises(InvalidToken):
            other.verify(token)

    def test_issuer_errado(self) -> None:
        clock = self.current_clock()
        token = self.make_issuer(clock).issue(subject=uuid4(), scopes=frozenset()).value
        other = JwtTokenIssuer(
            secret=SECRET,
            issuer="https://outro.example",
            audience=AUDIENCE,
            ttl_seconds=900,
            clock=clock,
        )
        with pytest.raises(InvalidToken):
            other.verify(token)

    def test_assinatura_adulterada(self) -> None:
        clock = self.current_clock()
        issuer = self.make_issuer(clock)
        token = issuer.issue(subject=uuid4(), scopes=frozenset()).value
        broken = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
        with pytest.raises(InvalidToken):
            issuer.verify(broken)

    def test_algoritmo_none_rejeitado(self) -> None:
        now = datetime.now(UTC)
        payload = {
            "sub": str(uuid4()),
            "scope": "orders:read",
            "jti": "x",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
            "aud": AUDIENCE,
            "iss": ISSUER,
            "typ": "access",
        }
        forged = jwt.encode(payload, key="", algorithm="none")
        with pytest.raises(InvalidToken):
            self.make_issuer(self.current_clock()).verify(forged)

    def test_rs256_com_assinatura_hmac_rejeitado(self) -> None:
        # Tentativa clássica de confusão de algoritmo: header diz RS256, mas a
        # assinatura usa HMAC-SHA256 com o segredo. O allowlist fixo rejeita.
        import base64
        import hashlib
        import hmac
        import json

        def b64(raw: bytes) -> str:
            return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

        clock = self.current_clock()
        now = clock.now()
        header = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
        payload = b64(
            json.dumps(
                {
                    "sub": str(uuid4()),
                    "scope": "orders:read",
                    "jti": "forjado",
                    "iat": int(now.timestamp()),
                    "exp": int((now + timedelta(minutes=5)).timestamp()),
                    "aud": AUDIENCE,
                    "iss": ISSUER,
                    "typ": "access",
                }
            ).encode()
        )
        signing_input = f"{header}.{payload}"
        signature = b64(
            hmac.new(SECRET.encode(), signing_input.encode(), hashlib.sha256).digest()
        )
        forged = f"{signing_input}.{signature}"
        with pytest.raises(InvalidToken):
            self.make_issuer(clock).verify(forged)

    def test_token_gigante_rejeitado(self) -> None:
        with pytest.raises(InvalidToken):
            self.make_issuer(self.current_clock()).verify("a" * 5000)


class TestRateLimiter:
    def test_permite_ate_capacidade(self) -> None:
        limiter = InMemoryTokenBucketRateLimiter()
        assert limiter.check("k", capacity=2, refill_per_second=0.001).allowed
        assert limiter.check("k", capacity=2, refill_per_second=0.001).allowed
        denied = limiter.check("k", capacity=2, refill_per_second=0.001)
        assert denied.allowed is False
        assert denied.retry_after_seconds >= 1

    def test_chaves_independentes(self) -> None:
        limiter = InMemoryTokenBucketRateLimiter()
        assert limiter.check("a", capacity=1, refill_per_second=0.001).allowed
        assert limiter.check("b", capacity=1, refill_per_second=0.001).allowed

    def test_recarga_apos_tempo(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import fastapi_clean_arch.infrastructure.rate_limit as module

        now = [1000.0]
        monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
        limiter = InMemoryTokenBucketRateLimiter()
        assert limiter.check("k", capacity=1, refill_per_second=1).allowed
        assert not limiter.check("k", capacity=1, refill_per_second=1).allowed
        now[0] += 1.1
        assert limiter.check("k", capacity=1, refill_per_second=1).allowed

    def test_evicta_buckets_antigos(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import fastapi_clean_arch.infrastructure.rate_limit as module

        now = [1000.0]
        monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
        limiter = InMemoryTokenBucketRateLimiter(max_buckets=1)
        assert limiter.check("a", capacity=1, refill_per_second=1).allowed
        now[0] += 4000
        assert limiter.check("b", capacity=1, refill_per_second=1).allowed


class TestLogMasking:
    def test_mask_email(self) -> None:
        assert mask_email("ana.silva@loja01.example") == "a***@loja01.example"
        assert mask_email("invalido") == "***"

    def test_mask_documento_e_cartao(self) -> None:
        assert mask_document("123.456.789-10") == "***.***.***-10"
        assert mask_document("12") == "***"
        assert mask_card("4111 1111 1111 1234") == "**** **** **** 1234"
        assert mask_card("12") == "****"

    def test_hash_identifier_estavel(self) -> None:
        assert hash_identifier("1.2.3.4", salt="x") == hash_identifier("1.2.3.4", salt="x")
        assert hash_identifier("1.2.3.4", salt="x") != hash_identifier("1.2.3.5", salt="x")

    def test_json_formatter_sem_pii(self) -> None:
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="evento",
            args=(),
            exc_info=None,
        )
        record.request_id = "abc"
        record.status = 200
        record.email = "ana@loja01.example"  # campo não permitido deve ser descartado
        payload = json.loads(JsonFormatter().format(record))
        assert payload["request_id"] == "abc"
        assert payload["status"] == 200
        assert "email" not in payload
        assert "ana@loja01.example" not in json.dumps(payload)
