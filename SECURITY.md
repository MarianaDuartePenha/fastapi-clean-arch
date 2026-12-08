# Política de Segurança — fastapi-clean-arch

## Versões suportadas

| Versão | Suporte |
|--------|---------|
| 0.1.x  | ✅       |

## Como reportar uma vulnerabilidade

- Canal: `security@loja01.example` (fictício, deste portfólio).
- Confirmação de recebimento em até **2 dias úteis**.
- Correção de falha crítica em até **7 dias**; demais em até **30 dias**.
- Disclosure coordenada em **90 dias** ou antes, por acordo.
- Não abra issue pública com detalhe explorável.

## Modelo de ameaças (STRIDE)

| Ameaça | Cenário neste serviço | Controle | Onde está |
|---|---|---|---|
| Spoofing | Token forjado ou assinado com outro algoritmo | `alg` fixo HS256, `iss`/`aud` validados, segredo ≥ 32 chars | `infrastructure/security.py` |
| Tampering | Alterar `customer_id`/valor no corpo | Validação Pydantic `extra="forbid"`; identidade vem do token, não do corpo | `interfaces/http/schemas.py`, `deps.py` |
| Repudiation | Cliente nega uma confirmação de pedido | Log estruturado com `request_id` e ator autenticado | `middleware.py`, `logging.py` |
| Information disclosure | Pedido de outro cliente via troca de UUID (BOLA) | Ownership check no caso de uso; resposta 404 | `application/use_cases/queries.py` |
| Denial of service | Flood em `/auth/token` para brute force | Token bucket dedicado por IP + limite de payload | `infrastructure/rate_limit.py` |
| Elevation of privilege | Usar escopo `orders:write` para ler todos os pedidos | Escopos verificados por rota; `admin` separado | `interfaces/http/deps.py` |

## Controles implementados

- [x] JWT com `exp`, `iss`, `aud`, `jti`, algoritmo fixo — `infrastructure/security.py`
- [x] Senha com scrypt + salt e comparação em tempo constante — `infrastructure/security.py`
- [x] RBAC por escopo e ownership — `application/use_cases/*.py`
- [x] Validação de entrada e limites — `interfaces/http/schemas.py`
- [x] SQL parametrizado (ORM) — `infrastructure/repositories.py`
- [x] Rate limiting por IP e por rota sensível — `infrastructure/rate_limit.py`
- [x] Security headers e `TrustedHostMiddleware` — `interfaces/http/middleware.py`, `app.py`
- [x] Erros genéricos + `request_id` — `interfaces/http/problems.py`
- [x] Logs sem PII — `infrastructure/logging.py`
- [x] Produção recusa segredo de exemplo e `debug=True` — `config.py`
- [x] Dependências auditadas no CI (`pip-audit`) e análise estática (`bandit`)

## Dados tratados

| Dado | Classificação | Onde | Retenção |
|---|---|---|---|
| Nome e e-mail do cliente | Pessoal | `customers` | Enquanto a conta existir |
| Hash de senha (scrypt) | Sensível | `customers.password_hash` | Enquanto a conta existir |
| Pedido e itens | Interno | `orders`, `order_items` | 5 anos (obrigação fiscal) |
| Token JWT | Credencial | Cliente / memória | 15 minutos |

Nenhum dado de cartão é armazenado nesta API (PCI DSS: dados de cartão nunca tocam
este serviço; a tokenização é responsabilidade do adquirente).

## Limites conhecidos

- Rate limit em memória: não é compartilhado entre réplicas. Em produção, Redis.
- Sem MFA e sem rotação automática de chave JWT (roadmap documentado).
- SQLite por padrão; PostgreSQL é suportado por `LOJA01_DATABASE_URL`.
- Este é um portfólio: não há dados reais nem integração com adquirente real.

## Verificação local

```bash
pip install -e ".[dev]"
ruff check .
mypy src
bandit -r src -ll
pip-audit
pytest
```
