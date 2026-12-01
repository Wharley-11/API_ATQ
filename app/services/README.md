# Serviços de aplicação

Regras de negócio e integrações externas ficam fora das rotas para manter os
handlers HTTP concisos. Os serviços recebem clientes Supabase/configuração
explicitamente, validam as operações e retornam resultados tipados ou erros
HTTP padronizados.

| Diretório | Responsabilidade | API relacionada |
|---|---|---|
| `marketplace/` | Catálogo, carrinho, checkout, pagamentos, frete e reembolsos. | `/products`, `/cart`, `/checkout`, `/orders`, `/seller/*`. |
| `account.py` | Operações de conta com clientes Supabase isolados por operação. | `/auth/password/*`, `/auth/email/*`, `/auth/account/*`. |
| `posts.py` | Upload assinado e inspeção de capas, CRUD, sanitização, feed, comentários e likes. | `/posts/*`. |
| `sheets/` | Extração de PDFs e sincronização com Google Sheets. | `/api-sheets/*`. |
| `presets/` | Mapeamentos predefinidos de planilha. | `POST /api-sheets/process-preset`. |
| `support/` | E-mail de ticket de troca/devolução. | `POST /orders/{id}/return`. |
| `docs/`, `forms/` | Reservados, sem serviços implementados atualmente. | Não há endpoints vinculados. |

## Padrões

- Integrações I/O-bound devem usar APIs assíncronas nas rotas; operações
  síncronas de provedor no checkout/webhook são encaminhadas para thread.
- Nunca confiar em preço, subtotal, estoque, role ou identidade enviados pelo
  cliente sem verificação no banco.
- Clientes `service_role` só são usados depois de validar identidade,
  propriedade e escopo da operação.
- Operações de post usam cliente Supabase request-scoped com o JWT validado do
  usuário; `service_role` fica limitado a gerar URLs assinadas de leitura e a
  limpar capas antigas/da conta excluída.
- Mudanças de produto/estoque invalidam o cache público por tag.
- Atualizações de banco que exijam consistência concorrente devem usar RPC
  atômica no Supabase, documentada em migration.

Consulte a referência integral da API no [README da raiz](../../README.md) e
os guias específicos: [marketplace](marketplace/README.md),
[Sheets](sheets/README.md), [presets](presets/README.md) e
[suporte](support/README.md).

