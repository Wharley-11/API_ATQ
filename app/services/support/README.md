# Tickets de suporte por e-mail

`tickets.py` envia notificação de troca/devolução por Resend quando
`RESEND_API_KEY` está configurada; caso contrário, usa SMTP se `SMTP_HOST`
estiver definido. Sem nenhum provedor configurado, retorna indisponibilidade
explícita em vez de descartar o ticket silenciosamente.

## Integração com a API

O serviço é chamado por `POST /orders/{id}/return`, autenticado pelo cliente.
O corpo requer `kind` (`troca` ou `devolucao`) e `reason` de 10–1000
caracteres. A solicitação só é aceita depois do envio do pedido, é persistida
em `order_returns` e retorna `ticket_id`, `order_id` e estado `aberto`.
Destinatário padrão vem de `SUPPORT_EMAIL`.

Configure um domínio remetente verificado no Resend antes de usar em produção.
Não inclua tokens de e-mail em código ou logs. O contrato completo está no
[README da raiz](../../../README.md#marketplace).

