# loja_01 Orders API — FastAPI + Clean Architecture

API de pedidos do e-commerce fictício **`loja_01`**, construída para provar domínio de
**FastAPI com arquitetura limpa**, autenticação **JWT**, autorização por escopo,
**Problem Details (RFC 9457)** e testes de integração reais.

![CI](https://github.com/MarianaDuartePenha/fastapi-clean-arch/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

## O problema

API de pedidos costuma virar um monólito de rota + ORM + regra de negócio no mesmo
arquivo. Isso impede testar regra sem banco, espalha autorização por `if` e faz o
vazamento de um pedido de outro cliente (BOLA/IDOR) passar despercebido.

## A solução

A regra de negócio vive em `domain/` sem conhecer FastAPI nem SQLAlchemy. Os casos de
uso em `application/` orquestram o domínio através de **portas** (repositórios, Unit of
Work, hasher, emissor de token). `infrastructure/` implementa essas portas com
SQLAlchemy 2.0 e PyJWT, e `interfaces/http/` só traduz HTTP → caso de uso → HTTP.
A autorização é explícita no caso de uso: um cliente só enxerga os próprios pedidos,
mesmo trocando o UUID na URL.

## Arquitetura

```
          HTTP (FastAPI)                 composition root
  interfaces/http  ────────┐        composition.py (único que
    routers, schemas,      │         conhece todas as camadas)
    deps, middleware       ▼
                       application/  ── portas ──►  infrastructure/
                         use_cases                  SQLAlchemy, JWT,
                         DTOs, scopes               hasher, rate limit
                              │
                              ▼
                           domain/
                     Customer, Order, Money
                     (sem I/O, sem framework)
```

Regra de dependências: `interfaces → application → domain`. `infrastructure` implementa
portas de `application`. `domain` não importa nada de fora.

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # ajuste os valores locais
uvicorn fastapi_clean_arch.main:app --reload
```

Docs interativas em `http://127.0.0.1:8000/docs` (desabilitadas em produção).

Com Docker:

```bash
docker compose up --build
```

## Endpoints

| Método | Rota | Escopo | Regra de negócio |
|---|---|---|---|
| POST | `/auth/token` | público | Emite JWT com `exp`, `aud`, `iss` e `alg` fixo |
| GET | `/customers/me` | `customers:read` | Retorna apenas o próprio cadastro |
| GET | `/customers` | `admin` | Lista paginada (máx. 100) |
| GET | `/customers/{id}` | `admin` ou dono | Ownership check no caso de uso |
| POST | `/orders` | `orders:write` | Abre pedido em rascunho para o próprio cliente |
| GET | `/orders` | `orders:read` | Cliente vê os próprios; admin vê todos |
| GET | `/orders/{id}` | `orders:read` | 404 (não 403) quando o pedido é de outro cliente |
| POST | `/orders/{id}/items` | `orders:write` | Só em rascunho; recalcula total com `Decimal` |
| POST | `/orders/{id}/confirm` | `orders:write` | Rascunho → confirmado; total > 0 obrigatório |
| GET | `/healthz` | público | Liveness/readiness simples |

Erros seguem **RFC 9457** (`application/problem+json`) com `request_id` para correlação.
Nenhum detalhe interno (stack, SQL, caminho de arquivo) é devolvido ao cliente.

## Testes

```bash
pytest                                              # 128 testes
pytest --cov=src/fastapi_clean_arch --cov-report=term-missing
```

- **128 testes** passando.
- **95% de cobertura** de linhas (gate de 80% no CI).
- Unitários de domínio e casos de uso com fakes; integração com `TestClient` e SQLite
  temporário cobrindo 401, 403, 422, 404, headers de segurança e rollback transacional.

## Decisões técnicas

- **Clean architecture de verdade**: `domain` não importa FastAPI/SQLAlchemy; um teste
  de importação garante isso no CI.
- **Problem Details (RFC 9457)** em vez de `{"detail": "..."}`: contrato de erro estável
  e integrável.
- **404 em vez de 403** para recurso de outro dono: não confirma a existência do pedido
  (evita enumeração de IDs).
- **SQLAlchemy 2.0 com sessão por request e Unit of Work**: o commit só acontece no fim
  do caso de uso; qualquer exceção faz rollback.
- **Rate limit em memória** (token bucket) separado para `/auth/token`: suficiente para
  demonstrar o controle; em produção seria Redis com contador atômico.
- **`hashlib.scrypt`** para senha: sem dependência nativa, com salt por usuário e
  comparação em tempo constante.

## Segurança

- Validação Pydantic com `extra="forbid"`, limites de tamanho e `EmailStr`.
- JWT com algoritmo fixo (`HS256`), `exp`, `aud`, `iss` e `jti`; segredo mínimo de 32
  caracteres validado na inicialização.
- RBAC por escopo (`orders:read`, `orders:write`, `customers:read`, `admin`).
- SQL sempre parametrizado via ORM; nenhuma query concatenada.
- Security headers, `TrustedHostMiddleware`, logs estruturados sem PII e mascaramento de
  e-mail/CPF/cartão.
- Segredos só por ambiente; `.env` no `.gitignore`; produção recusa segredo de exemplo,
  `debug=True` e `allowed_hosts=["*"]`.

- [`SECURITY.md`](SECURITY.md) — STRIDE, reporte e escopo.
- [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) — dados, classificação e controles.
- [`docs/INCIDENT_RESPONSE.md`](docs/INCIDENT_RESPONSE.md) — plano de vazamento com
  exemplo narrado de BOLA/IDOR.

## English summary

FastAPI orders API for the fictional store `loja_01`, built with clean architecture:
framework-free domain, use cases behind explicit ports, SQLAlchemy 2.0 and PyJWT
adapters. JWT auth, scope-based RBAC, RFC 9457 problem details, request IDs, rate
limiting and 128 tests with 95% coverage. Includes a STRIDE threat model and a
timeline-based incident response plan for a cross-customer data leak.
