# Schemas e contratos de dados

Os schemas Pydantic fazem validação de entrada, definem responses e alimentam
o OpenAPI. As rotas que os consomem estão em
[routes/](../routes/README.md); a referência de endpoints está no
[README principal](../../README.md#api-http).

## Grupos

| Arquivo | Contratos principais | Regras relevantes |
|---|---|---|
| `auth.py` | `UserRegisterSchema`, `UserLoginSchema`, `RefreshTokenSchema`, `TokenResponse` | `EmailStr`, senha encapsulada em `SecretStr`, senha forte no cadastro, username 4–32. |
| `profile.py` | `ProfileOut`, `ProfileUpdateRequest` | Perfil autenticado; atualização PATCH parcial de nome, username, curso e avatar. |
| `marketplace.py` | Produtos, carrinho, frete, cupom, checkout, pagamentos, pedidos e devoluções | UUID para IDs, `Decimal` para valores, quantidade 1–99 e pagamento discriminado por `method`. |
| `sheets.py` | `Transaction`, `ProcessResult`, `SyncRequest`, `APIResponse` | Estrutura da transação extraída e resposta de processamento. |

## Marketplace

- `ProductCreate` exige preço positivo, estoque não negativo e peso/dimensões
  positivos para cotação de frete. `ProductUpdate` aceita campos opcionais.
- `ProductFeedPage` contém `items` e cursor opaco opcional `next_cursor`.
- `CartAddRequest` e `CartItemUpdateRequest` limitam quantidade a 1–99.
- CEP é normalizado para oito dígitos.
- `CheckoutRequest` não aceita campos extras nem total fornecido pelo cliente.
  `payment` é Pix ou cartão; cartão exige `payment_method_id`, token de uso
  único e parcelas 1–24.
- `CheckoutPayer` exige e-mail; identificação CPF/CNPJ e endereço são
  opcionais e validados quando enviados.
- `OrderStatus` enumera `pending_payment`, `paid`, `processing`, `shipped`,
  `delivered`, `cancelled` e `returned`.
- `ReturnRequestCreate.reason` exige 10–1000 caracteres e `kind` é
  `troca`/`devolucao`.

O OpenAPI publica exemplos e descrições dos campos. Para exemplos de payload
reais e o comportamento de idempotência, consulte
[Checkout no README principal](../../README.md#checkout).

## Compatibilidade e evolução

Ao alterar um schema, atualize as rotas que declaram `response_model`, os
testes de contrato e o guia da API. Campos monetários permanecem `Decimal` no
backend; não transforme valores em `float` para cálculo.

