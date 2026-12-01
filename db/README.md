# Migrations do Supabase

Os arquivos SQL desta pasta são migrations operacionais. Eles implementam
operações atômicas de carrinho/estoque, identidade de Orders do Mercado Pago,
tentativas idempotentes e proteção contra envio concorrente ao provedor.
Revise o SQL e confira o histórico do projeto Supabase antes de executar; não
reaplique migrations cegamente nem as rode em produção sem aprovação.

## Arquivos e dependências

| Migration | Objetivo |
|---|---|
| `add_to_cart_atomic.sql` | RPC para adicionar item ao carrinho em operação atômica. |
| `checkout_stock_reservations.sql` | Reserva/finalização de estoque e tratamento de aprovação tardia. |
| `mercadopago_orders_checkout.sql` | Armazena ID da Order do provedor e tentativas idempotentes com acesso restrito. |
| `checkout_stock_reservation_join_fix.sql` | Corrige reconciliação de itens e reservas, persiste identidade de pagamento, protege replay e restringe grants necessários. |
| `checkout_provider_attempt_claim.sql` | Serializa claim de envio ao provedor e exige reserva completa e válida. |
| `001_posts.sql` | Cria posts, comentários, likes, RLS, views públicas e bucket privado de capas. |

Para a configuração de checkout com reserva, a ordem registrada pelo backend é:

1. `add_to_cart_atomic.sql`
2. `checkout_stock_reservations.sql`
3. `mercadopago_orders_checkout.sql`
4. `checkout_stock_reservation_join_fix.sql`
5. `checkout_provider_attempt_claim.sql`

`001_posts.sql` é uma migration independente para os recursos sociais. Ela
pressupõe `public.profiles`, `auth.uid()` e os schemas gerenciados `storage` e
`auth` do Supabase. O bucket `post-covers` é privado, aceita apenas os seis
MIME types permitidos e impõe limite global de 100 MiB; limites menores por
categoria são aplicados pela API. Leia e teste em um projeto de desenvolvimento
antes de aplicar. O SQL não deve ser executado pelo backend.

Essa sequência pressupõe as tabelas base do marketplace e pedidos. Confirme
pré-requisitos e migrations já aplicadas no seu projeto; não execute arquivos
fora de ordem. A migration de correção não altera políticas RLS e os grants
devem ser revisados junto ao esquema real.

## Relação com a API

As funções RPC são usadas pelo fluxo `POST /cart/items`, `POST /checkout`,
webhook e sincronização de pagamento. Elas garantem consistência de estoque,
idempotência e registro de reembolsos tardios. O worker separado
`python -m app.services.marketplace.refund_worker` depende das funções de
claim/retry/complete de reembolso descritas nas migrations existentes.
Consulte o [README principal](../README.md#marketplace-e-checkout).

## Validação

`tests/test_checkout_integrity_migration.py` confere a migration de correção
quanto à persistência idempotente, locks, grants e ausência de políticas RLS
novas. `tests/test_checkout_stock_migration.py` testa que reservas de outros
pedidos não causam divergência na reconciliação. Esses testes não substituem
backup, revisão ou teste em instância Supabase isolada.

