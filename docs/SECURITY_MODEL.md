# Modelo de Segurança — fastapi-clean-arch

## 1. Classificação dos dados

| Campo | Classificação | Controle |
|---|---|---|
| `customers.name`, `customers.email` | Pessoal | Acesso por dono ou admin; mascarado em log |
| `customers.password_hash` | Sensível | Nunca serializado; `SecretStr`; scrypt |
| `orders.total_cents`, itens | Interno | Ownership check |
| JWT | Credencial | TTL 15 min; não logado; `jti` |
| `request_id` | Não pessoal | Único por request; correlação |

## 2. Fluxo de autorização

```
POST /auth/token ──► AuthenticateCustomer ──► TokenIssuer (iss, aud, exp, jti, scopes)
GET  /orders/{id} ─► require_scopes(orders:read)
                     └─► GetOrder.execute(customer_id do token, order_id)
                          └─► repositório busca por (order_id, customer_id)
                               ├─ encontrado  → 200
                               └─ não existe  → 404 (não revela que é de outro)
```

O `customer_id` **nunca** vem do corpo ou da query: vem exclusivamente do token
verificado. Essa é a defesa estrutural contra BOLA/IDOR.

## 3. Fronteiras de confiança

```
Internet ──► proxy/TLS ──► FastAPI ──► application ──► SQLAlchemy ──► banco
             (TLS)        (valida)     (autoriza)      (parametriza)
```

- Entrada não confiável: headers, corpo, query, path.
- TrustedHost limita `Host`; CORS não é habilitado por padrão.
- O banco é confiável; o conteúdo dele não é ecoado sem response model.

## 4. Controles por arquivo

| Controle | Arquivo |
|---|---|
| Validação e `extra="forbid"` | `interfaces/http/schemas.py` |
| Autenticação e escopos | `interfaces/http/deps.py` |
| Emissão/validação de JWT | `infrastructure/security.py` |
| Ownership | `application/use_cases/queries.py` |
| Rate limit | `infrastructure/rate_limit.py` |
| Headers e request id | `interfaces/http/middleware.py` |
| Problem Details | `interfaces/http/problems.py` |
| Configuração segura | `config.py` |
| Log sem PII | `infrastructure/logging.py` |

## 5. Segredos

`LOJA01_JWT_SECRET` vem do ambiente. O valor padrão só existe para desenvolvimento e é
rejeitado quando `LOJA01_ENVIRONMENT=production`. `.env` está no `.gitignore`; o
`.env.example` contém apenas valores falsos.

## 6. Não objetivo

- Não armazena dados de cartão (PCI DSS).
- Não implementa MFA.
- Não substitui um WAF ou API Gateway com rate limit distribuído.
