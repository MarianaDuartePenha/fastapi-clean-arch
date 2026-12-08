# Arquitetura — fastapi-clean-arch

## Visão

Quatro camadas com dependências apontando para dentro:

```
┌──────────────────────────────────────────────────────────────┐
│ interfaces/http                                              │
│  routers · schemas (Pydantic) · deps · middleware             │
│  traduz HTTP → DTO e DTO → HTTP; não contém regra de negócio │
└───────────────────────────┬──────────────────────────────────┘
                            │ depende de
┌───────────────────────────▼──────────────────────────────────┐
│ application                                                   │
│  use_cases · DTOs · scopes · ports (Protocol)                 │
│  orquestra domínio, autoriza, abre/fecha transação            │
└───────────────────────────┬──────────────────────────────────┘
                            │ depende de
┌───────────────────────────▼──────────────────────────────────┐
│ domain                                                        │
│  Customer · Order · OrderItem · Money · OrderStatus · errors  │
│  invariantes puras; zero import de FastAPI/SQLAlchemy         │
└──────────────────────────────────────────────────────────────┘
                            ▲
                            │ implementa portas
┌───────────────────────────┴──────────────────────────────────┐
│ infrastructure                                                │
│  SQLAlchemy 2.0 · JWT · scrypt · rate limit · logging         │
└──────────────────────────────────────────────────────────────┘
```

`composition.py` é o composition root: o único módulo que importa todas as camadas e
monta o grafo de dependências. `main.py` apenas expõe `app` para o Uvicorn.

## Regra de dependências (verificada no CI)

- `domain` não importa `fastapi`, `sqlalchemy`, `pydantic` de infraestrutura nem `http`.
- `application` importa `domain` e define `Protocol`s; não importa `infrastructure`.
- `interfaces` importa `application`; recebe implementações por injeção.
- `infrastructure` importa `application` (para implementar portas) e `domain`.
- Apenas `composition.py` pode importar `infrastructure` + `interfaces`.

## Fluxo de um pedido

```
POST /orders
  → RequestContextMiddleware (request_id, headers)
  → require_scopes("orders:write")        [401/403]
  → CreateOrder.execute(customer_id do token)
      → UnitOfWork.begin()
      → Order.draft(customer_id)           [invariante]
      → repository.add(order)
      → commit                             [rollback em exceção]
  → 201 + Location: /orders/{id}
```

## Tabela: endpoint → caso de uso → regra

| Endpoint | Caso de uso | Regra de negócio |
|---|---|---|
| `POST /auth/token` | `AuthenticateCustomer` | credencial válida, JWT com escopos |
| `GET /customers/me` | consulta | identidade do token |
| `POST /orders` | `CreateOrder` | pedido nasce em rascunho do próprio cliente |
| `POST /orders/{id}/items` | `AddItem` | só rascunho; quantidade > 0; total com `Decimal` |
| `POST /orders/{id}/confirm` | `ConfirmOrder` | rascunho → confirmado; total > 0 |
| `GET /orders/{id}` | `GetOrder` | ownership; 404 se não for do cliente |

## Decisões

1. **Portas como `Protocol`** em vez de ABC: testes usam fakes sem herança.
2. **Unit of Work explícito**: o commit é do caso de uso, não do repositório.
3. **404 para recurso alheio**: impede enumeração por diferença entre 403 e 404.
4. **Problem Details** centralizado: um único handler evita formatos divergentes.
5. **Rate limit no middleware**: antes do parsing do corpo, reduz custo de abuso.
