# Resposta a Incidentes — fastapi-clean-arch

Plano específico para **vazamento de pedidos e dados cadastrais entre clientes** neste
serviço. S1 = exposição confirmada de dados pessoais; S2 = exposição provável;
S3 = degradação sem exposição; S4 = evento suspeito.

## 1. Detecção

Sinais que devem gerar alerta:

- `GET /orders/{id}` retornando **200** para um `customer_id` diferente do dono do
  pedido (consulta de auditoria, não confiável apenas no status).
- Aumento de 404→200 na mesma sessão, indicando varredura de UUIDs.
- Volume anômalo de `GET /orders/*` por token/IP (rate limit batendo).
- Log com `request_id` sem ator ou com ator trocado.

Consulta de detecção (exemplo com a tabela de auditoria):

```sql
SELECT request_id, actor_id, order_id, status, created_at
FROM access_audit
WHERE route = '/orders/{id}'
  AND order_owner_id IS DISTINCT FROM actor_id
  AND status = 200
ORDER BY created_at DESC
LIMIT 100;
```

## 2. Contenção (primeiros 15 minutos)

1. **Revogar o segredo JWT** e reiniciar a API: todos os tokens emitidos deixam de valer.
   ```bash
   # gere um novo segredo e atualize o secret manager
   openssl rand -base64 48
   kubectl rollout restart deployment/loja01-orders
   ```
2. Bloquear o IP/token no WAF ou no rate limiter dedicado.
3. Desabilitar temporariamente a rota afetada se o vetor não estiver claro:
   `POST /admin/feature-flags/orders-read { "enabled": false }`.
4. Preservar logs e o banco **antes** de qualquer correção (ver §4).

## 3. Erradicação e recuperação

- Corrigir o caso de uso para que a consulta seja sempre `WHERE id = :order_id AND
  customer_id = :actor_id` (nunca só `id`).
- Adicionar teste de regressão: cliente B recebe 404 no pedido de A.
- Rotacionar segredo JWT, invalidar sessões, revisar escopos do token comprometido.
- Reprocessar a auditoria para listar exatamente quais pedidos foram expostos.
- Só voltar ao ar após: teste de regressão verde, revisão de código e auditoria de
  todas as rotas com `{id}`.

## 4. Evidências e forense

- Snapshot do banco e cópia imutável dos logs do período.
- `sha256sum` de cada arquivo e registro em `templates/checklist-evidencias.md`.
- Guardar o token usado no ataque (hash, nunca o valor em claro) e o IP.
- Não editar o log original; analisar em cópia.

## 5. Notificação (LGPD art. 48)

Se houver exposição de nome/e-mail/pedidos: comunicar **ANPD** e **titulares** em prazo
razoável (a ANPD orienta até 3 dias úteis). Conteúdo mínimo: dados afetados, medidas
adotadas, risco, canal de contato e DPO.

## 6. Comunicação

> Assunto: Comunicado sobre incidente de segurança — loja_01
>
> Prezado(a) cliente, em 07/12/2026 identificamos que pedidos de outros clientes podem
> ter sido acessados indevidamente por falha de autorização em nossa API. Os dados
> envolvidos são número do pedido, itens e valor. Não solicitamos senha, código ou
> pagamento por e-mail. Corrigimos a falha, revogamos todos os tokens e reforçamos os
> testes de autorização. Dúvidas: privacidade@loja01.example. DPO: dpo@loja01.example.

## 7. Pós-incidente

- RCA sem culpa em até 5 dias úteis.
- Ações: teste de contrato de autorização em toda rota com `{id}`; alerta para
  404→200; revisão de code review com checklist de ownership.
- Métricas: MTTD, MTTR, nº de registros expostos, recorrência.

## 8. Exemplo narrado (loja_01)

**T+0 — detecção.** O alerta `bola_suspected` dispara: 812 respostas 200 em
`GET /orders/{id}` para um único token em 4 minutos, com 61% dos pedidos pertencendo a
outros clientes. A consulta de auditoria confirma 497 pedidos distintos.

**T+8min — contenção.** O segredo JWT é rotacionado, o token é revogado e o IP entra no
WAF. O rollout reinicia as réplicas; 100% dos tokens antigos passam a responder 401.

**T+20min — escopo.** A auditoria lista 497 pedidos de 312 clientes; campos expostos:
nome, e-mail, itens e valor. Nenhum dado de cartão (não armazenado).

**T+1h — correção.** O caso de uso `GetOrder` passa a consultar por
`(order_id, customer_id)`. Um teste novo — `test_outro_cliente_nao_enumera` — falha no
código antigo e passa no novo. Deploy com o teste no gate do CI.

**T+3h — notificação.** ANPD e 312 titulares são comunicados com o texto do §6.
Registro interno guarda hash dos logs, snapshot do banco e o diff da correção.

**T+5 dias — RCA.** Causa raiz: a consulta usava apenas `order_id` e o teste de
integração original só cobria o dono do pedido. Ação correta: matriz de autorização
obrigatória para toda rota com identificador e teste negativo por rota.
